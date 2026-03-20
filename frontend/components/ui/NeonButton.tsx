"use client";

import React from "react";
import { clsx } from "clsx";

type Variant = "primary" | "secondary" | "tertiary" | "danger";
type Size = "sm" | "md" | "lg";

interface NeonButtonProps {
  variant?: Variant;
  size?: Size;
  onClick?: () => void;
  children: React.ReactNode;
  disabled?: boolean;
  className?: string;
}

const variantStyles: Record<Variant, React.CSSProperties> = {
  primary: {
    backgroundColor: "#00e6e6",
    color: "#006767",
    boxShadow: "0 0 12px rgba(0,230,230,0.4), inset 0 0 12px rgba(193,255,254,0.1)",
  },
  secondary: {
    backgroundColor: "transparent",
    color: "#ff51fa",
    border: "1px solid rgba(255,81,250,0.6)",
    boxShadow: "0 0 12px rgba(255,81,250,0.25), inset 0 0 8px rgba(255,81,250,0.05)",
  },
  tertiary: {
    backgroundColor: "transparent",
    color: "#b0ff96",
    border: "1px solid rgba(176,255,150,0.6)",
    boxShadow: "0 0 12px rgba(176,255,150,0.25), inset 0 0 8px rgba(176,255,150,0.05)",
  },
  danger: {
    backgroundColor: "transparent",
    color: "#ff716c",
    border: "1px solid rgba(255,113,108,0.6)",
    boxShadow: "0 0 12px rgba(255,113,108,0.25), inset 0 0 8px rgba(255,113,108,0.05)",
  },
};

const variantHoverClass: Record<Variant, string> = {
  primary: "hover:bg-[#c1fffe] hover:shadow-[0_0_20px_rgba(193,255,254,0.6)]",
  secondary:
    "hover:bg-[rgba(255,81,250,0.1)] hover:border-[#ff51fa] hover:shadow-[0_0_20px_rgba(255,81,250,0.5)]",
  tertiary:
    "hover:bg-[rgba(176,255,150,0.1)] hover:border-[#b0ff96] hover:shadow-[0_0_20px_rgba(176,255,150,0.5)]",
  danger:
    "hover:bg-[rgba(255,113,108,0.1)] hover:border-[#ff716c] hover:shadow-[0_0_20px_rgba(255,113,108,0.5)]",
};

const sizeClass: Record<Size, string> = {
  sm: "px-3 py-1.5 text-[10px] tracking-[0.15em]",
  md: "px-5 py-2.5 text-xs tracking-[0.2em]",
  lg: "px-8 py-3.5 text-sm tracking-[0.25em]",
};

export default function NeonButton({
  variant = "primary",
  size = "md",
  onClick,
  children,
  disabled = false,
  className,
}: NeonButtonProps) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={disabled ? { opacity: 0.4, cursor: "not-allowed", ...variantStyles[variant] } : variantStyles[variant]}
      className={clsx(
        // Base
        "relative overflow-hidden font-mono uppercase font-black transition-all duration-200",
        // Sharp corners enforced via no border-radius
        "rounded-none",
        // Size
        sizeClass[size],
        // Hover effects (non-disabled)
        !disabled && variantHoverClass[variant],
        !disabled && "cursor-pointer",
        // Scanline overlay on hover via group
        "group",
        className
      )}
    >
      {/* Scanline overlay — appears on hover */}
      <span
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-200"
        style={{
          background:
            "linear-gradient(to bottom, transparent 50%, rgba(0,0,0,0.18) 50%)",
          backgroundSize: "100% 4px",
        }}
      />
      {/* Shimmer sweep on hover */}
      <span
        aria-hidden
        className="pointer-events-none absolute inset-0 -translate-x-full group-hover:translate-x-full transition-transform duration-500"
        style={{
          background:
            "linear-gradient(90deg, transparent, rgba(255,255,255,0.08), transparent)",
        }}
      />
      <span className="relative z-10">{children}</span>
    </button>
  );
}
