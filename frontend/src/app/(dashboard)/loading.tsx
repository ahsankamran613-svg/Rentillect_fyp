/**
 * Rentillect — Authenticated Workspace Loading Skeleton (Phase 8C)
 */

export default function DashboardLoading() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="space-y-2 border-b border-[#D5DED8] pb-4">
        <div className="h-7 w-56 rounded bg-[#E6ECE8]" />
        <div className="h-4 w-80 max-w-full rounded bg-[#EDF2EE]" />
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        {Array.from({ length: 3 }).map((_, idx) => (
          <div
            key={idx}
            className="h-28 rounded-lg border border-[#D5DED8] bg-white"
          />
        ))}
      </div>
      <div className="h-64 rounded-lg border border-[#D5DED8] bg-white" />
    </div>
  );
}
