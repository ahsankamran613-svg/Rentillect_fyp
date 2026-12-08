/**
 * Rentillect — Public Properties Discovery Loading Skeleton (Phase 8C)
 */

export default function PropertiesLoading() {
  return (
    <div className="min-h-screen bg-background flex flex-col animate-pulse">
      <div className="h-16 border-b border-border bg-card" />
      <div className="border-b border-border bg-card px-6 py-4">
        <div className="mx-auto max-w-[1440px] flex flex-wrap gap-2">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div key={idx} className="h-9 w-32 rounded-md bg-muted" />
          ))}
        </div>
      </div>
      <div className="mx-auto w-full max-w-[1440px] flex-1 px-6 py-6 grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7 space-y-4">
          {Array.from({ length: 4 }).map((_, idx) => (
            <div
              key={idx}
              className="h-36 rounded-lg border border-border bg-card"
            />
          ))}
        </div>
        <div className="hidden lg:block lg:col-span-5 h-[540px] rounded-lg border border-transparent bg-muted" />
      </div>
    </div>
  );
}
