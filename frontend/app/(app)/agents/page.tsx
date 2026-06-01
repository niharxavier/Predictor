"use client";

import NeonCard from "@/components/ui/NeonCard";

export default function AgentsPage() {
  return (
    <div className="space-y-6">
      <h1
        className="font-['Space_Grotesk'] text-2xl font-black tracking-tight"
        style={{ color: "#b0ff96" }}
      >
        AGENTS
      </h1>
      <NeonCard variant="tertiary" title="Agent Roster">
        <p className="text-sm" style={{ color: "#76747b" }}>
          Select a simulation to view its agent personas…
        </p>
      </NeonCard>
    </div>
  );
}
