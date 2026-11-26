/**
 * Rentillect — Public Properties Discovery Loading Skeleton (Phase 8C)
 */

export default function PropertiesLoading() {
  return (
    <div className="min-h-screen bg-[#F7F8F6] flex flex-col animate-pulse">
      <div className="h-16 border-b border-[#D5DED8] bg-white" />
      <div className="border-b border-[#D5DED8] bg-white px-6 py-4">
        <div className="mx-auto max-w-[1440px] flex flex-wrap gap-2">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div key={idx} className="h-9 w-32 rounded-md bg-[#E6ECE8]" />
          ))}
        </div>
      </div>
      <div className="mx-auto w-full max-w-[1440px] flex-1 px-6 py-6 grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7 space-y-4">
          {Array.from({ length: 4 }).map((_, idx) => (
            <div
              key={idx}
              className="h-36 rounded-lg border border-[#D5DED8] bg-white"
            />
          ))}
        </div>
        <div className="hidden lg:block lg:col-span-5 h-[540px] rounded-lg border border-[#D5DED8] bg-[#E6ECE8]" />
      </div>
    </div>
  );
}
