"use client";

/**
 * Rentillect — Realtime Tenancy Correspondence & Evidence Hub (Phase 7 / Module 9)
 *
 * Shared by `/landlord/chat` and `/tenant/chat`. Connects to Supabase Realtime
 * (`postgres_changes` INSERT on `chat_messages`) for live cross-window updates
 * without refresh, renders clickable Payment / Maintenance / Notice cards,
 * supports PostgreSQL GIN full-text archive search, private tagged attachments,
 * Chronological Evidence PDF compilation, and Admin Dispute escalation.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  MessageSquare,
  Paperclip,
  Scale,
  Search,
  Send,
  X,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import {
  createDispute,
  exportChatEvidencePdf,
  fetchChatMessages,
  fetchChatRooms,
  fetchMyDisputes,
  searchChatMessages,
  sendChatMessage,
} from "@/lib/api";
import {
  ATTACHMENT_TAG_META,
  DISPUTE_STATUS_META,
  formatChatTimestamp,
} from "@/lib/phase7Meta";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";
import type {
  AttachmentTag,
  ChatMessage,
  ChatRoom,
  Dispute,
  DisputeCategory,
  LegalJurisdiction,
} from "@/types";
import { ChatEventCard } from "./ChatEventCard";
import { EscalateDisputeModal } from "./EscalateDisputeModal";

interface TenancyChatHubProps {
  viewerRole: "landlord" | "tenant";
}

const ATTACHMENT_TAGS: AttachmentTag[] = [
  "payment_proof",
  "utility_bill",
  "repair_photo",
  "document",
];

export function TenancyChatHub({ viewerRole }: TenancyChatHubProps) {
  const searchParams = useSearchParams();
  const initialRoomParam = searchParams.get("room");
  const profile = useAuthStore((s) => s.profile);
  const currentUserId = profile?.id ?? "";

  const [rooms, setRooms] = useState<ChatRoom[]>([]);
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [activeRoomId, setActiveRoomId] = useState<string | null>(
    initialRoomParam
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const [loadingRooms, setLoadingRooms] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Composer state
  const [draftText, setDraftText] = useState("");
  const [attachmentFile, setAttachmentFile] = useState<File | null>(null);
  const [attachmentTag, setAttachmentTag] =
    useState<AttachmentTag>("document");
  const [sending, setSending] = useState(false);

  // Full-text archive search state
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<ChatMessage[] | null>(
    null
  );
  const [searching, setSearching] = useState(false);

  // Evidence export & dispute modal
  const [exportingPdf, setExportingPdf] = useState(false);
  const [escalateOpen, setEscalateOpen] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const streamEndRef = useRef<HTMLDivElement | null>(null);
  const roomsRef = useRef<ChatRoom[]>(rooms);
  roomsRef.current = rooms;

  const getToken = useCallback(async (): Promise<string | null> => {
    const supabase = createClient();
    const {
      data: { session },
    } = await supabase.auth.getSession();
    return session?.access_token ?? null;
  }, []);

  const loadRooms = useCallback(async () => {
    setLoadingRooms(true);
    setError(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again to view messages.");
        return;
      }
      const [roomRows, disputeRows] = await Promise.all([
        fetchChatRooms(token),
        fetchMyDisputes(token),
      ]);
      setRooms(roomRows);
      setDisputes(disputeRows);
      setActiveRoomId((prev) => {
        if (prev && roomRows.some((r) => r.id === prev)) return prev;
        if (
          initialRoomParam &&
          roomRows.some((r) => r.id === initialRoomParam)
        ) {
          return initialRoomParam;
        }
        return roomRows[0]?.id ?? null;
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load tenancy correspondence threads."
      );
    } finally {
      setLoadingRooms(false);
    }
  }, [getToken, initialRoomParam]);

  useEffect(() => {
    loadRooms();
  }, [loadRooms]);

  const loadMessages = useCallback(
    async (roomId: string) => {
      setLoadingMessages(true);
      setError(null);
      try {
        const token = await getToken();
        if (!token) {
          setError("Your session has expired. Please sign in again.");
          return;
        }
        const res = await fetchChatMessages(token, roomId, 100);
        setMessages(res.messages);
        setRooms((prev) =>
          prev.map((r) => (r.id === roomId ? { ...r, unread_count: 0 } : r))
        );
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Could not load messages."
        );
      } finally {
        setLoadingMessages(false);
      }
    },
    [getToken]
  );

  useEffect(() => {
    if (!activeRoomId) {
      setMessages([]);
      return;
    }
    setSearchResults(null);
    setSearchQuery("");
    loadMessages(activeRoomId);
  }, [activeRoomId, loadMessages]);

  // Supabase Realtime subscription on `chat_messages` for live cross-window sync
  useEffect(() => {
    if (!activeRoomId) return;
    const supabase = createClient();
    const channel = supabase
      .channel(`room:${activeRoomId}`)
      .on(
        "postgres_changes",
        {
          event: "INSERT",
          schema: "public",
          table: "chat_messages",
          filter: `room_id=eq.${activeRoomId}`,
        },
        async (payload) => {
          const row = payload.new as Record<string, unknown>;
          const incomingId = String(row.id ?? "");
          if (!incomingId) return;

          // If attachment exists or sender name isn't cached, hydrate cleanly from API
          if (row.attachment_path) {
            await loadMessages(activeRoomId);
            return;
          }

          setMessages((prev) => {
            if (prev.some((m) => m.id === incomingId)) return prev;
            const senderId = String(row.sender_id ?? "");
            const msgType =
              (row.message_type as ChatMessage["message_type"]) || "text";
            const active = roomsRef.current.find((r) => r.id === activeRoomId);
            const actionPayload =
              row.action_payload && typeof row.action_payload === "object"
                ? (row.action_payload as Record<string, unknown>)
                : null;
            const isRoomParty =
              Boolean(active) &&
              (senderId === active?.landlord_id || senderId === active?.tenant_id);

            let senderName: string;
            if (msgType === "system_event") {
              senderName =
                !isRoomParty && actionPayload?.dispute_id
                  ? "Admin Mediation"
                  : "Rentillect System";
            } else if (senderId === currentUserId) {
              senderName = profile?.full_name || "You";
            } else if (active && senderId === active.counterparty.id) {
              senderName = active.counterparty.full_name || "Participant";
            } else {
              senderName = "Admin Mediation";
            }

            const liveMsg: ChatMessage = {
              id: incomingId,
              room_id: activeRoomId,
              sender_id: senderId,
              sender_name: senderName,
              message_type: msgType,
              content:
                typeof row.content === "string" ? row.content : null,
              action_payload: actionPayload,
              attachment_path: null,
              attachment_url: null,
              attachment_tag:
                typeof row.attachment_tag === "string"
                  ? row.attachment_tag
                  : null,
              is_read: Boolean(row.is_read),
              created_at:
                typeof row.created_at === "string"
                  ? row.created_at
                  : new Date().toISOString(),
            };
            return [...prev, liveMsg];
          });

          setRooms((prev) =>
            prev.map((r) =>
              r.id === activeRoomId
                ? {
                    ...r,
                    last_message_preview:
                      typeof row.content === "string"
                        ? row.content.slice(0, 140)
                        : r.last_message_preview,
                    last_message_at:
                      typeof row.created_at === "string"
                        ? row.created_at
                        : new Date().toISOString(),
                  }
                : r
            )
          );
        }
      )
      .subscribe();

    return () => {
      supabase.removeChannel(channel);
    };
  }, [activeRoomId, currentUserId, loadMessages, profile?.full_name]);

  useEffect(() => {
    streamEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  const activeRoom = rooms.find((r) => r.id === activeRoomId) ?? null;
  const activeRoomDisputes = activeRoom?.lease_id
    ? disputes.filter((d) => d.lease_id === activeRoom.lease_id)
    : [];

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!activeRoom) return;
    if (!draftText.trim() && !attachmentFile) return;

    setSending(true);
    setError(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again to send messages.");
        return;
      }
      const sent = await sendChatMessage(token, activeRoom.id, {
        content: draftText.trim() || undefined,
        attachment_tag: attachmentFile ? attachmentTag : undefined,
        file: attachmentFile,
      });
      setMessages((prev) =>
        prev.some((m) => m.id === sent.id) ? prev : [...prev, sent]
      );
      setRooms((prev) =>
        prev.map((r) =>
          r.id === activeRoom.id
            ? {
                ...r,
                last_message_preview:
                  sent.content ||
                  (sent.attachment_tag
                    ? `Attachment: ${sent.attachment_tag.replace("_", " ")}`
                    : r.last_message_preview),
                last_message_at: sent.created_at,
              }
            : r
        )
      );
      setDraftText("");
      setAttachmentFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not send message."
      );
    } finally {
      setSending(false);
    }
  }

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!activeRoom || searchQuery.trim().length < 2) return;
    setSearching(true);
    setError(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again to search chat history.");
        return;
      }
      const res = await searchChatMessages(
        token,
        activeRoom.id,
        searchQuery.trim()
      );
      setSearchResults(res.matches);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not search messages."
      );
    } finally {
      setSearching(false);
    }
  }

  async function handleExportEvidence() {
    if (!activeRoom) return;
    setExportingPdf(true);
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again to export evidence.");
        return;
      }
      const exported = await exportChatEvidencePdf(token, activeRoom.id);
      setBanner(
        `Evidence dossier compiled (${exported.sections_included.length} sections) and archived in your Lease Vault.`
      );
      if (exported.signed_url) {
        window.open(exported.signed_url, "_blank", "noopener,noreferrer");
      }
      await loadMessages(activeRoom.id);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not compile Evidence PDF."
      );
    } finally {
      setExportingPdf(false);
    }
  }

  async function handleEscalate(payload: {
    category: DisputeCategory;
    description: string;
    attach_evidence_pdf: boolean;
  }): Promise<Dispute> {
    if (!activeRoom) throw new Error("Select a tenancy thread first.");
    const token = await getToken();
    if (!token) throw new Error("Authentication session expired.");

    const created = await createDispute(token, {
      lease_id: activeRoom.lease_id,
      room_id: activeRoom.id,
      property_id: activeRoom.property_id,
      category: payload.category,
      description: payload.description,
      attach_evidence_pdf: payload.attach_evidence_pdf,
    });
    setDisputes((prev) => [created, ...prev]);
    setBanner(
      `Dispute ${created.id.slice(0, 8).toUpperCase()} escalated to Admin Mediation with Evidence PDF attached.`
    );
    await loadMessages(activeRoom.id);
    return created;
  }

  const displayedMessages = searchResults ?? messages;

  return (
    <div className="space-y-5 min-w-0">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-4">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-foreground">
            Messages
          </h1>
          <p className="text-sm text-muted-foreground">
            Chat with your {viewerRole === "landlord" ? "tenant" : "landlord"}{" "}
            with rent payments, repair updates, and full PDF records in one
            place.
          </p>
        </div>
        {disputes.length > 0 && (
          <div className="flex items-center gap-2 rounded-md border border-border bg-white px-3 py-1.5 text-xs text-foreground">
            <Scale className="h-3.5 w-3.5 text-[var(--brass)]" aria-hidden="true" />
            <span>
              {disputes.filter((d) => d.status === "open" || d.status === "under_mediation").length}{" "}
              active mediation case
              {disputes.filter((d) => d.status === "open" || d.status === "under_mediation").length === 1
                ? ""
                : "s"}
            </span>
          </div>
        )}
      </header>

      {error && (
        <div className="flex items-start gap-2.5 rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {banner && (
        <div className="flex items-center justify-between gap-3 rounded-md border border-primary/25 bg-[var(--primary-soft)] px-4 py-2.5 text-xs text-primary">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {banner}
          </span>
          <button
            type="button"
            onClick={() => setBanner(null)}
            className="text-primary hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="grid min-h-[620px] min-w-0 rounded-lg border border-border bg-white overflow-hidden lg:grid-cols-12">
        {/* Left Roster: Tenancy Threads */}
        <aside className="lg:col-span-4 min-w-0 border-b lg:border-b-0 lg:border-r border-border bg-background flex flex-col">
          <div className="px-4 py-3 border-b border-border flex items-center justify-between">
            <span className="text-xs font-semibold text-foreground">
              Conversations
            </span>
            <span className="text-xs tabular-nums text-muted-foreground">
              {rooms.length}
            </span>
          </div>

          {loadingRooms ? (
            <div className="flex flex-1 items-center justify-center p-8 text-xs text-muted-foreground gap-2">
              <Loader2 className="h-4 w-4 animate-spin text-primary" />
              Loading threads...
            </div>
          ) : rooms.length === 0 ? (
            <div className="p-6 space-y-3 text-xs text-muted-foreground leading-relaxed">
              <MessageSquare
                className="h-5 w-5 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="font-medium text-foreground">
                No tenancy threads yet
              </p>
              <p>
                A correspondence thread opens automatically when a lease is
                drafted between landlord and tenant.
              </p>
              <Link
                href={
                  viewerRole === "landlord"
                    ? "/landlord/leases"
                    : "/tenant/lease"
                }
                className="inline-block font-medium text-primary underline underline-offset-4"
              >
                Open leases workspace
              </Link>
            </div>
          ) : (
            <ul className="divide-y divide-[var(--divider)] overflow-y-auto flex-1">
              {rooms.map((room) => {
                const selected = room.id === activeRoomId;
                return (
                  <li key={room.id}>
                    <button
                      type="button"
                      onClick={() => setActiveRoomId(room.id)}
                      className={`w-full text-left px-4 py-3.5 transition-colors border-l-[3px] ${
                        selected
                          ? "bg-white border-l-primary"
                          : "border-l-transparent hover:bg-muted"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-heading text-sm font-semibold text-foreground truncate">
                          {room.property_title || "Tenancy property"}
                        </p>
                        {room.unread_count > 0 && (
                          <span className="shrink-0 rounded-full bg-primary px-2 py-0.5 text-[10px] font-semibold tabular-nums text-white">
                            {room.unread_count}
                          </span>
                        )}
                      </div>

                      <p className="mt-0.5 text-xs text-muted-foreground truncate">
                        {room.counterparty.full_name} (
                        {room.counterparty.role === "landlord"
                          ? "Landlord"
                          : "Tenant"}
                        )
                      </p>

                      <div className="mt-1.5 flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
                        <span className="truncate">
                          {room.last_message_preview ||
                            "No correspondence recorded yet"}
                        </span>
                        {room.last_message_at && (
                          <span className="shrink-0 tabular-nums">
                            {formatChatTimestamp(room.last_message_at).split(",")[0]}
                          </span>
                        )}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </aside>

        {/* Right Stream: Active Correspondence & Tools */}
        <section className="lg:col-span-8 min-w-0 flex flex-col min-h-[540px]">
          {!activeRoom ? (
            <div className="flex flex-1 flex-col items-center justify-center p-10 text-center space-y-2">
              <MessageSquare
                className="h-6 w-6 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="font-heading text-sm font-semibold text-foreground">
                Select a chat to view messages
              </p>
              <p className="text-xs text-muted-foreground max-w-sm">
                Pick a conversation to check rent payments, repair updates, or
                download your full tenancy record PDF.
              </p>
            </div>
          ) : (
            <>
              {/* Active Room Header */}
              <div className="border-b border-border px-4 sm:px-5 py-3.5 space-y-3 bg-white min-w-0">
                <div className="flex flex-wrap items-start justify-between gap-3 min-w-0">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-heading text-base font-semibold text-foreground truncate">
                        {activeRoom.property_title || "Tenancy record"}
                      </h2>
                      {activeRoom.jurisdiction && (
                        <JurisdictionSeal
                          jurisdiction={
                            activeRoom.jurisdiction as LegalJurisdiction
                          }
                        />
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground break-words">
                      {activeRoom.counterparty.full_name}
                      {activeRoom.property_area
                        ? ` · ${activeRoom.property_area}${activeRoom.property_city ? `, ${activeRoom.property_city}` : ""}`
                        : ""}
                      {activeRoom.lease_status
                        ? ` · Lease ${activeRoom.lease_status.replace("_", " ")}`
                        : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => {
                        setSearchOpen((prev) => !prev);
                        if (searchOpen) {
                          setSearchResults(null);
                          setSearchQuery("");
                        }
                      }}
                      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium ${
                        searchOpen
                          ? "border-primary bg-[var(--primary-soft)] text-primary"
                          : "border-input bg-white text-foreground hover:bg-background"
                      }`}
                    >
                      <Search className="h-3.5 w-3.5" aria-hidden="true" />
                      Search
                    </button>

                    <button
                      type="button"
                      onClick={handleExportEvidence}
                      disabled={exportingPdf}
                      className="inline-flex items-center gap-1.5 rounded-md border border-input bg-white px-2.5 py-1.5 text-xs font-medium text-foreground hover:border-primary disabled:opacity-60"
                    >
                      {exportingPdf ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      Export record PDF
                    </button>

                    <button
                      type="button"
                      onClick={() => setEscalateOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[var(--brass)]/40 bg-[var(--brass-soft)] px-2.5 py-1.5 text-xs font-medium text-[var(--brass-ink)] hover:bg-[#FEF3C7]"
                    >
                      <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                      Request help
                    </button>
                  </div>
                </div>

                {/* Active Dispute Status Strip */}
                {activeRoomDisputes.length > 0 && (
                  <div className="flex items-start justify-between gap-3 rounded-md border border-[var(--divider)] bg-background px-3 py-2 text-xs min-w-0">
                    <p className="text-foreground min-w-0 flex-1 line-clamp-2 break-words">
                      Mediation case{" "}
                      <strong className="tabular-nums">
                        {activeRoomDisputes[0].id.slice(0, 8).toUpperCase()}
                      </strong>
                      :{" "}
                      {activeRoomDisputes[0].resolution_notes ||
                        activeRoomDisputes[0].description}
                    </p>
                    <span
                      className={`shrink-0 rounded border px-2 py-0.5 text-[11px] font-medium ${
                        DISPUTE_STATUS_META[activeRoomDisputes[0].status]
                          .badgeClass
                      }`}
                    >
                      {DISPUTE_STATUS_META[activeRoomDisputes[0].status].label}
                    </span>
                  </div>
                )}

                {/* Collapsible Full-Text Search Bar */}
                {searchOpen && (
                  <form
                    onSubmit={handleSearch}
                    className="flex flex-wrap items-center gap-2 pt-1 min-w-0"
                  >
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search messages (e.g. IBFT, seepage, meter, security)"
                      className="flex-1 min-w-[160px] rounded-md border border-input bg-background px-3 py-1.5 text-xs text-foreground focus:border-primary focus:bg-white focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={searching || searchQuery.trim().length < 2}
                      className="rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
                    >
                      {searching ? "Searching..." : "Find"}
                    </button>
                    {searchResults !== null && (
                      <button
                        type="button"
                        onClick={() => {
                          setSearchResults(null);
                          setSearchQuery("");
                        }}
                        className="text-xs text-muted-foreground hover:text-foreground"
                      >
                        Clear ({searchResults.length} found)
                      </button>
                    )}
                  </form>
                )}
              </div>

              {/* Chronological Message Stream */}
              <div className="flex-1 min-w-0 overflow-y-auto overflow-x-hidden bg-background px-4 sm:px-5 py-4 space-y-3 max-h-[470px]">
                {loadingMessages ? (
                  <div className="flex items-center justify-center py-12 text-xs text-muted-foreground gap-2">
                    <Loader2 className="h-4 w-4 animate-spin text-primary" />
                    Loading messages...
                  </div>
                ) : displayedMessages.length === 0 ? (
                  <div className="py-12 text-center text-xs text-muted-foreground">
                    {searchResults !== null
                      ? `No archived messages matched "${searchQuery}".`
                      : "Start the tenancy record by sending a message or attaching a utility bill or slip."}
                  </div>
                ) : (
                  displayedMessages.map((msg) => {
                    if (msg.message_type !== "text") {
                      return (
                        <ChatEventCard
                          key={msg.id}
                          message={msg}
                          viewerRole={viewerRole}
                          fallbackLeaseId={activeRoom.lease_id}
                        />
                      );
                    }

                    const isMine = msg.sender_id === currentUserId;
                    const tagMeta =
                      msg.attachment_tag &&
                      msg.attachment_tag in ATTACHMENT_TAG_META
                        ? ATTACHMENT_TAG_META[
                            msg.attachment_tag as AttachmentTag
                          ]
                        : null;

                    return (
                      <div
                        key={msg.id}
                        className={`flex ${isMine ? "justify-end" : "justify-start"}`}
                      >
                        <div
                          className={`max-w-[78%] rounded-xl border px-3.5 py-2.5 shadow-xs space-y-1.5 ${
                            isMine
                              ? "border-[var(--navy)] bg-[var(--navy)] text-white"
                              : "border-border bg-card text-foreground"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-4 text-[11px]">
                            <span
                              className={
                                isMine
                                  ? "font-medium text-[#CBD5E1]"
                                  : "font-semibold text-foreground"
                              }
                            >
                              {isMine ? "You" : msg.sender_name || "Participant"}
                            </span>
                            <time
                              className={`tabular-nums ${
                                isMine ? "text-[#94A8C9]" : "text-muted-foreground"
                              }`}
                            >
                              {formatChatTimestamp(msg.created_at)}
                            </time>
                          </div>

                          {msg.content && (
                            <p className="text-sm leading-relaxed whitespace-pre-wrap break-words">
                              {msg.content}
                            </p>
                          )}

                          {msg.attachment_url && (
                            <div
                              className={`mt-1 flex items-center justify-between gap-3 rounded-lg border px-2.5 py-1.5 text-xs ${
                                isMine
                                  ? "border-[var(--navy-border)] bg-[var(--navy-muted)] text-[#F1F5F9]"
                                  : "border-border bg-background text-foreground"
                              }`}
                            >
                              <span className="flex items-center gap-1.5 truncate">
                                <FileText className="h-3.5 w-3.5 shrink-0" />
                                {tagMeta?.shortLabel || "Attachment"}
                              </span>
                              <a
                                href={msg.attachment_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className={`shrink-0 font-medium underline underline-offset-4 ${
                                  isMine ? "text-white" : "text-primary"
                                }`}
                              >
                                Open file
                              </a>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })
                )}
                <div ref={streamEndRef} />
              </div>

              {/* Composer */}
              <form
                onSubmit={handleSend}
                className="border-t border-border bg-white p-4 space-y-2.5"
              >
                {attachmentFile && (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-background px-3 py-2 text-xs">
                    <div className="flex items-center gap-2 min-w-0">
                      <Paperclip className="h-3.5 w-3.5 text-primary shrink-0" />
                      <span className="truncate font-medium text-foreground">
                        {attachmentFile.name}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <select
                        value={attachmentTag}
                        onChange={(e) =>
                          setAttachmentTag(e.target.value as AttachmentTag)
                        }
                        aria-label="Attachment classification"
                        className="rounded border border-input bg-white px-2 py-1 text-[11px] text-foreground"
                      >
                        {ATTACHMENT_TAGS.map((tag) => (
                          <option key={tag} value={tag}>
                            {ATTACHMENT_TAG_META[tag].label}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={() => {
                          setAttachmentFile(null);
                          if (fileInputRef.current) {
                            fileInputRef.current.value = "";
                          }
                        }}
                        aria-label="Remove attachment"
                        className="text-muted-foreground hover:text-[var(--destructive)]"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                )}

                <div className="flex items-end gap-2 min-w-0">
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.webp"
                    onChange={(e) =>
                      setAttachmentFile(e.target.files?.[0] ?? null)
                    }
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    title="Attach payment slip, utility bill, repair photo, or document"
                    aria-label="Attach file"
                    className="shrink-0 rounded-md border border-input bg-white p-2.5 text-muted-foreground hover:border-primary hover:text-primary"
                  >
                    <Paperclip className="h-4 w-4" />
                  </button>

                  <textarea
                    rows={1}
                    value={draftText}
                    onChange={(e) => setDraftText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        handleSend(e);
                      }
                    }}
                    placeholder="Type a message..."
                    className="min-w-0 flex-1 resize-none rounded-md border border-input bg-white px-3 py-2 text-sm text-foreground focus:border-primary focus:outline-none"
                  />

                  <button
                    type="submit"
                    disabled={sending || (!draftText.trim() && !attachmentFile)}
                    className="shrink-0 inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
                  >
                    {sending ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Send className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    Send
                  </button>
                </div>
              </form>
            </>
          )}
        </section>
      </div>

      {escalateOpen && activeRoom && (
        <EscalateDisputeModal
          room={activeRoom}
          onClose={() => setEscalateOpen(false)}
          onSubmit={handleEscalate}
        />
      )}
    </div>
  );
}
