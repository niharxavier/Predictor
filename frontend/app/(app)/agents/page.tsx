"use client";

import { useState } from "react";
import { Loader2, User } from "lucide-react";
import { getSimulationAgents } from "@/lib/api";
import NeonCard from "@/components/ui/NeonCard";
import RunPicker from "@/components/RunPicker";

type Agent = Record<string, any>;

export default function AgentsPage() {
  const [simId, setSimId] = useState<string | null>(null);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = (id: string) => {
    setSimId(id);
    setLoading(true);
    setError(null);
    setAgents([]);
    getSimulationAgents(id)
      .then((d) => setAgents(d.agents || []))
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load agents"))
      .finally(() => setLoading(false));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-['Space_Grotesk'] text-2xl font-black tracking-tight" style={{ color: "#b0ff96" }}>
            AGENTS
          </h1>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em]" style={{ color: "#76747b" }}>
            Personas that simulated this prediction
          </p>
        </div>
        <RunPicker value={simId} onChange={load} />
      </div>

      {loading && (
        <div className="flex items-center gap-3 py-12 justify-center" style={{ color: "#b0ff96" }}>
          <Loader2 className="w-5 h-5 animate-spin" />
          <span className="font-mono text-xs uppercase tracking-[0.15em]">Loading agents…</span>
        </div>
      )}

      {error && (
        <NeonCard variant="default" className="!border-l-[#ff716c]">
          <p className="text-sm" style={{ color: "#ff716c" }}>{error}</p>
        </NeonCard>
      )}

      {!loading && !error && agents.length === 0 && simId && (
        <NeonCard variant="default">
          <p className="text-sm" style={{ color: "#76747b" }}>No agents found for this run.</p>
        </NeonCard>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {agents.map((a, i) => {
          const name = a.name || a.user_name || a.username || `Agent ${i}`;
          const handle = a.username || a.user_name;
          const chips = [a.profession, a.country, a.mbti, a.age ? `age ${a.age}` : null].filter(Boolean);
          const topics: string[] = Array.isArray(a.interested_topics) ? a.interested_topics : [];
          return (
            <NeonCard key={a.user_id ?? i} variant="tertiary">
              <div className="flex items-start gap-3 mb-3">
                <div
                  className="w-10 h-10 flex items-center justify-center flex-shrink-0"
                  style={{ backgroundColor: "rgba(176,255,150,0.1)", border: "1px solid rgba(176,255,150,0.4)", color: "#b0ff96" }}
                >
                  <User className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <h3 className="text-base font-semibold" style={{ color: "#f9f5fd" }}>{name}</h3>
                  {handle && (
                    <p className="font-mono text-[10px]" style={{ color: "#76747b" }}>@{handle}</p>
                  )}
                </div>
              </div>

              {chips.length > 0 && (
                <div className="flex flex-wrap gap-1.5 mb-3">
                  {chips.map((c, j) => (
                    <span key={j} className="font-mono text-[9px] uppercase tracking-[0.1em] px-2 py-0.5"
                      style={{ backgroundColor: "#25252d", color: "#b0ff96" }}>
                      {String(c)}
                    </span>
                  ))}
                </div>
              )}

              {a.bio && <p className="text-sm mb-2" style={{ color: "#f9f5fd" }}>{a.bio}</p>}
              {a.persona && (
                <p className="text-xs leading-relaxed line-clamp-4" style={{ color: "#76747b" }}>{a.persona}</p>
              )}
              {topics.length > 0 && (
                <p className="font-mono text-[9px] uppercase tracking-[0.1em] mt-3" style={{ color: "#48474d" }}>
                  {topics.slice(0, 6).join(" · ")}
                </p>
              )}
            </NeonCard>
          );
        })}
      </div>
    </div>
  );
}
