/**
 * Rentillect — Parameterized Phase 7 Frontend Unit Tests (Vitest)
 *
 * Covers Module 9 Chat event card deep-linking, Admin dispute resolution rules,
 * technician service-area parsing, and Phase 7 RBAC route guards for Chat and
 * the 3-screen Admin Console.
 */

import { describe, expect, it } from "vitest";

import {
  ATTACHMENT_TAG_META,
  canSubmitDisputeResolution,
  DISPUTE_CATEGORY_META,
  DISPUTE_STATUS_META,
  LAW_CATEGORY_META,
  parseServiceAreasInput,
  resolveChatCardHref,
} from "@/lib/phase7Meta";
import { canAccessPath } from "@/lib/validators";
import type { ChatMessageType, UserRole } from "@/types";

describe("resolveChatCardHref — structured lifecycle event cards", () => {
  it.each<[ChatMessageType, "landlord" | "tenant", string | null, string | null, string | null]>([
    ["payment_card", "landlord", "lease-1", null, "/landlord/leases/lease-1?tab=payments"],
    ["payment_card", "tenant", "lease-1", null, "/tenant/lease?tab=payments"],
    ["maintenance_card", "landlord", "lease-2", null, "/landlord/leases/lease-2?tab=maintenance"],
    ["maintenance_card", "tenant", null, "lease-2", "/tenant/lease?tab=maintenance"],
    ["notice_card", "landlord", "lease-3", null, "/landlord/leases/lease-3?tab=agreement"],
    ["notice_card", "tenant", "lease-3", null, "/tenant/lease?tab=agreement"],
    ["system_event", "landlord", null, "lease-4", "/landlord/leases/lease-4"],
    ["payment_card", "tenant", null, null, null],
  ])(
    "routes %s for %s (payload=%s, fallback=%s) -> %s",
    (messageType, viewerRole, payloadLeaseId, fallbackLeaseId, expected) => {
      const href = resolveChatCardHref(
        {
          message_type: messageType,
          action_payload: payloadLeaseId ? { lease_id: payloadLeaseId } : null,
        },
        viewerRole,
        fallbackLeaseId
      );
      expect(href).toBe(expected);
    }
  );
});

describe("canSubmitDisputeResolution — mediation closure validation", () => {
  it.each<["under_mediation" | "resolved" | "dismissed", string, boolean]>([
    ["under_mediation", "", true],
    ["under_mediation", "Reviewing PDF", true],
    ["resolved", "", false],
    ["resolved", "ok", false],
    ["resolved", "Refund verified against Evidence PDF.", true],
    ["dismissed", "   ", false],
    ["dismissed", "Duplicate submission closed.", true],
  ])("status=%s with notes=%j -> %s", (status, notes, expected) => {
    expect(canSubmitDisputeResolution(status, notes)).toBe(expected);
  });
});

describe("parseServiceAreasInput — Pakistani sector parsing", () => {
  it.each<[string, string[]]>([
    ["E-11, F-10, F-11", ["E-11", "F-10", "F-11"]],
    ["Rawalpindi Cantt, rawalpindi cantt, Saddar Cantt", ["Rawalpindi Cantt", "Saddar Cantt"]],
    [" ,  DHA Phase 5 , , Gulberg  ", ["DHA Phase 5", "Gulberg"]],
    ["", []],
  ])("parses %j -> %j", (raw, expected) => {
    expect(parseServiceAreasInput(raw)).toEqual(expected);
  });
});

describe("Phase 7 RBAC route guards — Chat & 3-screen Admin Console", () => {
  it.each<[string, UserRole[], boolean]>([
    ["/landlord/chat", ["landlord"], true],
    ["/landlord/chat", ["tenant"], false],
    ["/tenant/chat", ["tenant"], true],
    ["/tenant/chat", ["landlord"], false],
    ["/admin/disputes", ["admin"], true],
    ["/admin/moderation", ["admin"], true],
    ["/admin/catalog", ["admin"], true],
    ["/admin/disputes", ["landlord", "tenant"], false],
    ["/admin/moderation", ["landlord"], false],
    ["/admin/catalog", ["tenant"], false],
  ])("path=%s with roles=%j -> allowed=%s", (path, roles, expected) => {
    expect(canAccessPath(path, roles)).toBe(expected);
  });
});

describe("Phase 7 taxonomy completeness", () => {
  it("defines labels for all attachment tags, dispute categories/statuses, and law categories", () => {
    expect(Object.keys(ATTACHMENT_TAG_META)).toHaveLength(4);
    expect(Object.keys(DISPUTE_CATEGORY_META)).toHaveLength(6);
    expect(Object.keys(DISPUTE_STATUS_META)).toHaveLength(4);
    expect(Object.keys(LAW_CATEGORY_META)).toHaveLength(10);
  });
});
