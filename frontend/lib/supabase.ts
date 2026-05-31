/**
 * Supabase browser client (singleton).
 *
 * Uses the public anon key — safe to expose to the browser. Auth state is
 * persisted in localStorage and auto-refreshed by supabase-js. The integration
 * service verifies the resulting JWT against Supabase's published JWKS, so the
 * browser never holds any backend secret.
 */
import { createClient } from "@supabase/supabase-js";

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

if (!supabaseUrl || !supabaseAnonKey) {
  // Surface a clear error in dev rather than a cryptic null-deref later.
  // eslint-disable-next-line no-console
  console.error(
    "Missing NEXT_PUBLIC_SUPABASE_URL or NEXT_PUBLIC_SUPABASE_ANON_KEY. " +
      "Add them to frontend/.env.local (see .env.local.example)."
  );
}

// Placeholder fallbacks keep `createClient` from throwing during a build that
// has no env (e.g. CI typecheck/build without secrets). At runtime the real
// NEXT_PUBLIC_* values are inlined, so auth works in the browser as normal.
const PLACEHOLDER_URL = "https://placeholder.supabase.co";
const PLACEHOLDER_KEY = "placeholder-anon-key";

export const supabase = createClient(
  supabaseUrl || PLACEHOLDER_URL,
  supabaseAnonKey || PLACEHOLDER_KEY,
  {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true,
    },
  }
);

// Google scopes requested at signup. Gmail/Calendar/Drive are all read-only.
export const GOOGLE_SCOPES = [
  "https://www.googleapis.com/auth/gmail.readonly",
  "https://www.googleapis.com/auth/calendar.readonly",
  "https://www.googleapis.com/auth/drive.readonly",
].join(" ");
