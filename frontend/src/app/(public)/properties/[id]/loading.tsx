/**
 * Rentillect — Public Property Detail Loading Skeleton (Phase 8C)
 */

export default function PropertyDetailLoading() {
  return (
    <div className="min-h-screen bg-[#F7F8F6] flex flex-col animate-pulse">
      <div className="h-16 border-b border-[#D5DED8] bg-white" />
      <div className="mx-auto w-full max-w-6xl px-6 py-8 space-y-6">
        <div className="h-5 w-36 rounded bg-[#E6ECE8]" />
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-8 space-y-4">
            <div className="h-80 rounded-lg border border-[#D5DED8] bg-[#E6ECE8]" />
            <div className="h-44 rounded-lg border border-[#D5DED8] bg-white" />
          </div>
          <div className="lg:col-span-4 space-y-4">
            <div className="h-64 rounded-lg border border-[#D5DED8] bg-white" />
          </div>
        </div>
      </div>
    </div>
  );
}
