"use client";

import { useEffect, useState } from "react";
import { Activity, Loader2, RefreshCw } from "lucide-react";
import { listSimulations, type SimulationListItem } from "@/lib/api";
import NeonCard from "@/components/ui/NeonCard";
import NeonButton from "@/components/ui/NeonButton";
import StatusDot from "@/components/ui/StatusDot";

type DotStatus = "active" | "waiting" | "error" | "offline";

function statusDot(status: string): { status: DotStatus; label: string } {
  switch (status) {
    case "completed":
    case "complete":
      return { status: "active", label: "COMPLETED" };
    case "running":
      return { status: "waiting", label: "RUNNING" };
    case "failed":
      return { status: "error", label: "FAILED" };
    default:
      return { status: "waiting", label: status.toUpperCase() };
  }
}

export default function SimulationsList() {
  const [simulations, setSimulations] = useState<SimulationListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSimulations = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listSimulations();
      setSimulations(data.simulations);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load simulations");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadSimulations();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1
            className="font-['Space_Grotesk'] text-2xl font-black tracking-tight"
            style={{ color: "#c1fffe" }}
          >
            SIMULATIONS
          </h1>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em]" style={{ color: "#76747b" }}>
            Prediction run history
          </p>
        </div>
        <NeonButton variant="primary" size="sm" onClick={() => void loadSimulations()} disabled={loading}>
          <span className="flex items-center gap-2">
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </span>
        </NeonButton>
      </div>

      {error && (
        <NeonCard variant="default" className="!border-l-[#ff716c]">
          <p className="text-sm" style={{ color: "#ff716c" }}>{error}</p>
        </NeonCard>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-12" style={{ color: "#c1fffe" }}>
          <Loader2 className="w-5 h-5 animate-spin mr-3" />
          <span className="font-mono text-xs uppercase tracking-[0.15em]">Loading runs…</span>
        </div>
      ) : simulations.length === 0 ? (
        <NeonCard variant="default">
          <div className="text-center py-10">
            <Activity className="w-14 h-14 mx-auto mb-4" style={{ color: "#48474d" }} />
            <p className="text-base mb-1" style={{ color: "#f9f5fd" }}>No simulations yet</p>
            <p className="text-sm" style={{ color: "#76747b" }}>
              Ask a question in the Simulator to create your first run.
            </p>
          </div>
        </NeonCard>
      ) : (
        <div className="space-y-4">
          {simulations.map((sim) => {
            const dot = statusDot(sim.status);
            return (
              <NeonCard
                key={sim.simulation_id}
                variant={dot.status === "error" ? "secondary" : "primary"}
              >
                <div className="flex items-start justify-between gap-4 mb-4">
                  <div className="flex-1 min-w-0">
                    <h3 className="text-lg font-semibold mb-2" style={{ color: "#f9f5fd" }}>
                      {sim.query}
                    </h3>
                    <p className="text-xs" style={{ color: "#76747b" }}>
                      ID:{" "}
                      <code className="font-mono px-2 py-0.5" style={{ backgroundColor: "#25252d", color: "#c1fffe" }}>
                        {sim.simulation_id}
                      </code>
                    </p>
                  </div>
                  <StatusDot status={dot.status} label={dot.label} />
                </div>

                <div className="grid grid-cols-3 gap-4 text-sm">
                  <div>
                    <p className="font-mono text-[9px] uppercase tracking-[0.15em] mb-1" style={{ color: "#76747b" }}>Created</p>
                    <p style={{ color: "#f9f5fd" }}>{new Date(sim.created_at).toLocaleString()}</p>
                  </div>
                  <div>
                    <p className="font-mono text-[9px] uppercase tracking-[0.15em] mb-1" style={{ color: "#76747b" }}>Updated</p>
                    <p style={{ color: "#f9f5fd" }}>{new Date(sim.updated_at).toLocaleString()}</p>
                  </div>
                  <div>
                    <p className="font-mono text-[9px] uppercase tracking-[0.15em] mb-1" style={{ color: "#76747b" }}>Status</p>
                    <p className="capitalize" style={{ color: "#f9f5fd" }}>{sim.status}</p>
                  </div>
                </div>
              </NeonCard>
            );
          })}
        </div>
      )}
    </div>
  );
}
