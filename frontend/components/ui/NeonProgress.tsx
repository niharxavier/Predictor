"use client";

import React from "react";
import { clsx } from "clsx";

type Variant = "primary" | "secondary" | "tertiary";

interface NeonProgressProps {
  value: number; // 0–100
  variant?: Variant;
  label?: string;
  showValue?: boolean;
  className?: string;
}

const variantConfig: Record<
  Variant,
  { gradientFrom: string; gradientTo: string; glowColor: string; labelColor: string }
> = {
  primary: {
    gradientFrom: "#c1fffe",
    gradientTo: "#00e6e6",
    glowColor: "rgba(193,255,254,0.7)",
    labelColor: "#c1fffe",
  },
  secondary: {
    gradientFrom: "#ff51fa",
    gradientTo: "#a900a9",
    glowColor: "rgba(255,81,250,0.7)",
    labelColor: "#ff51fa",
  },
  tertiary: {
    gradientFrom: "#b0ff96",
    gradientTo: "#2eef00",
    glowColor: "rgba(176,255,150,0.7)",
    labelColor: "#b0ff96",
  },
};

export default function NeonProgress({
  value,
  variant = "primary",
  label,
  showValue = false,
  className,
}: NeonProgressProps) {
  const clamped = Math.min(100, Math.max(0, value));
  const cfg = variantConfig[variant];

  return (
    <div className={clsx("w-full", className)}>
      {/* Label row */}
      {(label || showValue) && (
        <div className="flex justify-between items-center mb-1.5">
          {label && (
            <span
              className="font-mono text-[9px] uppercase tracking-[0.15em]"
              style={{ color: cfg.labelColor }}
            >
              {label}
            </span>
          )}
          {showValue && (
            <span
              className="font-mono text-[9px] tabular-nums"
              style={{ color: cfg.labelColor }}
            >
              {clamped.toFixed(0)}%
            </span>
          )}
        </div>
      )}

      {/* Track */}
      <div
        className="relative w-full overflow-hidden"
        style={{
          height: 6,
          backgroundColor: "#25252d",
        }}
      >
        {/* Fill */}
        <div
          className="h-full transition-all duration-500 ease-out"
          style={{
            width: `${clamped}%`,
            background: `linear-gradient(90deg, ${cfg.gradientFrom}, ${cfg.gradientTo})`,
            boxShadow: `0 0 8px ${cfg.glowColor}, 0 0 16px ${cfg.glowColor}`,
          }}
        />
        {/* Scanline shimmer on the fill */}
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0"
          style={{
            width: `${clamped}%`,
            background:
              "linear-gradient(to bottom, rgba(255,255,255,0.12) 0%, transparent 50%, rgba(0,0,0,0.15) 100%)",
          }}
        />
      </div>
    </div>
  );
}
