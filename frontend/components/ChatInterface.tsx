"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Send, Loader2, Sparkles } from "lucide-react";
import { createPrediction, getPredictionStatus, getPredictionResults } from "@/lib/api";
import NeonCard from "@/components/ui/NeonCard";
import NeonButton from "@/components/ui/NeonButton";

interface Message {
  role: "user" | "assistant";
  content: string;
}

const INITIAL_MESSAGES: Message[] = [
  {
    role: "assistant",
    content: "Hello! Ask me a \"What if...\" question about your life, and I'll run simulations to predict possible outcomes.",
  },
];
const CHAT_MESSAGES_KEY = "life-predictor-chat-messages";
const ACTIVE_SIMULATION_KEY = "life-predictor-active-simulation-id";
const POLL_INTERVAL_MS = 5000;
const MAX_POLL_ATTEMPTS = 720; // 60 minutes

export default function ChatInterface() {
  const [messages, setMessages] = useState<Message[]>(INITIAL_MESSAGES);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [currentSimulationId, setCurrentSimulationId] = useState<string | null>(null);
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollAttemptsRef = useRef(0);

  useEffect(() => {
    // Only prefill the draft. Submitting a prediction requires a separate click.
    const draft = window.sessionStorage.getItem("predictor-demo-question");
    if (draft) {
      setInput(draft);
      window.sessionStorage.removeItem("predictor-demo-question");
    }
    const savedMessages = window.localStorage.getItem(CHAT_MESSAGES_KEY);
    if (savedMessages) {
      try {
        const parsed = JSON.parse(savedMessages) as Message[];
        if (Array.isArray(parsed) && parsed.length > 0) {
          setMessages(parsed);
        }
      } catch {
        window.localStorage.removeItem(CHAT_MESSAGES_KEY);
      }
    }

    const savedSimulationId = window.localStorage.getItem(ACTIVE_SIMULATION_KEY);
    if (savedSimulationId) {
      setCurrentSimulationId(savedSimulationId);
      setIsLoading(true);
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem(CHAT_MESSAGES_KEY, JSON.stringify(messages));
  }, [messages]);

  useEffect(() => {
    if (currentSimulationId) {
      window.localStorage.setItem(ACTIVE_SIMULATION_KEY, currentSimulationId);
    } else {
      window.localStorage.removeItem(ACTIVE_SIMULATION_KEY);
    }
  }, [currentSimulationId]);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const pollSimulation = useCallback(
    async (simulationId: string) => {
      stopPolling();

      const poll = async () => {
        if (pollAttemptsRef.current >= MAX_POLL_ATTEMPTS) {
          setMessages((prev) => [
            ...prev,
            {
              role: "assistant",
              content: "Simulation is still running. You can track it in the Simulations tab and come back here later.",
            },
          ]);
          setIsLoading(false);
          return;
        }

        try {
          const status = await getPredictionStatus(simulationId);

          if (status.status === "completed") {
            const results = await getPredictionResults(simulationId);
            const reportText = results.report
              ? JSON.stringify(results.report, null, 2)
              : "No report available yet.";

            setMessages((prev) => [
              ...prev,
              {
                role: "assistant",
                content: `Simulation complete!\n\nHere are the key insights:\n\n${reportText}`,
              },
            ]);
            setCurrentSimulationId(null);
            setIsLoading(false);
            return;
          }

          if (status.status === "failed") {
            setMessages((prev) => [
              ...prev,
              {
                role: "assistant",
                content: status.message || "Simulation failed. Please try again or check your data sources.",
              },
            ]);
            setCurrentSimulationId(null);
            setIsLoading(false);
            return;
          }

          pollAttemptsRef.current += 1;
          pollTimerRef.current = setTimeout(poll, POLL_INTERVAL_MS);
        } catch (error) {
          console.error("Polling error:", error);
          const detail = error instanceof Error ? error.message : "Unknown error";
          setMessages((prev) => [
            ...prev,
            {
              role: "assistant",
              content: `Error checking simulation status.\n\n${detail}`,
            },
          ]);
          setIsLoading(false);
        }
      };

      pollTimerRef.current = setTimeout(poll, POLL_INTERVAL_MS);
    },
    [stopPolling]
  );

  useEffect(() => {
    if (currentSimulationId && isLoading) {
      pollAttemptsRef.current = 0;
      void pollSimulation(currentSimulationId);
    }

    return stopPolling;
  }, [currentSimulationId, isLoading, pollSimulation, stopPolling]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: userMessage }]);
    setIsLoading(true);

    try {
      // Create prediction
      const prediction = await createPrediction({
        query: userMessage,
        context_filters: ["emails", "calendar", "drive", "slack", "notion", "voice"],
        simulation_rounds: 50,
        platform: "reddit",
        use_relevant_context_only: true,
      });

      setCurrentSimulationId(prediction.simulation_id);

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `${prediction.message}\n\nSimulation ID: ${prediction.simulation_id}\nEstimated time: ${prediction.estimated_time_seconds}s\n\nI'm running the simulation now...`,
        },
      ]);
      pollAttemptsRef.current = 0;
      void pollSimulation(prediction.simulation_id);
    } catch (error) {
      console.error("Prediction error:", error);
      const detail = error instanceof Error ? error.message : "Unknown error";
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Sorry, I encountered an error while creating the prediction.\n\n${detail}`,
        },
      ]);
      setIsLoading(false);
    }
  };

  return (
    <NeonCard variant="primary" title="Simulator" className="flex flex-col">
      <p className="font-mono text-[10px] uppercase tracking-[0.18em] mb-4" style={{ color: "#76747b" }}>
        Ask a &quot;what if&quot; — agents simulate the outcome
      </p>

      <div className="flex-1 overflow-y-auto space-y-4 mb-4 min-h-[360px] max-h-[480px] pr-1">
        {messages.map((message, index) => (
          <div
            key={index}
            className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className="max-w-[80%] p-4"
              style={
                message.role === "user"
                  ? { backgroundColor: "rgba(0,230,230,0.12)", border: "1px solid rgba(193,255,254,0.4)", color: "#f9f5fd" }
                  : { backgroundColor: "#25252d", borderLeft: "2px solid rgba(193,255,254,0.4)", color: "#f9f5fd" }
              }
            >
              {message.role === "assistant" && (
                <div className="flex items-center gap-2 mb-2" style={{ color: "#c1fffe" }}>
                  <Sparkles className="w-4 h-4" />
                  <span className="font-mono text-[9px] uppercase tracking-[0.18em] font-bold">Simulator</span>
                </div>
              )}
              <p className="whitespace-pre-wrap text-sm leading-relaxed">{message.content}</p>
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="flex justify-start">
            <div
              className="p-4 flex items-center gap-3"
              style={{ backgroundColor: "#25252d", borderLeft: "2px solid rgba(193,255,254,0.4)", color: "#c1fffe" }}
            >
              <Loader2 className="w-5 h-5 animate-spin" />
              <span className="font-mono text-xs uppercase tracking-[0.15em]">Running simulation…</span>
            </div>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-3">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="What if I…"
          disabled={isLoading}
          className="flex-1 px-4 py-3 text-sm focus:outline-none disabled:opacity-50"
          style={{ backgroundColor: "#25252d", border: "1px solid rgba(72,71,77,0.4)", color: "#f9f5fd" }}
        />
        <NeonButton variant="primary" disabled={isLoading || !input.trim()}>
          <span className="flex items-center gap-2">
            <Send className="w-4 h-4" />
            Ask
          </span>
        </NeonButton>
      </form>
    </NeonCard>
  );
}
