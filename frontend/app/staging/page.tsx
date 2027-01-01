"use client";

import { useState } from "react";
import { useAuth } from "@/lib/auth";
import { runSimulation } from "@/lib/staging";

export default function Staging() {
  const { session, signInWithGoogle, loading } = useAuth();
  const [checks, setChecks] = useState<Record<string, boolean>>({});
  const [verified, setVerified] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  if (loading || typeof window === "undefined") return null;
  if (window.location.origin !== "http://127.0.0.1:3100") return <p>Staging only</p>;

  async function probe() {
    if (!session) return;
    setBusy(true);
    setVerified("");
    setChecks({});
    setMessage("Checking services…");
    try {
      const response = await fetch("/backend/api/staging/check", {
        method: "POST", headers: { Authorization: "Bearer " + session.access_token },
        signal: AbortSignal.timeout(60000),
      });
      if (!response.ok) throw Error();
      const data = await response.json();
      const names = ["Supabase provisioning", "Gmail", "Drive", "Calendar", "OpenViking", "MiroFish", "LLM"];
      setChecks(Object.fromEntries(names.map(name => [name, data[name] === true])));
      if (!names.every(name => data[name] === true)) throw Error();
      setVerified(session.user.id);
      setMessage("Service checks passed. Prediction untested.");
    } catch {
      setMessage("Checks incomplete. Verify sign-in, credentials and service health.");
    } finally {
      setBusy(false);
    }
  }

  async function simulate() {
    if (!session || session.user.id !== verified) return;
    setBusy(true);
    setMessage("Starting a synthetic prediction…");
    try {
      await runSimulation(setMessage);
    } catch {
      setMessage("Prediction unverified. Check history before retrying. The worker may still be running.");
    } finally {
      setBusy(false);
    }
  }

  const button = "rounded bg-sky-800 px-4 py-2 text-white disabled:opacity-50";
  return <main className="mx-auto max-w-xl space-y-5 p-8">
    <h1 className="text-2xl font-semibold">Predictor staging</h1>
    {!session ? <button className={button} onClick={signInWithGoogle}>Sign in with Google</button> : <>
      <p>Read up to one ID from each Google service and send one short synthetic model prompt.</p>
      <button className={button} disabled={busy} onClick={probe}>Check services</button>
      <ul>{Object.entries(checks).map(([name, ok]) =>
        <li key={name}>{name} — {ok ? "Passed" : "Failed"}</li>)}</ul>
      <p>One round uses a fictional question, excludes personal sources and saves a staging report.
        It can make multiple paid calls. Closing this tab does not stop the worker.</p>
      <button className={button} disabled={busy || session.user.id !== verified}
        onClick={simulate}>Run one paid simulation</button>
      <p role="status">{message}</p>
    </>}
  </main>;
}
