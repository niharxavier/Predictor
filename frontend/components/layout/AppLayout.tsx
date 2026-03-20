"use client";

import React from "react";
import Sidebar from "@/components/layout/Sidebar";
import ProfileIcon from "@/components/ProfileIcon";

interface AppLayoutProps {
  children: React.ReactNode;
}

export default function AppLayout({ children }: AppLayoutProps) {
  return (
    <div
      className="min-h-screen"
      style={{
        backgroundColor: "#0e0e13",
        // Subtle 24px grid overlay anchoring components
        backgroundImage: `
          linear-gradient(rgba(118,116,123,0.05) 1px, transparent 1px),
          linear-gradient(90deg, rgba(118,116,123,0.05) 1px, transparent 1px)
        `,
        backgroundSize: "24px 24px",
      }}
    >
      {/* Fixed top header */}
      <header
        className="fixed top-0 left-0 right-0 z-50 flex items-center justify-between px-6"
        style={{
          height: 56,
          backgroundColor: "rgba(14,14,19,0.85)",
          backdropFilter: "blur(20px)",
          WebkitBackdropFilter: "blur(20px)",
          boxShadow: "0 4px 30px rgba(0,0,0,0.5)",
          // Bottom glow line instead of a hard border
          borderBottom: "1px solid rgba(193,255,254,0.06)",
        }}
      >
        {/* Left: brand */}
        <div className="flex items-center gap-3">
          {/* Cyan accent square */}
          <span
            className="w-2 h-2 inline-block flex-shrink-0"
            style={{
              backgroundColor: "#c1fffe",
              boxShadow: "0 0 8px rgba(193,255,254,0.7)",
            }}
          />
          <span
            className="font-['Space_Grotesk'] text-xl font-black tracking-tighter select-none"
            style={{
              color: "#c1fffe",
              textShadow: "0 0 12px rgba(193,255,254,0.5)",
            }}
          >
            THE NEXUS
          </span>
          {/* Subtle system readout */}
          <span
            className="hidden md:inline font-mono text-[8px] uppercase tracking-[0.18em] ml-2"
            style={{ color: "#48474d" }}
          >
            CORE_OS_v4
          </span>
        </div>

        {/* Right: profile icon */}
        <div className="flex items-center gap-3">
          <ProfileIcon />
        </div>

        {/* Bottom gradient line accent */}
        <div
          aria-hidden
          className="absolute bottom-0 left-0 right-0 pointer-events-none"
          style={{
            height: 1,
            background:
              "linear-gradient(90deg, transparent 0%, rgba(193,255,254,0.25) 40%, rgba(193,255,254,0.08) 100%)",
          }}
        />
      </header>

      {/* Fixed left sidebar */}
      <Sidebar />

      {/* Main content area — offset from header and sidebar */}
      <main
        className="min-h-screen"
        style={{
          paddingTop: 56,   // header height
          paddingLeft: 64,  // collapsed sidebar width
        }}
      >
        <div className="p-6 lg:p-10">{children}</div>
      </main>
    </div>
  );
}
