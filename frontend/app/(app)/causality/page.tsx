"use client";

import { useState } from "react";
import { Loader2, ArrowRight } from "lucide-react";
import { getSimulationGraph, type GraphNode, type GraphEdge } from "@/lib/api";
import NeonCard from "@/components/ui/NeonCard";
import RunPicker from "@/components/RunPicker";

function nodeType(n: GraphNode): string {
  const t = (n.labels || []).find((l) => l && l !== "Entity");
  return t || "Entity";
}

export default function CausalityPage() {
  const [simId, setSimId] = useState<string | null>(null);
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<GraphEdge[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = (id: string) => {
    setSimId(id);
    setLoading(true);
    setError(null);
    setNodes([]);
    setEdges([]);
    getSimulationGraph(id)
      .then((d) => {
        setNodes(d.nodes || []);
        setEdges(d.edges || []);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load graph"))
      .finally(() => setLoading(false));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-['Space_Grotesk'] text-2xl font-black tracking-tight" style={{ color: "#ff51fa" }}>
            CAUSALITY TREE
          </h1>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em]" style={{ color: "#76747b" }}>
            Entities &amp; relationships behind the prediction
          </p>
        </div>
        <RunPicker value={simId} onChange={load} />
      </div>

      {loading && (
        <div className="flex items-center gap-3 py-12 justify-center" style={{ color: "#ff51fa" }}>
          <Loader2 className="w-5 h-5 animate-spin" />
          <span className="font-mono text-xs uppercase tracking-[0.15em]">Mapping graph…</span>
        </div>
      )}

      {error && (
        <NeonCard variant="default" className="!border-l-[#ff716c]">
          <p className="text-sm" style={{ color: "#ff716c" }}>{error}</p>
        </NeonCard>
      )}

      {!loading && !error && simId && nodes.length === 0 && (
        <NeonCard variant="default">
          <p className="text-sm" style={{ color: "#76747b" }}>No graph data for this run.</p>
        </NeonCard>
      )}

      {/* Relationships */}
      {edges.length > 0 && (
        <NeonCard variant="secondary" title="Relationships">
          <div className="space-y-3">
            {edges.map((e) => (
              <div key={e.uuid} className="text-sm">
                <div className="flex items-center flex-wrap gap-2" style={{ color: "#f9f5fd" }}>
                  <span className="font-semibold">{e.source_node_name}</span>
                  <span className="inline-flex items-center gap-1 font-mono text-[9px] uppercase tracking-[0.12em]" style={{ color: "#ff51fa" }}>
                    <ArrowRight className="w-3 h-3" />
                    {e.name}
                    <ArrowRight className="w-3 h-3" />
                  </span>
                  <span className="font-semibold">{e.target_node_name}</span>
                </div>
                {e.fact && <p className="text-xs mt-0.5" style={{ color: "#76747b" }}>{e.fact}</p>}
              </div>
            ))}
          </div>
        </NeonCard>
      )}

      {/* Entities */}
      {nodes.length > 0 && (
        <div>
          <h2 className="font-mono text-[10px] uppercase tracking-[0.18em] mb-3" style={{ color: "#c1fffe" }}>
            Entities ({nodes.length})
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {nodes.map((n) => (
              <NeonCard key={n.uuid} variant="primary">
                <div className="flex items-center justify-between mb-1 gap-2">
                  <h3 className="text-base font-semibold" style={{ color: "#f9f5fd" }}>{n.name}</h3>
                  <span className="font-mono text-[9px] uppercase tracking-[0.1em] px-2 py-0.5"
                    style={{ backgroundColor: "#25252d", color: "#c1fffe" }}>
                    {nodeType(n)}
                  </span>
                </div>
                {n.summary && <p className="text-xs leading-relaxed line-clamp-4" style={{ color: "#76747b" }}>{n.summary}</p>}
              </NeonCard>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
