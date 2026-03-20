"use client";

import React from "react";
import { clsx } from "clsx";

type Variant = "primary" | "secondary" | "tertiary" | "default";

interface NeonCardProps {
  variant?: Variant;
  children: React.ReactNode;
  className?: string;
  title?: string;
}

const variantConfig: Record<
  Variant,
  {
    cornerColor: string;
    titleColor: string;
    borderLeft: string;
    bg: string;
    glow: string;
  }
> = {
  primary: {
    cornerColor: "rgba(193,255,254,0.5)",
    titleColor: "#c1fffe",
    borderLeft: "2px solid rgba(193,255,254,0.4)",
    bg: "#19191f",
    glow: "0 0 30px rgba(193,255,254,0.06)",
  },
  secondary: {
    cornerColor: "rgba(255,81,250,0.5)",
    titleColor: "#ff51fa",
    borderLeft: "2px solid rgba(255,81,250,0.4)",
    bg: "#19191f",
    glow: "0 0 30px rgba(255,81,250,0.06)",
  },
  tertiary: {
    cornerColor: "rgba(176,255,150,0.5)",
    titleColor: "#b0ff96",
    borderLeft: "2px solid rgba(176,255,150,0.4)",
    bg: "#19191f",
    glow: "0 0 30px rgba(176,255,150,0.06)",
  },
  default: {
    cornerColor: "rgba(72,71,77,0.6)",
    titleColor: "#f9f5fd",
    borderLeft: "2px solid rgba(72,71,77,0.3)",
    bg: "#131319",
    glow: "0 0 30px rgba(0,0,0,0.4)",
  },
};

// Corner bracket size in px
const BRACKET = 14;

export default function NeonCard({
  variant = "default",
  children,
  className,
  title,
}: NeonCardProps) {
  const cfg = variantConfig[variant];

  const cornerBase: React.CSSProperties = {
    position: "absolute",
    width: BRACKET,
    height: BRACKET,
    pointerEvents: "none",
  };

  return (
    <div
      className={clsx("relative p-5 overflow-hidden", className)}
      style={{
        backgroundColor: cfg.bg,
        borderLeft: cfg.borderLeft,
        boxShadow: cfg.glow,
        // subtle ghost border on remaining sides
        outline: "1px solid rgba(72,71,77,0.15)",
      }}
    >
      {/* Top-left bracket */}
      <span
        aria-hidden
        style={{
          ...cornerBase,
          top: 0,
          left: 0,
          borderTop: `1px solid ${cfg.cornerColor}`,
          borderLeft: `1px solid ${cfg.cornerColor}`,
        }}
      />
      {/* Top-right bracket */}
      <span
        aria-hidden
        style={{
          ...cornerBase,
          top: 0,
          right: 0,
          borderTop: `1px solid ${cfg.cornerColor}`,
          borderRight: `1px solid ${cfg.cornerColor}`,
        }}
      />
      {/* Bottom-left bracket */}
      <span
        aria-hidden
        style={{
          ...cornerBase,
          bottom: 0,
          left: 0,
          borderBottom: `1px solid ${cfg.cornerColor}`,
          borderLeft: `1px solid ${cfg.cornerColor}`,
        }}
      />
      {/* Bottom-right bracket */}
      <span
        aria-hidden
        style={{
          ...cornerBase,
          bottom: 0,
          right: 0,
          borderBottom: `1px solid ${cfg.cornerColor}`,
          borderRight: `1px solid ${cfg.cornerColor}`,
        }}
      />

      {/* Optional title header */}
      {title && (
        <div className="mb-4 flex items-center justify-between">
          <h3
            className="font-['Space_Grotesk'] font-bold uppercase tracking-tight text-sm"
            style={{ color: cfg.titleColor }}
          >
            {title}
          </h3>
          <span
            className="font-mono text-[8px] uppercase tracking-[0.2em]"
            style={{ color: cfg.cornerColor }}
          >
            //HUD
          </span>
        </div>
      )}

      {children}
    </div>
  );
}
