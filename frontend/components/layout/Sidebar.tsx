"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Eye,
  Clock,
  GitBranch,
  Zap,
  Cpu,
} from "lucide-react";
import { clsx } from "clsx";

interface NavItem {
  label: string;
  href: string;
  icon: React.ElementType;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard",       href: "/dashboard",       icon: LayoutDashboard },
  { label: "Simulator",       href: "/simulator",       icon: Eye },
  { label: "Simulations",     href: "/simulations",     icon: Clock },
  { label: "Causality Tree",  href: "/causality",       icon: GitBranch },
  { label: "Data Connectors", href: "/data-connectors", icon: Zap },
  { label: "Agents",          href: "/agents",          icon: Cpu },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <nav
      className="fixed left-0 top-0 h-full z-40 flex flex-col group transition-all duration-300"
      style={{
        width: 64,
        // Expands to 220px when hovered
      }}
    >
      {/* The actual panel — expands on hover via CSS width trick */}
      <div
        className={clsx(
          "h-full flex flex-col overflow-hidden transition-all duration-300",
          "w-16 group-hover:w-[220px]"
        )}
        style={{
          backgroundColor: "rgba(19,19,25,0.92)",
          backdropFilter: "blur(20px)",
          WebkitBackdropFilter: "blur(20px)",
          borderRight: "1px solid rgba(72,71,77,0.18)",
          boxShadow: "10px 0 30px rgba(0,0,0,0.35)",
        }}
      >
        {/* Spacer for fixed top header (height ~56px) */}
        <div className="mt-14" />

        {/* System badge — visible when expanded */}
        <div className="px-3 py-4 flex items-center gap-3 overflow-hidden">
          <div
            className="flex-shrink-0 w-8 h-8 flex items-center justify-center"
            style={{
              backgroundColor: "rgba(193,255,254,0.08)",
              border: "1px solid rgba(193,255,254,0.3)",
            }}
          >
            <Cpu size={14} style={{ color: "#c1fffe" }} />
          </div>
          <div className="opacity-0 group-hover:opacity-100 transition-opacity duration-200 whitespace-nowrap min-w-0">
            <div className="font-mono text-[9px] uppercase tracking-[0.12em]" style={{ color: "#c1fffe" }}>
              CORE_OS
            </div>
            <div className="font-mono text-[7px]" style={{ color: "#76747b" }}>
              v4.0.2_ACTIVE
            </div>
          </div>
        </div>

        {/* Nav items */}
        <div className="flex flex-col gap-0.5 px-2 flex-1">
          {NAV_ITEMS.map(({ label, href, icon: Icon }) => {
            const isActive = pathname === href || pathname?.startsWith(href + "/");
            return (
              <Link
                key={href}
                href={href}
                className={clsx(
                  "flex items-center gap-3 px-2 py-2.5 transition-all duration-150 overflow-hidden whitespace-nowrap group/item",
                  "rounded-none" // enforce sharp corners
                )}
                style={
                  isActive
                    ? {
                        background:
                          "linear-gradient(90deg, rgba(193,255,254,0.15) 0%, transparent 100%)",
                        borderLeft: "2px solid #c1fffe",
                        paddingLeft: 6,
                        color: "#c1fffe",
                        boxShadow: "inset 0 0 12px rgba(193,255,254,0.06)",
                      }
                    : {
                        borderLeft: "2px solid transparent",
                        color: "#76747b",
                      }
                }
              >
                <span
                  className="flex-shrink-0 transition-all duration-150 group-hover/item:translate-x-0.5"
                  style={
                    isActive
                      ? { filter: "drop-shadow(0 0 4px rgba(193,255,254,0.7))" }
                      : undefined
                  }
                >
                  <Icon
                    size={16}
                    strokeWidth={isActive ? 2 : 1.5}
                    style={{ color: isActive ? "#c1fffe" : "inherit" }}
                  />
                </span>
                <span
                  className={clsx(
                    "font-mono text-[9px] uppercase tracking-[0.12em] transition-opacity duration-200",
                    "opacity-0 group-hover:opacity-100"
                  )}
                  style={isActive ? { color: "#c1fffe" } : { color: "#b0ff96" }}
                >
                  {label}
                </span>
              </Link>
            );
          })}
        </div>

        {/* Bottom diagnostics slot */}
        <div
          className="px-2 py-4"
          style={{ borderTop: "1px solid rgba(72,71,77,0.12)" }}
        >
          <div className="flex items-center gap-3 px-2 overflow-hidden whitespace-nowrap">
            <span
              className="flex-shrink-0 w-1.5 h-1.5 rounded-full animate-pulse"
              style={{
                backgroundColor: "#b0ff96",
                boxShadow: "0 0 6px rgba(176,255,150,0.8)",
              }}
            />
            <span
              className="font-mono text-[8px] uppercase tracking-[0.1em] opacity-0 group-hover:opacity-100 transition-opacity duration-200"
              style={{ color: "#76747b" }}
            >
              SYS_STABLE
            </span>
          </div>
        </div>
      </div>
    </nav>
  );
}
