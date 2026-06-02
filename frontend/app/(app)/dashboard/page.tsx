"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Eye, Database, Clock } from "lucide-react";
import {
  getIngestStatus,
  listSimulations,
  type IngestStatus,
  type SimulationListItem,
} from "@/lib/api";
import NeonCard from "@/components/ui/NeonCard";
import NeonButton from "@/components/ui/NeonButton";
import StatusDot from "@/components/ui/StatusDot";

type DotStatus = "active" | "waiting" | "error" | "offline";

function runDot(status: string): { status: DotStatus; label: string } {
  switch (status) {
    case "completed":
    case "complete":
      return { status: "active", label: "DONE" };
    case "running":
      return { status: "waiting", label: "RUNNING" };
    case "failed":
      return { status: "error", label: "FAILED" };
    default:
      return { status: "waiting", label: status.toUpperCase() };
  }
}

export default function DashboardPage() {
  const [ingest, setIngest] = useState<IngestStatus | null>(null);
  const [sims, setSims] = useState<SimulationListItem[]>([]);

  useEffect(() => {
    getIngestStatus().then(setIngest).catch(() => {});
    listSimulations().then((d) => setSims(d.simulations)).catch(() => {});
  }, []);

  const connectorEntries = ingest ? Object.entries(ingest.connectors) : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-['Space_Grotesk'] text-2xl font-black tracking-tight" style={{ color: "#c1fffe" }}>
          DASHBOARD
        </h1>
        <p className="font-mono text-[10px] uppercase tracking-[0.18em]" style={{ color: "#76747b" }}>
          System overview
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Quick start */}
        <NeonCard variant="primary" title="Simulator">
          <div className="flex flex-col gap-4">
            <div className="flex items-center gap-2" style={{ color: "#c1fffe" }}>
              <Eye className="w-5 h-5" />
              <span className="text-sm" style={{ color: "#76747b" }}>Ask a &quot;what if&quot; and run a prediction.</span>
            </div>
            <Link href="/simulator">
              <NeonButton variant="primary" size="sm">Open Simulator</NeonButton>
            </Link>
          </div>
        </NeonCard>

        {/* Data source status */}
        <NeonCard variant="tertiary" title="Data Sources">
          <div className="flex items-center gap-2 mb-3">
            <Database className="w-4 h-4" style={{ color: "#b0ff96" }} />
            <span className="font-mono text-[10px] uppercase tracking-[0.15em]" style={{ color: "#76747b" }}>
              {ingest?.google_connected ? "Google linked" : "Google not linked"}
            </span>
          </div>
          <div className="space-y-2">
            {connectorEntries.length === 0 ? (
              <p className="text-sm" style={{ color: "#76747b" }}>Loading…</p>
            ) : (
              connectorEntries.map(([name, c]) => (
                <div key={name} className="flex items-center justify-between">
                  <span className="text-sm capitalize" style={{ color: "#f9f5fd" }}>{name}</span>
                  <StatusDot status={c.connected ? "active" : "offline"} label={c.connected ? "LINKED" : "—"} />
                </div>
              ))
            )}
          </div>
          <Link href="/data-connectors" className="inline-block mt-4">
            <NeonButton variant="tertiary" size="sm">Manage</NeonButton>
          </Link>
        </NeonCard>

        {/* Recent runs */}
        <NeonCard variant="secondary" title="Recent Runs">
          <div className="flex items-center gap-2 mb-3">
            <Clock className="w-4 h-4" style={{ color: "#ff51fa" }} />
            <span className="font-mono text-[10px] uppercase tracking-[0.15em]" style={{ color: "#76747b" }}>
              {sims.length} total
            </span>
          </div>
          {sims.length === 0 ? (
            <p className="text-sm" style={{ color: "#76747b" }}>No runs yet.</p>
          ) : (
            <div className="space-y-3">
              {sims.slice(0, 4).map((s) => {
                const dot = runDot(s.status);
                return (
                  <div key={s.simulation_id} className="flex items-start justify-between gap-3">
                    <span className="text-sm line-clamp-1" style={{ color: "#f9f5fd" }}>{s.query}</span>
                    <StatusDot status={dot.status} label={dot.label} />
                  </div>
                );
              })}
            </div>
          )}
          <Link href="/simulations" className="inline-block mt-4">
            <NeonButton variant="secondary" size="sm">View Simulations</NeonButton>
          </Link>
        </NeonCard>
      </div>
    </div>
  );
}
