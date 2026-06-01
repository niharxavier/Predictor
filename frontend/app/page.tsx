"use client";

import { useState } from "react";
import { Mic, MessageCircle, Database, Activity, Loader2 } from "lucide-react";
import VoiceRecorder from "@/components/VoiceRecorder";
import ChatInterface from "@/components/ChatInterface";
import DataSourcesPanel from "@/components/DataSourcesPanel";
import SimulationsList from "@/components/SimulationsList";
import ProfileIcon from "@/components/ProfileIcon";
import LoginScreen from "@/components/LoginScreen";
import { useAuth } from "@/lib/auth";

export default function Home() {
  const [activeTab, setActiveTab] = useState<"chat" | "voice" | "data" | "simulations">("chat");
  const { session, loading } = useAuth();

  // While restoring the session from storage, avoid flashing the login screen.
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900">
        <Loader2 className="w-8 h-8 animate-spin text-purple-400" />
      </div>
    );
  }

  if (!session) {
    return <LoginScreen />;
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900">
      {/* Header — relative + high z so the profile dropdown paints above the
          main content's backdrop-blur stacking context (which otherwise covers
          the lower "Sign out" row). */}
      <header className="relative z-50 border-b border-purple-500/20 bg-black/20 backdrop-blur-sm">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-pink-500 rounded-lg flex items-center justify-center">
                <Activity className="w-6 h-6 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-white">Life Predictor</h1>
                <p className="text-sm text-gray-400">AI-Powered Future Simulation</p>
              </div>
            </div>
            <ProfileIcon />
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="container mx-auto px-4 py-8">
        {/* Tab Navigation */}
        <div className="flex gap-2 mb-6">
          <button
            onClick={() => setActiveTab("chat")}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${
              activeTab === "chat"
                ? "bg-purple-600 text-white"
                : "bg-white/10 text-gray-300 hover:bg-white/20"
            }`}
          >
            <MessageCircle className="w-5 h-5" />
            Ask Question
          </button>
          <button
            onClick={() => setActiveTab("voice")}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${
              activeTab === "voice"
                ? "bg-purple-600 text-white"
                : "bg-white/10 text-gray-300 hover:bg-white/20"
            }`}
          >
            <Mic className="w-5 h-5" />
            Voice Input
          </button>
          <button
            onClick={() => setActiveTab("data")}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${
              activeTab === "data"
                ? "bg-purple-600 text-white"
                : "bg-white/10 text-gray-300 hover:bg-white/20"
            }`}
          >
            <Database className="w-5 h-5" />
            Data Sources
          </button>
          <button
            onClick={() => setActiveTab("simulations")}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${
              activeTab === "simulations"
                ? "bg-purple-600 text-white"
                : "bg-white/10 text-gray-300 hover:bg-white/20"
            }`}
          >
            <Activity className="w-5 h-5" />
            Simulations
          </button>
        </div>

        {/* Tab Content */}
        <div className="bg-white/5 backdrop-blur-sm rounded-xl border border-white/10 p-6 min-h-[600px]">
          {activeTab === "chat" && <ChatInterface />}
          {activeTab === "voice" && <VoiceRecorder />}
          {activeTab === "data" && <DataSourcesPanel />}
          {activeTab === "simulations" && <SimulationsList />}
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-purple-500/20 bg-black/20 backdrop-blur-sm mt-12">
        <div className="container mx-auto px-4 py-6">
          <p className="text-center text-gray-400 text-sm">
            Powered by OpenViking + MiroFish + Anthropic Claude
          </p>
        </div>
      </footer>
    </div>
  );
}
