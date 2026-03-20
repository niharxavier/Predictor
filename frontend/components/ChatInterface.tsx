"use client";

import { useState } from "react";
import { Send, Loader2, Sparkles } from "lucide-react";
import { createPrediction, getPredictionStatus, getPredictionResults } from "@/lib/api";

interface Message {
  role: "user" | "assistant";
  content: string;
}

export default function ChatInterface() {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content: "Hello! Ask me a \"What if...\" question about your life, and I'll run simulations to predict possible outcomes.",
    },
  ]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [currentSimulationId, setCurrentSimulationId] = useState<string | null>(null);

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
        context_filters: ["emails", "slack", "calendar", "notion", "voice"],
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

      // Poll for results
      let attempts = 0;
      const maxAttempts = 60; // 5 minutes max
      const pollInterval = 5000; // 5 seconds

      const poll = async () => {
        if (attempts >= maxAttempts) {
          setMessages((prev) => [
            ...prev,
            {
              role: "assistant",
              content: "Simulation is taking longer than expected. Please check the Simulations tab.",
            },
          ]);
          setIsLoading(false);
          return;
        }

        try {
          const status = await getPredictionStatus(prediction.simulation_id);

          if (status.status === "completed") {
            // Get results
            const results = await getPredictionResults(prediction.simulation_id);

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
            setIsLoading(false);
          } else if (status.status === "failed") {
            setMessages((prev) => [
              ...prev,
              {
                role: "assistant",
                content: "Simulation failed. Please try again or check your data sources.",
              },
            ]);
            setIsLoading(false);
          } else {
            // Still running, poll again
            attempts++;
            setTimeout(poll, pollInterval);
          }
        } catch (error) {
          console.error("Polling error:", error);
          setMessages((prev) => [
            ...prev,
            {
              role: "assistant",
              content: "Error checking simulation status. Please try again.",
            },
          ]);
          setIsLoading(false);
        }
      };

      // Start polling
      setTimeout(poll, pollInterval);
    } catch (error) {
      console.error("Prediction error:", error);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Sorry, I encountered an error while creating the prediction. Please try again.",
        },
      ]);
      setIsLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto space-y-4 mb-4 min-h-[400px] max-h-[500px]">
        {messages.map((message, index) => (
          <div
            key={index}
            className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[80%] p-4 rounded-lg ${
                message.role === "user"
                  ? "bg-purple-600 text-white"
                  : "bg-white/10 text-gray-100 border border-white/10"
              }`}
            >
              {message.role === "assistant" && (
                <div className="flex items-center gap-2 mb-2 text-purple-400">
                  <Sparkles className="w-4 h-4" />
                  <span className="text-xs font-semibold">AI Assistant</span>
                </div>
              )}
              <p className="whitespace-pre-wrap">{message.content}</p>
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="flex justify-start">
            <div className="bg-white/10 text-gray-100 border border-white/10 p-4 rounded-lg flex items-center gap-3">
              <Loader2 className="w-5 h-5 animate-spin text-purple-400" />
              <span>Running simulation...</span>
            </div>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-3">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="What if I..."
          disabled={isLoading}
          className="flex-1 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:border-purple-500 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={isLoading || !input.trim()}
          className="px-6 py-3 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 disabled:cursor-not-allowed text-white rounded-lg transition-colors flex items-center gap-2"
        >
          <Send className="w-5 h-5" />
          Ask
        </button>
      </form>
    </div>
  );
}
