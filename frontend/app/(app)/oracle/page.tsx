"use client";

import ChatInterface from "@/components/ChatInterface";
import VoiceRecorder from "@/components/VoiceRecorder";

export default function OraclePage() {
  return (
    <div className="space-y-8">
      <ChatInterface />
      <VoiceRecorder />
    </div>
  );
}
