"use client";

/**
 * Root route. The real app lives under the (app) route group (/dashboard,
 * /simulator, …). We land here after the Supabase OAuth redirect, so we wait
 * for auth to settle (which lets supabase-js process the callback) and then
 * send the user into the app shell at /dashboard.
 */
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/lib/auth";

export default function RootRedirect() {
  const { loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading) router.replace("/dashboard");
  }, [loading, router]);

  return (
    <div
      className="min-h-screen flex items-center justify-center"
      style={{ backgroundColor: "#0e0e13" }}
    >
      <Loader2 className="w-8 h-8 animate-spin" style={{ color: "#c1fffe" }} />
    </div>
  );
}
