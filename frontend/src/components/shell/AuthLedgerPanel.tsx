/**
 * Rentillect — Auth Architectural Ledger Panel (Phase 1 / Module 1)
 *
 * Left-column institutional identity panel shared by `/login` and `/signup`,
 * grounding authentication in Pakistan's six statutory rental jurisdictions.
 */

import Link from "next/link";

const JURISDICTIONS = [
  { region: "Islamabad Capital Territory", statute: "IRRO 2001 & 2021 Amendment" },
  { region: "Punjab", statute: "Punjab Rented Premises Act, 2009" },
  { region: "Sindh", statute: "Sindh Rented Premises Ordinance, 1979" },
  { region: "Cantonment Boards", statute: "Cantonments Rent Restriction Act, 1963" },
  { region: "Khyber Pakhtunkhwa & Balochistan", statute: "Urban Rent Restriction Ordinance, 1959" },
];

export function AuthLedgerPanel() {
  return (
    <aside className="hidden lg:flex lg:w-[44%] flex-col justify-between bg-[#0F3D2E] text-[#F2F6F3] p-12 border-r border-[#1e5240]">
      <div className="space-y-10">
        <Link href="/" className="inline-flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-white text-[#0F3D2E] font-heading text-base font-bold">
            R
          </span>
          <span className="font-heading text-xl font-semibold tracking-tight text-white">
            Rentillect
          </span>
        </Link>

        <div className="space-y-4 max-w-md">
          <h1 className="font-heading text-3xl font-semibold leading-tight text-white">
            Structured tenancies for Pakistan’s rental market.
          </h1>
          <p className="text-sm leading-relaxed text-[#c6dcd2]">
            Manage verified NADRA identities, 11-month Kiraya Namas, statutory
            police intimation, and IBAN rent receipts in one place — with one
            account for both landlord and tenant roles.
          </p>
        </div>

        <div className="border-t border-[#1e5240] pt-6 space-y-3">
          <p className="text-xs font-medium text-[#9fc2b3]">
            Supported legal regimes
          </p>
          <dl className="divide-y divide-[#1b4a3a] border-y border-[#1b4a3a]">
            {JURISDICTIONS.map((item) => (
              <div
                key={item.region}
                className="flex items-baseline justify-between gap-4 py-2.5 text-xs"
              >
                <dt className="font-medium text-white">{item.region}</dt>
                <dd className="text-right text-[#b5d0c4]">{item.statute}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>

      <p className="text-xs text-[#8db2a2]">
        Private CNICs, leases, and bank records are stored in encrypted private
        buckets and never exposed publicly.
      </p>
    </aside>
  );
}
