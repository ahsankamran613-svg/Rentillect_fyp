/**
 * Rentillect — Architectural Home Brand Mark (Civic Navy & Multani Cobalt)
 *
 * Bespoke geometric house-and-arch emblem reflecting Pakistani residential
 * architecture and institutional tenancy governance. Replaces the placeholder
 * "R" monogram across public navigation, dashboard sidebar, and auth surfaces.
 */

interface RentillectLogoProps {
  /** "navy" for light surfaces (Civic Navy tile); "light" for dark navy rails (White tile). */
  variant?: "navy" | "light";
  /** Tile dimensions; "responsive" scales from 28px (mobile) to 32px (sm+). */
  size?: "sm" | "md" | "lg" | "responsive";
  /** Optional status/role accent dot rendered at the top-right corner of the tile. */
  dotClassName?: string;
  /** Ring class matching the surrounding surface behind the corner dot. */
  dotRingClassName?: string;
  className?: string;
}

const SIZE_MAP = {
  sm: { box: "h-7 w-7", svg: "h-[18px] w-[18px]", dot: "h-2 w-2" },
  md: { box: "h-8 w-8", svg: "h-5 w-5", dot: "h-2.5 w-2.5" },
  lg: { box: "h-9 w-9", svg: "h-[22px] w-[22px]", dot: "h-2.5 w-2.5" },
  responsive: {
    box: "h-7 w-7 sm:h-8 sm:w-8",
    svg: "h-[18px] w-[18px] sm:h-5 sm:w-5",
    dot: "h-2 w-2",
  },
} as const;

export function RentillectLogo({
  variant = "navy",
  size = "md",
  dotClassName,
  dotRingClassName = "ring-card",
  className = "",
}: RentillectLogoProps) {
  const dims = SIZE_MAP[size];
  const isLight = variant === "light";

  return (
    <span
      className={`relative inline-flex shrink-0 items-center justify-center rounded-lg shadow-xs ${
        isLight ? "bg-card" : "bg-brand-gradient shadow-glow"
      } ${dims.box} ${className}`}
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={dims.svg}
      >
        {/* Architectural pitched roofline in Multani Cobalt / luminous sky accent */}
        <path
          d="M12 3.5L21 10.6L19.55 12.15L12 6.2L4.45 12.15L3 10.6L12 3.5Z"
          fill={isLight ? "#1D4ED8" : "#BFDBFE"}
        />
        {/* House walls with arched doorway cutout */}
        <path
          d="M5.75 12.15L12 7.25L18.25 12.15V18.75C18.25 19.44 17.69 20 17 20H14.35V15.35C14.35 14.05 13.3 13 12 13C10.7 13 9.65 14.05 9.65 15.35V20H7C6.31 20 5.75 19.44 5.75 18.75V12.15Z"
          fill={isLight ? "#13213C" : "#FFFFFF"}
        />
      </svg>

      {dotClassName && (
        <span
          className={`absolute -right-0.5 -top-0.5 rounded-full ring-2 ${dims.dot} ${dotRingClassName} ${dotClassName}`}
          aria-hidden="true"
        />
      )}
    </span>
  );
}
