"use client";

/**
 * Layout for all authenticated app pages. Centralizes the auth gate that
 * used to live inline in app/page.tsx:
 *   loading  -> full-screen spinner
 *   no session -> LoginScreen
 *   signed in  -> the Predictor shell (header + sidebar) around the page.
 *
 * The (app) route group does not change URLs, so the Sidebar's /dashboard,
 * /simulator, … links resolve to these pages.
 */
import { Loader2 } from "lucide-react";
import AppLayout from "@/components/layout/AppLayout";
import LoginScreen from "@/components/LoginScreen";
import { useAuth } from "@/lib/auth";

export default function AppGroupLayout({ children }: { children: React.ReactNode }) {
  const { session, loading } = useAuth();

  if (loading) {
    return (
      <div
        className="min-h-screen flex items-center justify-center"
        style={{ backgroundColor: "#0e0e13" }}
      >
        <Loader2 className="w-8 h-8 animate-spin" style={{ color: "#c1fffe" }} />
      </div>
    );
  }

  if (!session) {
    return <LoginScreen />;
  }

  return <AppLayout>{children}</AppLayout>;
}
