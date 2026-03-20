"use client";

import { useState } from "react";
import { Activity, Clock, CheckCircle2, XCircle, Loader2 } from "lucide-react";

// This would typically fetch from the API
// For now, it's a placeholder
export default function SimulationsList() {
  const [simulations] = useState<any[]>([]);

  return (
    <div className="space-y-6">
      <div className="text-center">
        <h2 className="text-3xl font-bold text-white mb-2">Simulations</h2>
        <p className="text-gray-400">View and manage your prediction simulations</p>
      </div>

      {simulations.length === 0 ? (
        <div className="text-center py-12">
          <Activity className="w-16 h-16 text-gray-600 mx-auto mb-4" />
          <p className="text-gray-400 text-lg mb-2">No simulations yet</p>
          <p className="text-gray-500 text-sm">
            Ask a question in the Chat tab to create your first simulation
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {simulations.map((sim) => (
            <div
              key={sim.id}
              className="p-6 bg-white/5 border border-white/10 rounded-lg hover:border-purple-500/50 transition-colors"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex-1">
                  <h3 className="text-lg font-semibold text-white mb-2">{sim.query}</h3>
                  <p className="text-sm text-gray-400">
                    Simulation ID: <code className="bg-white/10 px-2 py-1 rounded">{sim.id}</code>
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {sim.status === "completed" && (
                    <span className="flex items-center gap-2 px-3 py-1 bg-green-500/20 text-green-400 rounded-full text-sm">
                      <CheckCircle2 className="w-4 h-4" />
                      Completed
                    </span>
                  )}
                  {sim.status === "running" && (
                    <span className="flex items-center gap-2 px-3 py-1 bg-blue-500/20 text-blue-400 rounded-full text-sm">
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Running
                    </span>
                  )}
                  {sim.status === "failed" && (
                    <span className="flex items-center gap-2 px-3 py-1 bg-red-500/20 text-red-400 rounded-full text-sm">
                      <XCircle className="w-4 h-4" />
                      Failed
                    </span>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-3 gap-4 text-sm">
                <div>
                  <p className="text-gray-400 mb-1">Created</p>
                  <p className="text-white">{new Date(sim.created_at).toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-gray-400 mb-1">Rounds</p>
                  <p className="text-white">{sim.rounds}</p>
                </div>
                <div>
                  <p className="text-gray-400 mb-1">Agents</p>
                  <p className="text-white">{sim.agent_count}</p>
                </div>
              </div>

              {sim.status === "completed" && (
                <button className="mt-4 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors text-sm">
                  View Results
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
