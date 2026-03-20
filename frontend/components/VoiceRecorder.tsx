"use client";

import { useState, useRef } from "react";
import { Mic, Square, Upload, Loader2 } from "lucide-react";
import { uploadVoice } from "@/lib/api";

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
      alert("Voice uploaded and transcribed successfully!");
    } catch (error) {
      console.error("Upload failed:", error);
      alert("Failed to upload voice recording.");
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="flex flex-col items-center justify-center gap-8 py-12">
      <div className="text-center">
        <h2 className="text-3xl font-bold text-white mb-2">Voice Input</h2>
        <p className="text-gray-400">
          Speak your thoughts and scenarios - they&apos;ll be transcribed and stored
        </p>
      </div>

      {/* Recording Interface */}
      <div className="flex flex-col items-center gap-6">
        {!isRecording && !audioBlob && (
          <button
            onClick={startRecording}
            className="w-32 h-32 rounded-full bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center hover:scale-105 transition-transform shadow-lg shadow-purple-500/50"
          >
            <Mic className="w-16 h-16 text-white" />
          </button>
        )}

        {isRecording && (
          <div className="flex flex-col items-center gap-4">
            <div className="w-32 h-32 rounded-full bg-red-500 flex items-center justify-center animate-pulse">
              <Square className="w-12 h-12 text-white" />
            </div>
            <button
              onClick={stopRecording}
              className="px-6 py-3 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors"
            >
              Stop Recording
            </button>
            <p className="text-gray-400 animate-pulse">Recording...</p>
          </div>
        )}

        {audioBlob && !isRecording && (
          <div className="flex flex-col items-center gap-4">
            <div className="w-32 h-32 rounded-full bg-green-500 flex items-center justify-center">
              <Mic className="w-16 h-16 text-white" />
            </div>
            <audio controls src={URL.createObjectURL(audioBlob)} className="w-full max-w-md" />
            <div className="flex gap-3">
              <button
                onClick={handleUpload}
                disabled={isUploading}
                className="flex items-center gap-2 px-6 py-3 bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors disabled:opacity-50"
              >
                {isUploading ? (
                  <>
                    <Loader2 className="w-5 h-5 animate-spin" />
                    Uploading...
                  </>
                ) : (
                  <>
                    <Upload className="w-5 h-5" />
                    Upload & Transcribe
                  </>
                )}
              </button>
              <button
                onClick={() => {
                  setAudioBlob(null);
                  setTranscript("");
                }}
                className="px-6 py-3 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors"
              >
                Discard
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Transcript Display */}
      {transcript && (
        <div className="w-full max-w-2xl p-6 bg-white/5 rounded-lg border border-white/10">
          <h3 className="text-lg font-semibold text-white mb-3">Transcript</h3>
          <p className="text-gray-300 leading-relaxed">{transcript}</p>
        </div>
      )}
    </div>
  );
}
