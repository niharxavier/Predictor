"use client";

import { useState, useEffect } from "react";
import {
  Mail,
  MessageSquare,
  FileText,
  Calendar,
  HardDrive,
  Loader2,
} from "lucide-react";
import {
  ingestEmails,
  ingestSlack,
  ingestNotion,
  ingestCalendar,
  ingestDrive,
  getIngestStatus,
} from "@/lib/api";
import NeonCard from "@/components/ui/NeonCard";
import NeonButton from "@/components/ui/NeonButton";
import StatusDot from "@/components/ui/StatusDot";

interface DataSource {
  id: string;
  name: string;
  icon: React.ReactNode;
  description: string;
  provider: "google" | "legacy";
  serviceKey: string;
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
    description: "Import events (30 days back, 30 forward)",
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
    void refreshStatus();
  }, []);

  const refreshStatus = async () => {
    try {
      const status = await getIngestStatus();
      setGoogleConnected(status.google_connected);
    } catch (error) {
      console.error("Failed to check ingest status:", error);
    }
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
    source.provider === "google" ? googleConnected : !!legacyConnected[source.serviceKey];

  const handleConnect = (serviceKey: string) => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    window.location.href = `${apiUrl}/api/auth/${serviceKey}/connect`;
  };

  const handleDisconnect = async (serviceKey: string) => {
    setLoadingAuth(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      await fetch(`${apiUrl}/api/auth/disconnect/${serviceKey}?user_id=default`, { method: "POST" });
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
      <div>
        <h1 className="font-['Space_Grotesk'] text-2xl font-black tracking-tight" style={{ color: "#c1fffe" }}>
          DATA CONNECTORS
        </h1>
        <p className="font-mono text-[10px] uppercase tracking-[0.18em]" style={{ color: "#76747b" }}>
          Connect data sources to inform predictions
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {dataSources.map((source) => {
          const isLoading = loadingSource === source.id;
          const result = results[source.id];
          const connected = isConnected(source);

          return (
            <NeonCard key={source.id} variant={connected ? "primary" : "default"}>
              <div className="flex items-start gap-4">
                <div
                  className="w-11 h-11 flex items-center justify-center flex-shrink-0"
                  style={{
                    backgroundColor: connected ? "rgba(193,255,254,0.1)" : "#25252d",
                    border: connected ? "1px solid rgba(193,255,254,0.4)" : "1px solid rgba(72,71,77,0.4)",
                    color: connected ? "#c1fffe" : "#76747b",
                  }}
                >
                  {source.icon}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between mb-1 gap-2">
                    <h3 className="text-base font-semibold" style={{ color: "#f9f5fd" }}>{source.name}</h3>
                    {connected && <StatusDot status="active" label="LINKED" />}
                  </div>
                  <p className="text-sm mb-3" style={{ color: "#76747b" }}>{source.description}</p>

                  {result && (
                    <p className="font-mono text-[10px] uppercase tracking-[0.15em] mb-3" style={{ color: "#b0ff96" }}>
                      ✓ {result.items_ingested} items imported
                    </p>
                  )}

                  <div className="space-y-2">
                    {connected ? (
                      <div className="flex flex-wrap gap-2">
                        <NeonButton variant="primary" size="sm" onClick={() => handleIngest(source)} disabled={isLoading}>
                          <span className="flex items-center gap-2">
                            {isLoading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                            {isLoading ? "Importing…" : "Import Data"}
                          </span>
                        </NeonButton>
                        {source.provider === "legacy" && (
                          <NeonButton variant="danger" size="sm" onClick={() => handleDisconnect(source.serviceKey)} disabled={loadingAuth}>
                            Disconnect
                          </NeonButton>
                        )}
                      </div>
                    ) : source.provider === "google" ? (
                      <p className="text-xs" style={{ color: "#ffd166" }}>
                        Google access not granted — sign out and back in with Google to authorize.
                      </p>
                    ) : (
                      <NeonButton variant="secondary" size="sm" onClick={() => handleConnect(source.serviceKey)} disabled={loadingAuth}>
                        Connect {source.name}
                      </NeonButton>
                    )}
                  </div>
                </div>
              </div>
            </NeonCard>
          );
        })}
      </div>

      <NeonCard variant="default">
        <p className="text-sm" style={{ color: "#76747b" }}>
          <span style={{ color: "#c1fffe" }} className="font-mono text-[10px] uppercase tracking-[0.15em]">How it works </span>
          — Gmail, Calendar, and Drive are authorized by your Google sign-in; just click Import. Slack and Notion use a
          separate connect step. Imported data is stored privately in your own workspace and only used to inform your predictions.
        </p>
      </NeonCard>
    </div>
  );
}
