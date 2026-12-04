/**
 * Rentillect — Auth Architectural Ledger Panel (Civic Navy & Multani Cobalt)
 *
 * Left-column institutional identity panel shared by `/login` and `/signup`,
 * grounding authentication in Pakistan's six statutory rental jurisdictions.
 */

import Link from "next/link";

const JURISDICTIONS = [
  { region: "Islamabad Capital Territory", statute: "IRRO 2001 & 2021 Amendment", isCantonment: false },
  { region: "Punjab", statute: "Punjab Rented Premises Act, 2009", isCantonment: false },
  { region: "Sindh", statute: "Sindh Rented Premises Ordinance, 1979", isCantonment: false },
  { region: "Cantonment Boards", statute: "Cantonments Rent Restriction Act, 1963", isCantonment: true },
  { region: "Khyber Pakhtunkhwa & Balochistan", statute: "Urban Rent Restriction Ordinance, 1959", isCantonment: false },
];

export function AuthLedgerPanel() {
  return (
    <aside className="hidden lg:flex lg:w-[44%] flex-col justify-between kashi-navy-surface text-[#F1F5F9] p-12 border-r border-[var(--navy-border)] border-t-2 border-t-primary">
      <div className="space-y-10">
        <Link href="/" className="inline-flex items-center gap-3">
          <span className="relative flex h-9 w-9 items-center justify-center rounded-lg bg-white text-[var(--navy)] font-heading text-base font-bold shadow-xs">
            R
            <span
              className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-primary ring-2 ring-[var(--navy)]"
              aria-hidden="true"
            />
          </span>
          <span className="font-heading text-xl font-semibold tracking-tight text-white">
            Rentillect
          </span>
        </Link>

        <div className="space-y-4 max-w-md">
          <h1 className="font-heading text-3xl font-semibold leading-tight text-white">
            Structured tenancies for Pakistan’s rental market.
          </h1>
          <p className="text-sm leading-relaxed text-[#CBD5E1]">
            Manage verified NADRA identities, 11-month Kiraya Namas, statutory
            police intimation, and IBAN rent receipts in one place — with one
            account for both landlord and tenant roles.
          </p>
        </div>

        <div className="border-t border-[var(--navy-border)] pt-6 space-y-3">
          <p className="text-xs font-medium text-[#94A8C9]">
            Supported legal regimes
          </p>
          <dl className="divide-y divide-[var(--navy-border)] border-y border-[var(--navy-border)]">
            {JURISDICTIONS.map((item) => (
              <div
                key={item.region}
                className="flex items-baseline justify-between gap-4 py-2.5 text-xs"
              >
                <dt
                  className={`font-medium ${
                    item.isCantonment ? "text-[#FBBF24]" : "text-white"
                  }`}
                >
                  {item.region}
                </dt>
                <dd
                  className={`text-right ${
                    item.isCantonment ? "text-[#FDE68A]" : "text-[#94A8C9]"
                  }`}
                >
                  {item.statute}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </div>

      <p className="text-xs text-[#94A8C9]">
        Private CNICs, leases, and bank records are stored in encrypted private
        buckets and never exposed publicly.
      </p>
    </aside>
  );
}
