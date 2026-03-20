"use client";

import React from "react";
import { clsx } from "clsx";

type Status = "active" | "waiting" | "error" | "offline";

interface StatusDotProps {
  status: Status;
  label?: string;
  className?: string;
}

const statusConfig: Record<
  Status,
  { color: string; glow: string; pulseColor: string; pulse: boolean; labelDefault: string }
> = {
  active: {
    color: "#b0ff96",
    glow: "rgba(176,255,150,0.8)",
    pulseColor: "rgba(176,255,150,0.3)",
    pulse: true,
    labelDefault: "ACTIVE",
  },
  waiting: {
    color: "#c1fffe",
    glow: "rgba(193,255,254,0.7)",
    pulseColor: "rgba(193,255,254,0.25)",
    pulse: true,
    labelDefault: "WAITING",
  },
  error: {
    color: "#ff716c",
    glow: "rgba(255,113,108,0.8)",
    pulseColor: "rgba(255,113,108,0.3)",
    pulse: true,
    labelDefault: "ERROR",
  },
  offline: {
    color: "#48474d",
    glow: "rgba(72,71,77,0.4)",
    pulseColor: "transparent",
    pulse: false,
    labelDefault: "OFFLINE",
  },
};

export default function StatusDot({ status, label, className }: StatusDotProps) {
  const cfg = statusConfig[status];
  const displayLabel = label ?? cfg.labelDefault;

  return (
    <div className={clsx("flex items-center gap-2", className)}>
      {/* Outer glow ring + inner dot wrapper */}
      <span className="relative flex items-center justify-center" style={{ width: 10, height: 10 }}>
        {/* Animated pulse ring */}
        {cfg.pulse && (
          <span
            className="absolute inset-0 animate-ping"
            style={{
              borderRadius: "9999px",
              backgroundColor: cfg.pulseColor,
              // Slightly larger than dot for the ring effect
              transform: "scale(1.6)",
            }}
          />
        )}
        {/* Solid dot */}
        <span
          className="relative block"
          style={{
            width: 8,
            height: 8,
            borderRadius: "9999px",
            backgroundColor: cfg.color,
            boxShadow: `0 0 6px ${cfg.glow}, 0 0 12px ${cfg.glow}`,
          }}
        />
      </span>

      {displayLabel && (
        <span
          className="font-mono text-[9px] uppercase tracking-[0.15em]"
          style={{ color: cfg.color }}
        >
          {displayLabel}
        </span>
      )}
    </div>
  );
}
