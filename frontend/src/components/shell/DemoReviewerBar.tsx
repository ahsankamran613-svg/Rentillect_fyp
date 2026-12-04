"use client";

/**
 * Rentillect — In-App Demo Persona Switcher & Guided Reviewer Tour
 *
 * Rendered strictly for the 3 public `@demo.rentillect.pk` accounts inside
 * `AppShell`. Lets adjudicators and interviewers switch between Landlord,
 * Tenant, and Dual-Role in 1 click without signing out, and jump directly to
 * the 5 showcase features across all 3 personas.
 *
 * Never renders for Platform Admin or regular registered users.
 */

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Circle,
  Compass,
  Loader2,
  Sparkles,
  X,
} from "lucide-react";

import { fetchMyProfile } from "@/lib/api";
import {
  DEMO_ACCOUNTS,
  DEMO_REVIEWER_TOUR,
  isDemoAccountEmail,
  type DemoAccountSpec,
  type DemoPersonaId,
  type DemoTourStep,
} from "@/lib/demoAccounts";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";

const VISITED_STORAGE_KEY = "rentillect_demo_tour_visited_v1";

function getActivePillClasses(id: DemoPersonaId, active: boolean): string {
  if (!active) {
    return "border-border bg-card text-muted-foreground hover:border-input hover:bg-muted hover:text-foreground";
  }
  if (id === "tenant") {
    return "border-[var(--jade)] bg-[var(--jade-soft)] text-[var(--jade-ink)] font-semibold";
  }
  if (id === "dual") {
    return "border-[var(--ai)] bg-[var(--ai-soft)] text-[var(--ai-ink)] font-semibold";
  }
  return "border-primary bg-[var(--primary-soft)] text-primary font-semibold";
}

function getPersonaBadgeLabel(id: DemoPersonaId): string {
  if (id === "tenant") return "Tenant";
  if (id === "dual") return "Dual-Role";
  return "Landlord";
}

export function DemoReviewerBar() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const email = useAuthStore((s) => s.email);
  const hydrateFromMe = useAuthStore((s) => s.hydrateFromMe);

  const [switchingToId, setSwitchingToId] = useState<DemoPersonaId | null>(null);
  const [tourOpen, setTourOpen] = useState(false);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const [visitedIds, setVisitedIds] = useState<string[]>([]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const raw = window.sessionStorage.getItem(VISITED_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) {
          setVisitedIds(parsed.filter((v): v is string => typeof v === "string"));
        }
      }
    } catch {
      // Ignore storage access errors
    }
  }, []);

  if (!isDemoAccountEmail(email)) {
    return null;
  }

  const currentPersona =
    DEMO_ACCOUNTS.find(
      (acct) => acct.email.toLowerCase() === (email ?? "").trim().toLowerCase()
    ) ?? null;

  const markStepVisited = (stepId: string) => {
    setVisitedIds((prev) => {
      if (prev.includes(stepId)) return prev;
      const next = [...prev, stepId];
      try {
        window.sessionStorage.setItem(VISITED_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage write errors
      }
      return next;
    });
  };

  const switchToPersona = async (
    target: DemoAccountSpec,
    destinationHref?: string
  ) => {
    setSwitchError(null);
    if (currentPersona?.id === target.id) {
      if (destinationHref) {
        router.push(destinationHref);
      }
      return;
    }

    setSwitchingToId(target.id);
    try {
      const supabase = createClient();
      const { data, error } = await supabase.auth.signInWithPassword({
        email: target.email,
        password: target.password,
      });

      if (error || !data.session) {
        setSwitchError(error?.message || "Could not switch demo persona.");
        return;
      }

      queryClient.clear();
      const me = await fetchMyProfile(data.session.access_token);
      hydrateFromMe(me);

      router.push(destinationHref || target.defaultRoute);
      router.refresh();
    } catch (err) {
      setSwitchError(
        err instanceof Error ? err.message : "Unable to switch demo persona right now."
      );
    } finally {
      setSwitchingToId(null);
    }
  };

  const handleTourStepClick = async (step: DemoTourStep) => {
    markStepVisited(step.id);
    const targetPersona = DEMO_ACCOUNTS.find((a) => a.id === step.personaId);
    setTourOpen(false);
    if (targetPersona && currentPersona?.id !== targetPersona.id) {
      await switchToPersona(targetPersona, step.href);
    } else {
      router.push(step.href);
    }
  };

  const completedCount = visitedIds.length;
  const totalSteps = DEMO_REVIEWER_TOUR.length;

  return (
    <div className="border-b border-border bg-card/95 backdrop-blur-xs">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-2.5 px-5 py-2.5 sm:px-8 lg:px-10">
        {/* Left: Live Demo Indicator + 1-Click Persona Switcher */}
        <div className="flex flex-wrap items-center gap-2 min-w-0">
          <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--ai)]/25 bg-[var(--ai-soft)] px-2 py-0.5 text-[11px] font-semibold text-[var(--ai-ink)]">
            <Sparkles className="h-3 w-3 text-[var(--ai)]" aria-hidden="true" />
            Live Demo
          </span>

          <div
            className="flex flex-wrap items-center gap-1.5"
            role="group"
            aria-label="Switch demo persona"
          >
            {DEMO_ACCOUNTS.map((demo) => {
              const isCurrent = currentPersona?.id === demo.id;
              const isSwitchingThis = switchingToId === demo.id;
              return (
                <button
                  key={demo.id}
                  type="button"
                  disabled={switchingToId !== null}
                  aria-pressed={isCurrent}
                  onClick={() => void switchToPersona(demo)}
                  title={`Switch to ${demo.personaName} (${demo.badge})`}
                  className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs transition-colors disabled:opacity-60 ${getActivePillClasses(
                    demo.id,
                    isCurrent
                  )}`}
                >
                  {isSwitchingThis && (
                    <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                  )}
                  <span>{getPersonaBadgeLabel(demo.id)}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Right: Guided Reviewer Tour Toggle */}
        <button
          type="button"
          aria-expanded={tourOpen}
          onClick={() => setTourOpen((prev) => !prev)}
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
            tourOpen
              ? "border-[var(--navy)] bg-[var(--navy)] text-white"
              : "border-border bg-background text-foreground hover:border-primary/40 hover:bg-[var(--primary-soft)] hover:text-primary"
          }`}
        >
          <Compass className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Reviewer tour</span>
          <span
            className={`rounded px-1.5 py-0.25 text-[10px] font-semibold tabular-nums ${
              tourOpen
                ? "bg-white/15 text-white"
                : "bg-card text-muted-foreground border border-border"
            }`}
          >
            {completedCount}/{totalSteps}
          </span>
          {tourOpen ? (
            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
          )}
        </button>
      </div>

      {switchError && (
        <div className="mx-auto max-w-5xl px-5 pb-2.5 sm:px-8 lg:px-10">
          <div
            role="alert"
            className="flex items-center justify-between gap-2 rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-3 py-1.5 text-xs text-[var(--destructive-ink)]"
          >
            <span>{switchError}</span>
            <button
              type="button"
              onClick={() => setSwitchError(null)}
              aria-label="Dismiss error"
              className="rounded p-0.5 hover:bg-[var(--destructive)]/10"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Collapsible 5-Step Adjudicator / Reviewer Walkthrough */}
      {tourOpen && (
        <div className="border-t border-[var(--divider)] bg-background/80">
          <div className="mx-auto max-w-5xl px-5 py-4 sm:px-8 lg:px-10 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-muted-foreground">
                Jump straight to Rentillect&apos;s flagship features — clicking a step
                automatically switches to the right demo persona.
              </p>
              <button
                type="button"
                onClick={() => setTourOpen(false)}
                className="text-xs font-medium text-muted-foreground hover:text-foreground"
              >
                Close
              </button>
            </div>

            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
              {DEMO_REVIEWER_TOUR.map((step) => {
                const visited = visitedIds.includes(step.id);
                const needsSwitch = currentPersona?.id !== step.personaId;
                return (
                  <button
                    key={step.id}
                    type="button"
                    disabled={switchingToId !== null}
                    onClick={() => void handleTourStepClick(step)}
                    className={`group flex flex-col justify-between gap-2.5 rounded-lg border p-3 text-left transition-all disabled:opacity-60 ${
                      visited
                        ? "border-[var(--jade)]/35 bg-[var(--jade-soft)]/50 hover:border-[var(--jade)]"
                        : "border-border bg-card hover:border-primary/45 hover:shadow-xs"
                    }`}
                  >
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between gap-1.5">
                        <span className="rounded border border-border bg-background px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                          {getPersonaBadgeLabel(step.personaId)}
                        </span>
                        {visited ? (
                          <CheckCircle2
                            className="h-3.5 w-3.5 text-[var(--jade)] shrink-0"
                            aria-hidden="true"
                          />
                        ) : (
                          <Circle
                            className="h-3.5 w-3.5 text-muted-foreground/50 shrink-0"
                            aria-hidden="true"
                          />
                        )}
                      </div>
                      <p className="text-xs font-semibold text-foreground leading-snug">
                        {step.title}
                      </p>
                      <p className="text-[11px] text-muted-foreground leading-relaxed line-clamp-3">
                        {step.detail}
                      </p>
                    </div>

                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-primary group-hover:underline">
                      {needsSwitch
                        ? `Switch & open`
                        : "Open now"}
                      <ArrowRight
                        className="h-3 w-3 transition-transform group-hover:translate-x-0.5"
                        aria-hidden="true"
                      />
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
