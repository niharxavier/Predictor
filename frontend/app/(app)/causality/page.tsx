"use client";

import NeonCard from "@/components/ui/NeonCard";

export default function CausalityPage() {
  return (
    <div className="space-y-6">
      <h1
        className="font-['Space_Grotesk'] text-2xl font-black tracking-tight"
        style={{ color: "#ff51fa" }}
      >
        CAUSALITY TREE
      </h1>
      <NeonCard variant="secondary" title="Knowledge Graph">
        <p className="text-sm" style={{ color: "#76747b" }}>
          Select a simulation to map its entities and relationships…
        </p>
      </NeonCard>
    </div>
  );
}
