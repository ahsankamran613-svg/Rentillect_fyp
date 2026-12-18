"use client";

/**
 * Rentillect — Public Property Reviews & Visit Feedback Panel
 *
 * Visible to all users viewing a listing. Any logged-in non-owner can submit
 * or update a review after visiting or evaluating a property. Reviewers who
 * previously chatted, applied, or leased on this property receive an automatic
 * Verified Visitor / Applicant / Tenant badge.
 */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  MessageSquarePlus,
  ShieldCheck,
  Star,
  Trash2,
} from "lucide-react";

import {
  deletePropertyReview,
  fetchPropertyReviews,
  submitPropertyReview,
} from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import type { PropertyReview, PropertyReviewsResponse } from "@/types";

interface PropertyReviewsPanelProps {
  propertyId: string;
  ownerId: string;
}

function getVerificationBadgeLabel(
  basis: PropertyReview["verification_basis"]
): string {
  if (basis === "lease") return "Verified tenant";
  if (basis === "application") return "Verified applicant";
  if (basis === "chat") return "Verified inquiry";
  return "Verified";
}

export function PropertyReviewsPanel({
  propertyId,
  ownerId,
}: PropertyReviewsPanelProps) {
  const [data, setData] = useState<PropertyReviewsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [rating, setRating] = useState<number>(4);
  const [title, setTitle] = useState("");
  const [comment, setComment] = useState("");
  const [conditionMatch, setConditionMatch] = useState<boolean>(true);
  const [visitedAt, setVisitedAt] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [formSuccess, setFormSuccess] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadReviews = useCallback(async () => {
    try {
      const res = await fetchPropertyReviews(propertyId);
      setData(res);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load property reviews."
      );
    } finally {
      setLoading(false);
    }
  }, [propertyId]);

  useEffect(() => {
    let active = true;
    loadReviews();
    createClient()
      .auth.getSession()
      .then(({ data: sessionData }) => {
        if (!active) return;
        const session = sessionData.session;
        setAccessToken(session?.access_token ?? null);
        setCurrentUserId(session?.user?.id ?? null);
      })
      .catch(() => {
        // Ignore offline/test environment
      });
    return () => {
      active = false;
    };
  }, [loadReviews]);

  const isOwner = Boolean(currentUserId && currentUserId === ownerId);
  const myExistingReview = data?.reviews.find(
    (r) => currentUserId && r.reviewer_id === currentUserId
  );

  function openEditor() {
    if (myExistingReview) {
      setRating(myExistingReview.rating);
      setTitle(myExistingReview.title ?? "");
      setComment(myExistingReview.comment);
      setConditionMatch(myExistingReview.condition_match);
      setVisitedAt(myExistingReview.visited_at ?? "");
    }
    setFormError(null);
    setFormSuccess(null);
    setFormOpen(true);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!accessToken) return;
    if (comment.trim().length < 10) {
      setFormError("Please write at least 10 characters describing your experience or visit.");
      return;
    }

    setSubmitting(true);
    setFormError(null);
    setFormSuccess(null);
    try {
      await submitPropertyReview(accessToken, propertyId, {
        rating,
        title: title.trim() || null,
        comment: comment.trim(),
        condition_match: conditionMatch,
        visited_at: visitedAt || null,
      });
      await loadReviews();
      setFormOpen(false);
      setFormSuccess(
        myExistingReview
          ? "Your review has been updated."
          : "Your review is now live for all visitors."
      );
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to save your review."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(reviewId: string) {
    if (!accessToken) return;
    setDeletingId(reviewId);
    try {
      await deletePropertyReview(accessToken, propertyId, reviewId);
      await loadReviews();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not delete review."
      );
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <section
      aria-label="Property reviews"
      className="rounded-xl border border-border bg-card shadow-xs p-5 space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <h2 className="font-heading text-base font-semibold text-foreground">
            Visitor &amp; tenant reviews
          </h2>
          {data && data.review_count > 0 ? (
            <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1 font-semibold text-foreground tabular-nums">
                <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-hidden="true" />
                {data.average_rating?.toFixed(1)} / 5
              </span>
              <span>
                {data.review_count} {data.review_count === 1 ? "review" : "reviews"}
              </span>
              {data.condition_match_pct !== null && (
                <span className="inline-flex items-center gap-1 text-[var(--jade-ink)]">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {data.condition_match_pct}% matched description
                </span>
              )}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">
              Visited this property? Share whether the actual condition matched the listing photos and description.
            </p>
          )}
        </div>

        {!isOwner && (
          currentUserId ? (
            <button
              type="button"
              onClick={openEditor}
              className="inline-flex items-center gap-1.5 rounded-md border border-primary/30 bg-[var(--primary-soft)] px-3 py-1.5 text-xs font-medium text-primary hover:bg-primary hover:text-white transition-colors"
            >
              <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
              {myExistingReview ? "Edit your review" : "Write a review"}
            </button>
          ) : (
            <Link
              href={`/login?next=${encodeURIComponent(`/properties/${propertyId}`)}`}
              className="inline-flex items-center gap-1.5 rounded-md border border-border bg-background px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
            >
              <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
              Sign in to review
            </Link>
          )
        )}
      </div>

      {formSuccess && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg bg-[var(--jade-soft)] px-3.5 py-2.5 text-xs font-medium text-[var(--jade-ink)]"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{formSuccess}</span>
        </div>
      )}

      {formOpen && (
        <form
          onSubmit={handleSubmit}
          className="rounded-lg border border-border bg-background p-4 space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold text-foreground">
              {myExistingReview ? "Update your review" : "Share your visit or tenancy feedback"}
            </p>
            <button
              type="button"
              onClick={() => setFormOpen(false)}
              className="text-xs text-muted-foreground hover:text-foreground"
            >
              Cancel
            </button>
          </div>

          {formError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-md bg-[var(--destructive-soft)] px-3 py-2 text-xs text-[var(--destructive-ink)]"
            >
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{formError}</span>
            </div>
          )}

          <div className="space-y-1.5">
            <span className="block text-xs font-medium text-foreground">
              Overall rating
            </span>
            <div className="flex items-center gap-1.5" role="radiogroup" aria-label="Star rating">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setRating(star)}
                  aria-label={`${star} star${star > 1 ? "s" : ""}`}
                  className="rounded p-1 hover:bg-muted"
                >
                  <Star
                    className={`h-5 w-5 ${
                      star <= rating
                        ? "fill-amber-400 text-amber-400"
                        : "text-muted-foreground/40"
                    }`}
                  />
                </button>
              ))}
              <span className="ml-1 text-xs font-medium text-muted-foreground tabular-nums">
                {rating} / 5
              </span>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label htmlFor="review-title" className="block text-xs font-medium text-foreground">
                Short headline (optional)
              </label>
              <input
                id="review-title"
                type="text"
                maxLength={150}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Older kitchen than shown in photos"
                className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="review-visited-at" className="block text-xs font-medium text-foreground">
                Visit date (optional)
              </label>
              <input
                id="review-visited-at"
                type="date"
                value={visitedAt}
                onChange={(e) => setVisitedAt(e.target.value)}
                className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <span className="block text-xs font-medium text-foreground">
              Did the property match its listing photos &amp; description?
            </span>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setConditionMatch(true)}
                className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                  conditionMatch
                    ? "border-[var(--jade)] bg-[var(--jade-soft)] text-[var(--jade-ink)]"
                    : "border-border bg-card text-muted-foreground hover:bg-muted"
                }`}
              >
                Yes, matched description
              </button>
              <button
                type="button"
                onClick={() => setConditionMatch(false)}
                className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                  !conditionMatch
                    ? "border-[var(--destructive)] bg-[var(--destructive-soft)] text-[var(--destructive-ink)]"
                    : "border-border bg-card text-muted-foreground hover:bg-muted"
                }`}
              >
                No, differed / older condition
              </button>
            </div>
          </div>

          <div className="space-y-1">
            <label htmlFor="review-comment" className="block text-xs font-medium text-foreground">
              Your review
            </label>
            <textarea
              id="review-comment"
              rows={3}
              required
              minLength={10}
              maxLength={2000}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Describe the property condition, neighborhood, water/electricity setup, or anything future tenants should know..."
              className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground"
            />
          </div>

          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => setFormOpen(false)}
              className="rounded-md border border-border bg-card px-3.5 py-2 text-xs font-medium text-foreground hover:bg-muted"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
              {myExistingReview ? "Update review" : "Post review"}
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="flex items-center gap-2 py-4 text-xs text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          <span>Loading reviews...</span>
        </div>
      ) : error ? (
        <p className="text-xs text-[var(--destructive)]">{error}</p>
      ) : !data || data.reviews.length === 0 ? (
        <p className="rounded-lg border border-dashed border-border bg-background/60 px-4 py-5 text-center text-xs text-muted-foreground">
          No reviews yet. Be the first to review this property after visiting.
        </p>
      ) : (
        <ul className="divide-y divide-[var(--divider)]">
          {data.reviews.map((rev) => (
            <li key={rev.id} className="py-4 first:pt-1 last:pb-1 space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-foreground">
                      {rev.reviewer_name}
                    </span>
                    {rev.is_verified && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-[var(--jade-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--jade-ink)]">
                        <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                        {getVerificationBadgeLabel(rev.verification_basis)}
                      </span>
                    )}
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        rev.condition_match
                          ? "bg-muted text-muted-foreground"
                          : "bg-[var(--destructive-soft)] text-[var(--destructive-ink)]"
                      }`}
                    >
                      {rev.condition_match ? "Matched listing" : "Condition differed"}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-0.5">
                      {Array.from({ length: 5 }).map((_, idx) => (
                        <Star
                          key={idx}
                          className={`h-3.5 w-3.5 ${
                            idx < rev.rating
                              ? "fill-amber-400 text-amber-400"
                              : "text-muted-foreground/30"
                          }`}
                          aria-hidden="true"
                        />
                      ))}
                    </span>
                    {rev.visited_at && <span>Visited {rev.visited_at}</span>}
                  </div>
                </div>

                {currentUserId && rev.reviewer_id === currentUserId && (
                  <button
                    type="button"
                    disabled={deletingId === rev.id}
                    onClick={() => handleDelete(rev.id)}
                    className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-muted-foreground hover:bg-[var(--destructive-soft)] hover:text-[var(--destructive-ink)]"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Delete
                  </button>
                )}
              </div>

              {rev.title && (
                <p className="text-sm font-medium text-foreground">{rev.title}</p>
              )}
              <p className="text-sm leading-relaxed text-muted-foreground whitespace-pre-line">
                {rev.comment}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
