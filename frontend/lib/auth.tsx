"use client";

/**
 * Auth context — wraps the app, exposes the current Supabase session/user, and
 * provides signInWithGoogle / signOut. On first sign-in it POSTs once to
 * /api/users/me/bootstrap so the integration-service provisions an OpenViking
 * user for this account (idempotent server-side).
 */
import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  useRef,
} from "react";
import type { Session, User } from "@supabase/supabase-js";
import { supabase, GOOGLE_SCOPES } from "./supabase";

interface AuthContextValue {
  session: Session | null;
  user: User | null;
  loading: boolean;
  signInWithGoogle: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function bootstrapUser(accessToken: string) {
  try {
    const res = await fetch(`${API_URL}/api/users/me/bootstrap`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
    });
    if (!res.ok) {
      // eslint-disable-next-line no-console
      console.error("Bootstrap failed:", res.status, await res.text());
    }
  } catch (e) {
    // eslint-disable-next-line no-console
    console.error("Bootstrap request error:", e);
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);
  // Guard so bootstrap runs at most once per signed-in user in this browser tab.
  const bootstrappedUserRef = useRef<string | null>(null);

  const bootstrapSession = useCallback((activeSession: Session | null) => {
    if (!activeSession?.access_token || !activeSession.user?.id) return;
    if (bootstrappedUserRef.current === activeSession.user.id) return;

    bootstrappedUserRef.current = activeSession.user.id;
    void bootstrapUser(activeSession.access_token);
  }, []);

  useEffect(() => {
    let mounted = true;

    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return;
      setSession(data.session);
      setLoading(false);
      bootstrapSession(data.session);
    });

    const { data: sub } = supabase.auth.onAuthStateChange((event, newSession) => {
      setSession(newSession);
      setLoading(false);

      // Provision the OpenViking user when Supabase signs in or restores a
      // session from the OAuth redirect URL.
      if (newSession) {
        bootstrapSession(newSession);
      }
      if (event === "SIGNED_OUT") {
        bootstrappedUserRef.current = null;
      }
    });

    return () => {
      mounted = false;
      sub.subscription.unsubscribe();
    };
  }, [bootstrapSession]);

  const signInWithGoogle = useCallback(async () => {
    await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        scopes: GOOGLE_SCOPES,
        redirectTo:
          typeof window !== "undefined" ? window.location.origin : undefined,
        // offline + consent are mandatory to receive a refresh_token from Google.
        queryParams: {
          access_type: "offline",
          prompt: "consent",
        },
      },
    });
  }, []);

  const signOut = useCallback(async () => {
    await supabase.auth.signOut();
  }, []);

  return (
    <AuthContext.Provider
      value={{
        session,
        user: session?.user ?? null,
        loading,
        signInWithGoogle,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
