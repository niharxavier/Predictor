"use client";

import { useState, useRef } from "react";
import { Mic, Square, Upload, Loader2 } from "lucide-react";
import { uploadVoice } from "@/lib/api";
import NeonCard from "@/components/ui/NeonCard";
import NeonButton from "@/components/ui/NeonButton";

export default function VoiceRecorder() {
  const [isRecording, setIsRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [transcript, setTranscript] = useState<string>("");
  const [isUploading, setIsUploading] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);

      mediaRecorderRef.current = mediaRecorder;
      chunksRef.current = [];

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          chunksRef.current.push(e.data);
        }
      };

      mediaRecorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        setAudioBlob(blob);
        stream.getTracks().forEach((track) => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
    } catch (error) {
      console.error("Error starting recording:", error);
      alert("Failed to start recording. Please check microphone permissions.");
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const handleUpload = async () => {
    if (!audioBlob) return;

    setIsUploading(true);
    try {
      const result = await uploadVoice(audioBlob);
      setTranscript(result.text);
    } catch (error) {
      console.error("Upload failed:", error);
      alert("Failed to upload voice recording.");
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <NeonCard variant="tertiary" title="Voice Input">
      <p className="font-mono text-[10px] uppercase tracking-[0.18em] mb-6" style={{ color: "#76747b" }}>
        Speak a scenario — it&apos;s transcribed and stored as context
      </p>

      <div className="flex flex-col items-center gap-6 py-4">
        {!isRecording && !audioBlob && (
          <button
            onClick={startRecording}
            className="w-28 h-28 flex items-center justify-center transition-transform hover:scale-105"
            style={{
              backgroundColor: "rgba(0,230,230,0.12)",
              border: "1px solid rgba(193,255,254,0.5)",
              boxShadow: "0 0 24px rgba(193,255,254,0.25)",
            }}
          >
            <Mic className="w-14 h-14" style={{ color: "#c1fffe" }} />
          </button>
        )}

        {isRecording && (
          <div className="flex flex-col items-center gap-4">
            <div
              className="w-28 h-28 flex items-center justify-center animate-pulse"
              style={{ backgroundColor: "rgba(255,113,108,0.15)", border: "1px solid #ff716c" }}
            >
              <Square className="w-12 h-12" style={{ color: "#ff716c" }} />
            </div>
            <NeonButton variant="danger" onClick={stopRecording}>Stop Recording</NeonButton>
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] animate-pulse" style={{ color: "#ff716c" }}>
              ● Recording
            </p>
          </div>
        )}

        {audioBlob && !isRecording && (
          <div className="flex flex-col items-center gap-4 w-full">
            <audio controls src={URL.createObjectURL(audioBlob)} className="w-full max-w-md" />
            <div className="flex gap-3">
              <NeonButton variant="primary" onClick={handleUpload} disabled={isUploading}>
                <span className="flex items-center gap-2">
                  {isUploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
                  {isUploading ? "Uploading…" : "Upload & Transcribe"}
                </span>
              </NeonButton>
              <NeonButton
                variant="secondary"
                onClick={() => {
                  setAudioBlob(null);
                  setTranscript("");
                }}
              >
                Discard
              </NeonButton>
            </div>
          </div>
        )}
      </div>

      {transcript && (
        <div className="mt-2 p-4" style={{ backgroundColor: "#25252d", borderLeft: "2px solid rgba(176,255,150,0.4)" }}>
          <h4 className="font-mono text-[10px] uppercase tracking-[0.18em] mb-2" style={{ color: "#b0ff96" }}>
            Transcript
          </h4>
          <p className="leading-relaxed text-sm" style={{ color: "#f9f5fd" }}>{transcript}</p>
        </div>
      )}
    </NeonCard>
  );
}
