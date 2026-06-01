"use client";

import { useState, useEffect } from "react";
import {
  Mail,
  MessageSquare,
  FileText,
  Calendar,
  HardDrive,
  Loader2,
  CheckCircle2,
  Link as LinkIcon,
  Unlink,
} from "lucide-react";
import {
  ingestEmails,
  ingestSlack,
  ingestNotion,
  ingestCalendar,
  ingestDrive,
  getIngestStatus,
} from "@/lib/api";

interface DataSource {
  id: string;
  name: string;
  icon: React.ReactNode;
  description: string;
  // "google" sources are authorized by the Supabase Google sign-in itself;
  // "legacy" sources still use the per-service /api/auth OAuth flow.
  provider: "google" | "legacy";
  serviceKey: string; // legacy OAuth service key (slack, notion)
  ingestFn: () => Promise<any>;
}

const dataSources: DataSource[] = [
  {
    id: "gmail",
    name: "Gmail",
    icon: <Mail className="w-6 h-6" />,
    description: "Import emails from the last 30 days",
    provider: "google",
    serviceKey: "google",
    ingestFn: () => ingestEmails({ max_results: 100, days_back: 30 }),
  },
  {
    id: "calendar",
    name: "Google Calendar",
    icon: <Calendar className="w-6 h-6" />,
    description: "Import calendar events (30 days back, 30 days forward)",
    provider: "google",
    serviceKey: "google",
    ingestFn: () => ingestCalendar({ days_back: 30, days_forward: 30 }),
  },
  {
    id: "drive",
    name: "Google Drive",
    icon: <HardDrive className="w-6 h-6" />,
    description: "Import your 50 most recently modified files",
    provider: "google",
    serviceKey: "google",
    ingestFn: () => ingestDrive({ max_results: 50 }),
  },
  {
    id: "slack",
    name: "Slack",
    icon: <MessageSquare className="w-6 h-6" />,
    description: "Import Slack messages from the last 30 days",
    provider: "legacy",
    serviceKey: "slack",
    ingestFn: () => ingestSlack({ days_back: 30, include_threads: true }),
  },
  {
    id: "notion",
    name: "Notion",
    icon: <FileText className="w-6 h-6" />,
    description: "Import all accessible Notion pages",
    provider: "legacy",
    serviceKey: "notion",
    ingestFn: () => ingestNotion({ include_archived: false }),
  },
];

export default function DataSourcesPanel() {
  const [loadingSource, setLoadingSource] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, any>>({});
  const [googleConnected, setGoogleConnected] = useState(false);
  const [legacyConnected, setLegacyConnected] = useState<Record<string, boolean>>({});
  const [loadingAuth, setLoadingAuth] = useState(false);

  useEffect(() => {
    refreshStatus();
  }, []);

  const refreshStatus = async () => {
    // Google connection comes from the authed per-user ingest status.
    try {
      const status = await getIngestStatus();
      setGoogleConnected(status.google_connected);
    } catch (error) {
      console.error("Failed to check ingest status:", error);
    }
    // Slack/Notion still use the legacy single-user auth status.
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const response = await fetch(`${apiUrl}/api/auth/status?user_id=default`);
      const data = await response.json();
      setLegacyConnected(data.connected_services || {});
    } catch (error) {
      console.error("Failed to check legacy auth status:", error);
    }
  };

  const isConnected = (source: DataSource) =>
    source.provider === "google"
      ? googleConnected
      : !!legacyConnected[source.serviceKey];

  const handleConnect = (serviceKey: string) => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    window.location.href = `${apiUrl}/api/auth/${serviceKey}/connect`;
  };

  const handleDisconnect = async (serviceKey: string) => {
    setLoadingAuth(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      await fetch(`${apiUrl}/api/auth/disconnect/${serviceKey}?user_id=default`, {
        method: "POST",
      });
      await refreshStatus();
    } catch (error: any) {
      alert(`Failed to disconnect ${serviceKey}: ${error.message}`);
    } finally {
      setLoadingAuth(false);
    }
  };

  const handleIngest = async (source: DataSource) => {
    setLoadingSource(source.id);
    try {
      const result = await source.ingestFn();
      setResults((prev) => ({ ...prev, [source.id]: result }));
      alert(`${source.name}: ${result.message}`);
    } catch (error: any) {
      alert(`${source.name} ingestion failed: ${error.message}`);
    } finally {
      setLoadingSource(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="text-center">
        <h2 className="text-3xl font-bold text-white mb-2">Data Sources</h2>
        <p className="text-gray-400">
          Import data from your connected accounts to enhance predictions
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {dataSources.map((source) => {
          const isLoading = loadingSource === source.id;
          const result = results[source.id];
          const connected = isConnected(source);

          return (
            <div
              key={source.id}
              className="p-6 bg-white/5 border border-white/10 rounded-lg hover:border-purple-500/50 transition-colors"
            >
              <div className="flex items-start gap-4">
                <div className="w-12 h-12 bg-gradient-to-br from-purple-500 to-pink-500 rounded-lg flex items-center justify-center">
                  {source.icon}
                </div>
                <div className="flex-1">
                  <div className="flex items-center justify-between mb-1">
                    <h3 className="text-lg font-semibold text-white">{source.name}</h3>
                    {connected && (
                      <span className="px-2 py-1 bg-green-500/20 text-green-400 text-xs rounded-full flex items-center gap-1">
                        <CheckCircle2 className="w-3 h-3" />
                        Connected
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-gray-400 mb-3">{source.description}</p>

                  {result && (
                    <div className="mb-3 p-3 bg-green-500/10 border border-green-500/20 rounded-lg">
                      <div className="flex items-center gap-2 text-green-400 text-sm">
                        <CheckCircle2 className="w-4 h-4" />
                        <span>{result.items_ingested} items imported</span>
                      </div>
                    </div>
                  )}

                  <div className="space-y-2">
                    {connected ? (
                      <>
                        <button
                          onClick={() => handleIngest(source)}
                          disabled={isLoading}
                          className="w-full px-4 py-2 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 disabled:cursor-not-allowed text-white rounded-lg transition-colors flex items-center justify-center gap-2"
                        >
                          {isLoading ? (
                            <>
                              <Loader2 className="w-4 h-4 animate-spin" />
                              Importing...
                            </>
                          ) : (
                            <>Import Data</>
                          )}
                        </button>
                        {source.provider === "legacy" && (
                          <button
                            onClick={() => handleDisconnect(source.serviceKey)}
                            disabled={loadingAuth}
                            className="w-full px-4 py-2 bg-red-600/20 hover:bg-red-600/30 disabled:bg-gray-600 disabled:cursor-not-allowed text-red-400 rounded-lg transition-colors flex items-center justify-center gap-2 text-sm"
                          >
                            <Unlink className="w-3 h-3" />
                            Disconnect
                          </button>
                        )}
                      </>
                    ) : source.provider === "google" ? (
                      <p className="text-sm text-yellow-400/80">
                        Google access not granted. Sign out and sign back in with
                        Google to authorize Gmail, Calendar, and Drive.
                      </p>
                    ) : (
                      <button
                        onClick={() => handleConnect(source.serviceKey)}
                        disabled={loadingAuth}
                        className="w-full px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 disabled:cursor-not-allowed text-white rounded-lg transition-colors flex items-center justify-center gap-2"
                      >
                        <LinkIcon className="w-4 h-4" />
                        Connect {source.name}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <div className="p-4 bg-blue-500/10 border border-blue-500/20 rounded-lg">
        <p className="text-sm text-blue-400">
          <strong>How it works:</strong> Gmail, Calendar, and Drive are authorized
          by your Google sign-in — just click <em>Import Data</em>. Slack and Notion
          use a separate connect step. Imported data is stored privately in your own
          workspace and only used to inform your predictions.
        </p>
      </div>
    </div>
  );
}
