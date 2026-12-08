/**
 * Rentillect — Public Property Detail Loading Skeleton (Phase 8C)
 */

export default function PropertyDetailLoading() {
  return (
    <div className="min-h-screen bg-background flex flex-col animate-pulse">
      <div className="h-16 border-b border-border bg-card" />
      <div className="mx-auto w-full max-w-6xl px-6 py-8 space-y-6">
        <div className="h-5 w-36 rounded bg-muted" />
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-8 space-y-4">
            <div className="h-80 rounded-lg border border-transparent bg-muted" />
            <div className="h-44 rounded-lg border border-border bg-card" />
          </div>
          <div className="lg:col-span-4 space-y-4">
            <div className="h-64 rounded-lg border border-border bg-card" />
          </div>
        </div>
      </div>
    </div>
  );
}
