"use client";

import { useEffect, useRef, useState } from "react";
import { listSimulations, type SimulationListItem } from "@/lib/api";

interface RunPickerProps {
  value: string | null;
  onChange: (simulationId: string) => void;
}

/**
 * Dropdown of the caller's simulations, shared by the Agents and Causality
 * views. Auto-selects a sensible default once loaded (most recent completed
 * run, else the most recent).
 */
export default function RunPicker({ value, onChange }: RunPickerProps) {
  const [sims, setSims] = useState<SimulationListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const defaultedRef = useRef(false);

  useEffect(() => {
    listSimulations()
      .then((d) => {
        setSims(d.simulations);
        if (!defaultedRef.current && !value && d.simulations.length) {
          defaultedRef.current = true;
          const def =
            d.simulations.find((s) => s.status === "completed") ?? d.simulations[0];
          onChange(def.simulation_id);
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="flex items-center gap-3">
      <span className="font-mono text-[10px] uppercase tracking-[0.18em]" style={{ color: "#76747b" }}>
        Run
      </span>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        disabled={loading || sims.length === 0}
        className="px-3 py-2 text-sm focus:outline-none max-w-md"
        style={{ backgroundColor: "#25252d", border: "1px solid rgba(72,71,77,0.5)", color: "#f9f5fd" }}
      >
        {sims.length === 0 ? (
          <option value="">{loading ? "Loading…" : "No simulations yet"}</option>
        ) : (
          sims.map((s) => (
            <option key={s.simulation_id} value={s.simulation_id}>
              {s.query.length > 60 ? s.query.slice(0, 60) + "…" : s.query} ({s.status})
            </option>
          ))
        )}
      </select>
    </div>
  );
}
