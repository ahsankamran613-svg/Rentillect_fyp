/**
 * Rentillect — Browser Supabase Client (Phase 1 / Module 1)
 *
 * Creates a cookie-synced Supabase browser client via `@supabase/ssr` for
 * client components handling sign-in, sign-up, and session token retrieval.
 */

import { createBrowserClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";

let browserClient: SupabaseClient | null = null;

export function createClient(): SupabaseClient {
  if (browserClient) return browserClient;

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!url || !anonKey) {
    throw new Error(
      "Missing NEXT_PUBLIC_SUPABASE_URL or NEXT_PUBLIC_SUPABASE_ANON_KEY in frontend/.env.local"
    );
  }

  browserClient = createBrowserClient(url, anonKey);
  return browserClient;
}
