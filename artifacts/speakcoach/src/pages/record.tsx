import { useState, useEffect, useRef } from "react";
import { useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import {
  Mic,
  MicOff,
  Video,
  VideoOff,
  PhoneOff,
} from "lucide-react";
import { PageTransition } from "@/components/page-transition";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

export default function RecordPage({ params }: { params: { id?: string } }) {
  const [isRecording, setIsRecording] = useState(false);
  const [time, setTime] = useState(0);
  const [mediaStream, setMediaStream] = useState<MediaStream | null>(null);
  const [mediaError, setMediaError] = useState<string | null>(null);
  const [isRequestingMedia, setIsRequestingMedia] = useState(false);
  const [mediaStatus, setMediaStatus] = useState<string>("Not enabled");
  const [isMicEnabled, setIsMicEnabled] = useState(false);
  const [isCameraEnabled, setIsCameraEnabled] = useState(false);
  const [transcriptText, setTranscriptText] = useState("");
  const [interimTranscript, setInterimTranscript] = useState("");
  const [, setLocation] = useLocation();
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const deepgramSocketRef = useRef<WebSocket | null>(null);
  const liveTranscriptionRecorderRef = useRef<MediaRecorder | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const micSourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const isRecordingRef = useRef(false);
  const isMicEnabledRef = useRef(false);
  const timeRef = useRef(0);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const recordingTranscriptRef = useRef("");
  const interimTranscriptRef = useRef("");
  const reconnectTimeoutRef = useRef<number | null>(null);
  const keepAliveIntervalRef = useRef<number | null>(null);
  const shouldProcessAfterStopRef = useRef(false);
  const skipReconnectOnCloseRef = useRef(false);

  const isFree = params.id === "free";

  useEffect(() => {
    isRecordingRef.current = isRecording;
  }, [isRecording]);

  useEffect(() => {
    isMicEnabledRef.current = isMicEnabled;
  }, [isMicEnabled]);

  useEffect(() => {
    timeRef.current = time;
  }, [time]);

  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (isRecording) {
      interval = setInterval(() => setTime(t => t + 1), 1000);
    }
    return () => clearInterval(interval);
  }, [isRecording]);

  const mergeTrackIntoStream = (kind: "audio" | "video", track: MediaStreamTrack) => {
    setMediaStream(prev => {
      const nextTracks: MediaStreamTrack[] = [];
      if (prev) {
        prev.getTracks().forEach(existingTrack => {
          if (existingTrack.kind === kind) {
            existingTrack.stop();
            return;
          }
          nextTracks.push(existingTrack);
        });
      }
      nextTracks.push(track);
      return new MediaStream(nextTracks);
    });
  };

  const ensureCameraEnabled = async () => {
    if (!isFree) return true;
    if (mediaStream?.getVideoTracks().some(track => track.enabled)) return true;
    try {
      setIsRequestingMedia(true);
      setMediaError(null);
      setMediaStatus("Requesting camera...");
      const cameraStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      const cameraTrack = cameraStream.getVideoTracks()[0];
      if (!cameraTrack) {
        setMediaError("Camera permission failed: camera track not available.");
        setMediaStatus("Camera failed");
        return false;
      }
      mergeTrackIntoStream("video", cameraTrack);
      setIsCameraEnabled(true);
      setMediaStatus(isMicEnabled ? "Camera and microphone enabled" : "Camera enabled");
      return true;
    } catch (error) {
      const reason = error instanceof Error ? error.message : "Unknown error";
      setMediaError(`Camera permission failed: ${reason}`);
      setMediaStatus("Camera failed");
      return false;
    } finally {
      setIsRequestingMedia(false);
    }
  };

  const ensureMicEnabled = async () => {
    if (!isFree) return true;
    if (mediaStream?.getAudioTracks().some(track => track.enabled)) return true;
    try {
      setIsRequestingMedia(true);
      setMediaError(null);
      setMediaStatus("Requesting microphone...");
      const micStream = await navigator.mediaDevices.getUserMedia({ video: false, audio: true });
      const micTrack = micStream.getAudioTracks()[0];
      if (!micTrack) {
        setMediaError("Microphone permission failed: microphone track not available.");
        setMediaStatus("Microphone failed");
        return false;
      }
      mergeTrackIntoStream("audio", micTrack);
      setIsMicEnabled(true);
      setMediaStatus(isCameraEnabled ? "Camera and microphone enabled" : "Microphone enabled");
      return true;
    } catch (error) {
      const reason = error instanceof Error ? error.message : "Unknown error";
      setMediaError(`Microphone permission failed: ${reason}`);
      setMediaStatus("Microphone failed");
      return false;
    } finally {
      setIsRequestingMedia(false);
    }
  };

  // Stop tracks when stream changes/unmounts.
  useEffect(() => {
    return () => {
      if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop());
      }
      mediaRecorderRef.current?.stop();
    };
  }, [mediaStream]);

  // Attach stream to video element whenever it or the ref changes
  useEffect(() => {
    if (videoRef.current && mediaStream) {
      videoRef.current.srcObject = mediaStream;
    }
  }, [mediaStream]);

  const cleanupAudioPipeline = () => {
    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current.onaudioprocess = null;
      processorRef.current = null;
    }
    if (micSourceRef.current) {
      micSourceRef.current.disconnect();
      micSourceRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close().catch(() => undefined);
      audioContextRef.current = null;
    }
    if (liveTranscriptionRecorderRef.current) {
      if (liveTranscriptionRecorderRef.current.state !== "inactive") {
        liveTranscriptionRecorderRef.current.stop();
      }
      liveTranscriptionRecorderRef.current = null;
    }
  };

  const floatTo16BitPCM = (input: Float32Array) => {
    const output = new Int16Array(input.length);
    for (let i = 0; i < input.length; i += 1) {
      const sample = Math.max(-1, Math.min(1, input[i]));
      output[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
    }
    return output;
  };

  const downsampleTo16k = (input: Float32Array, inputSampleRate: number) => {
    const targetRate = 16000;
    if (inputSampleRate === targetRate || inputSampleRate < targetRate) return input;
    const ratio = inputSampleRate / targetRate;
    const outputLength = Math.floor(input.length / ratio);
    const output = new Float32Array(outputLength);
    let outputIndex = 0;
    let inputIndex = 0;
    while (outputIndex < outputLength) {
      const nextInputIndex = Math.round((outputIndex + 1) * ratio);
      let sum = 0;
      let count = 0;
      for (let i = inputIndex; i < nextInputIndex && i < input.length; i += 1) {
        sum += input[i];
        count += 1;
      }
      output[outputIndex] = count > 0 ? sum / count : 0;
      outputIndex += 1;
      inputIndex = nextInputIndex;
    }
    return output;
  };

  const startPcmFallbackStream = (audioStream: MediaStream) => {
    const audioContext = new AudioContext();
    audioContextRef.current = audioContext;
    void audioContext.resume();

    const source = audioContext.createMediaStreamSource(audioStream);
    micSourceRef.current = source;

    const processor = audioContext.createScriptProcessor(4096, 1, 1);
    processorRef.current = processor;

    processor.onaudioprocess = procEvent => {
      if (!deepgramSocketRef.current || deepgramSocketRef.current.readyState !== WebSocket.OPEN) return;
      const inputData = procEvent.inputBuffer.getChannelData(0);
      const resampled = downsampleTo16k(inputData, procEvent.inputBuffer.sampleRate);
      const pcm = floatTo16BitPCM(resampled);
      deepgramSocketRef.current.send(pcm.buffer);
    };

    source.connect(processor);
    processor.connect(audioContext.destination);
  };

  const clearReconnectTimer = () => {
    if (reconnectTimeoutRef.current !== null) {
      window.clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
  };

  const clearKeepAliveInterval = () => {
    if (keepAliveIntervalRef.current !== null) {
      window.clearInterval(keepAliveIntervalRef.current);
      keepAliveIntervalRef.current = null;
    }
  };

  const stopTranscription = () => {
    clearReconnectTimer();
    clearKeepAliveInterval();
    cleanupAudioPipeline();
    if (deepgramSocketRef.current) {
      // We are closing intentionally; do not auto-reconnect from onclose.
      skipReconnectOnCloseRef.current = true;
      try {
        deepgramSocketRef.current.send(JSON.stringify({ type: "CloseStream" }));
      } catch {
        // ignore send failures on closing socket
      }
      deepgramSocketRef.current.close();
      deepgramSocketRef.current = null;
    }
    setInterimTranscript("");
    interimTranscriptRef.current = "";
  };

  const flushPendingInterimToRecording = () => {
    const pending = interimTranscriptRef.current.trim();
    if (!pending) return;
    setTranscriptText(prev => (prev ? `${prev}\n${pending}` : pending));
    if (isRecordingRef.current) {
      recordingTranscriptRef.current = `${recordingTranscriptRef.current} ${pending}`.trim();
    }
    interimTranscriptRef.current = "";
    setInterimTranscript("");
  };

  const startTranscription = () => {
    const deepgramApiKey = (import.meta.env.VITE_DEEPGRAM_API_KEY || "").trim();
    if (!deepgramApiKey) {
      setMediaStatus("Missing VITE_DEEPGRAM_API_KEY for Deepgram live transcription");
      return;
    }
    if (!mediaStream) {
      setMediaStatus("Microphone stream not available for live transcription");
      return;
    }
    const audioTracks = mediaStream.getAudioTracks().filter(track => track.enabled);
    if (audioTracks.length === 0) {
      setMediaStatus("Enable microphone to start live transcription");
      return;
    }

    stopTranscription();

    const url =
      "wss://api.deepgram.com/v1/listen" +
      "?model=nova-2" +
      "&language=en-US" +
      "&smart_format=true" +
      "&punctuate=true" +
      "&interim_results=true" +
      "&endpointing=300" +
      "&encoding=linear16" +
      "&sample_rate=16000" +
      "&channels=1";
    const ws = new WebSocket(url, ["token", deepgramApiKey]);
    deepgramSocketRef.current = ws;

    ws.onmessage = event => {
      try {
        const payload = JSON.parse(String(event.data));
        const transcript = payload?.channel?.alternatives?.[0]?.transcript?.trim() || "";
        if (!transcript) return;
        const isFinal = Boolean(payload?.is_final);
        if (isFinal) {
          setTranscriptText(prev => (prev ? `${prev}\n${transcript}` : transcript));
          if (isRecordingRef.current) {
            recordingTranscriptRef.current = `${recordingTranscriptRef.current} ${transcript}`.trim();
          }
          setInterimTranscript("");
          interimTranscriptRef.current = "";
        } else {
          interimTranscriptRef.current = transcript;
          setInterimTranscript(transcript);
        }
      } catch {
        // ignore malformed websocket payloads
      }
    };

    ws.onerror = () => {
      setMediaStatus("Deepgram websocket error");
    };

    ws.onclose = closeEvent => {
      clearKeepAliveInterval();
      cleanupAudioPipeline();
      const shouldReconnect = !skipReconnectOnCloseRef.current;
      skipReconnectOnCloseRef.current = false;
      if (isMicEnabledRef.current) {
        const reason = closeEvent.reason ? ` (${closeEvent.reason})` : "";
        if (!shouldReconnect) {
          setMediaStatus("Transcription stopped");
          return;
        }
        setMediaStatus(`Deepgram disconnected [${closeEvent.code}]${reason}. Retrying...`);
        clearReconnectTimer();
        reconnectTimeoutRef.current = window.setTimeout(() => {
          if (isMicEnabledRef.current) {
            startTranscription();
          }
        }, 1200);
      }
    };

    ws.onopen = () => {
      setMediaStatus("Deepgram Nova live transcription started");
      const audioStream = new MediaStream(audioTracks);
      try {
        // Use PCM streaming path only for live transcription to avoid
        // browser-specific MediaRecorder start failures in long sessions.
        startPcmFallbackStream(audioStream);
        setMediaStatus("Deepgram Nova live transcription started (PCM)");
      } catch (fallbackError) {
        const message = fallbackError instanceof Error ? fallbackError.message : "unknown PCM fallback error";
        setMediaStatus(`Live transcription failed: ${message}`);
        try {
          ws.close();
        } catch {
          // ignore close failures
        }
        return;
      }

      // Keep websocket alive during long pauses.
      clearKeepAliveInterval();
      keepAliveIntervalRef.current = window.setInterval(() => {
        if (deepgramSocketRef.current?.readyState === WebSocket.OPEN) {
          try {
            deepgramSocketRef.current.send(JSON.stringify({ type: "KeepAlive" }));
          } catch {
            // ignore transient send errors
          }
        }
      }, 8000);
    };

    try {
      // socket opens asynchronously
    } catch {
      setMediaStatus("Microphone enabled. Could not start Deepgram transcription.");
    }
  };

  useEffect(() => {
    if (!isMicEnabled) {
      stopTranscription();
      return;
    }
    startTranscription();
    return () => {
      stopTranscription();
    };
  }, [isMicEnabled, mediaStream]);

  const blobToBase64 = (blob: Blob): Promise<string> =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => {
        const result = String(reader.result || "");
        const base64 = result.includes(",") ? result.split(",")[1] : result;
        resolve(base64);
      };
      reader.onerror = () => reject(new Error("Failed to read audio blob."));
      reader.readAsDataURL(blob);
    });

  const saveRecordingData = async (audioBlob: Blob) => {
    const payload = {
      createdAt: new Date().toISOString(),
      transcript: recordingTranscriptRef.current.trim(),
      audioMimeType: audioBlob.type || "audio/webm",
      audioBase64: await blobToBase64(audioBlob),
      durationSeconds: timeRef.current,
    };
    sessionStorage.setItem("practice:lastRecording", JSON.stringify(payload));
    setMediaStatus("Saved recording audio + transcript");
  };

  const triggerAsyncAnalysis = async () => {
    const savedRaw = sessionStorage.getItem("practice:lastRecording");
    let saved: {
      transcript?: string;
      durationSeconds?: number;
      audioBase64?: string;
      audioMimeType?: string;
    } | null = null;
    if (savedRaw) {
      try {
        saved = JSON.parse(savedRaw);
      } catch {
        saved = null;
      }
    }

    // Prefer saved payload, but fall back to in-memory transcript so backend analysis still runs.
    const panelTranscriptText = transcriptText
      .split("\n")
      .map(line => line.trim())
      .filter(line => line.length > 0 && line !== "Recording started" && line !== "Recording ended")
      .join(" ");
    const transcriptToAnalyze = (
      saved?.transcript ||
      recordingTranscriptRef.current ||
      panelTranscriptText
    ).trim();
    const hasAudioPayload = Boolean(saved?.audioBase64 && saved.audioBase64.trim().length > 0);
    if (!transcriptToAnalyze && !hasAudioPayload) {
      localStorage.setItem(
        "speakstride_pending_analysis_error",
        "No audio/transcript found for this call. Please speak and record before ending."
      );
      setLocation("/dashboard");
      return;
    }

    const token = localStorage.getItem("speakstride_token");
    try {
      const response = await fetch(`${API_BASE}/api/transcripts/process-async-json`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          mode: isFree ? "free" : "guided",
          transcript_text: transcriptToAnalyze || null,
          duration_seconds: saved?.durationSeconds ?? timeRef.current,
          audio_base64: saved?.audioBase64 || null,
          audio_mime_type: saved?.audioMimeType || null,
        }),
      });

      if (response.ok) {
        const payload = await response.json();
        if (payload?.job_id) {
          localStorage.setItem("speakstride_pending_analysis_job_id", payload.job_id);
        }
      } else {
        let backendMessage = "";
        try {
          const payload = await response.json();
          backendMessage = payload?.message ? String(payload.message) : "";
        } catch {
          // ignore JSON parse failure
        }
        localStorage.setItem(
          "speakstride_pending_analysis_error",
          backendMessage || "Background analysis failed to start. Please retry from upload/history."
        );
      }
    } catch {
      localStorage.setItem(
        "speakstride_pending_analysis_error",
        "Backend API unreachable. Ensure backend is running at VITE_API_BASE_URL."
      );
    }

    setLocation("/dashboard");
  };

  const appendSystemTranscriptLine = (line: string) => {
    setTranscriptText(prev => (prev ? `${prev}\n${line}` : line));
  };

  const startAudioRecording = () => {
    if (!mediaStream) {
      setMediaStatus("Cannot start audio recording: microphone stream missing");
      return;
    }

    const audioTracks = mediaStream.getAudioTracks().filter(track => track.enabled);
    if (audioTracks.length === 0) {
      setMediaStatus("Cannot start audio recording: microphone is off");
      return;
    }

    if (typeof MediaRecorder === "undefined") {
      setMediaStatus("Audio recording not supported in this browser");
      return;
    }

    const recordingStream = new MediaStream(audioTracks);
    const recorder = new MediaRecorder(recordingStream);
    audioChunksRef.current = [];

    recorder.ondataavailable = event => {
      if (event.data && event.data.size > 0) {
        audioChunksRef.current.push(event.data);
      }
    };

    recorder.onstop = async () => {
      const audioBlob = new Blob(audioChunksRef.current, {
        type: recorder.mimeType || "audio/webm",
      });
      if (audioBlob.size === 0) {
        setMediaStatus("Recording stopped, but no audio was captured");
        if (shouldProcessAfterStopRef.current) {
          shouldProcessAfterStopRef.current = false;
          await triggerAsyncAnalysis();
        }
        return;
      }
      try {
        await saveRecordingData(audioBlob);
        if (shouldProcessAfterStopRef.current) {
          shouldProcessAfterStopRef.current = false;
          await triggerAsyncAnalysis();
        }
      } catch {
        setMediaStatus("Failed to save recording data");
      }
    };

    recorder.start();
    mediaRecorderRef.current = recorder;
  };

  const formatTime = (seconds: number) => {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  const handleStart = async () => {
    const ready = await ensureMicEnabled();
    if (!ready) return;

    setInterimTranscript("");
    interimTranscriptRef.current = "";
    recordingTranscriptRef.current = "";
    appendSystemTranscriptLine("Recording started");
    setIsRecording(true);
    startAudioRecording();
    // Ensure transcription stream is active with current mic stream.
    startTranscription();
  };

  const handleStop = () => {
    flushPendingInterimToRecording();
    appendSystemTranscriptLine("Recording ended");
    setIsRecording(false);
    stopTranscription();
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
  };

  const handleEndCall = () => {
    if (isRecording) {
      flushPendingInterimToRecording();
      appendSystemTranscriptLine("Recording ended");
    }
    setIsRecording(false);
    stopTranscription();
    shouldProcessAfterStopRef.current = true;
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
      return;
    }
    void triggerAsyncAnalysis();
  };

  const toggleTrack = (kind: "audio" | "video") => {
    if (!mediaStream) return;
    const tracks = kind === "audio" ? mediaStream.getAudioTracks() : mediaStream.getVideoTracks();
    tracks.forEach(track => {
      track.enabled = !track.enabled;
    });

    if (kind === "audio") {
      setIsMicEnabled(tracks.some(track => track.enabled));
    } else {
      setIsCameraEnabled(tracks.some(track => track.enabled));
    }
  };

  const handleCameraIconClick = async () => {
    if (!mediaStream) {
      await ensureCameraEnabled();
      return;
    }
    const hasVideoTrack = mediaStream.getVideoTracks().length > 0;
    if (!hasVideoTrack) {
      await ensureCameraEnabled();
      return;
    }
    toggleTrack("video");
  };

  const handleMicIconClick = async () => {
    if (!mediaStream) {
      await ensureMicEnabled();
      return;
    }
    const hasAudioTrack = mediaStream.getAudioTracks().length > 0;
    if (!hasAudioTrack) {
      await ensureMicEnabled();
      return;
    }
    toggleTrack("audio");
  };

  return (
    <PageTransition className="h-[88vh] bg-zinc-100 text-zinc-900 flex gap-4">
      <section className="flex-1 rounded-2xl border border-black/10 bg-zinc-100 flex flex-col overflow-hidden">
        <header className="h-16 px-5 border-b border-black/10 bg-white/70 backdrop-blur-sm flex items-center justify-between">
        <div className="text-sm font-medium text-zinc-700">{formatTime(time)}</div>
        <div>
          {!isRecording ? (
            <Button onClick={handleStart} disabled={isRequestingMedia} className="rounded-full">
              <Mic className="mr-2 h-4 w-4" />
              {isRequestingMedia ? "Requesting..." : "Start Recording"}
            </Button>
          ) : (
            <Button variant="destructive" onClick={handleStop} className="rounded-full">
              <VideoOff className="mr-2 h-4 w-4" />
              Stop Recording
            </Button>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleCameraIconClick}
            className={`h-9 w-9 rounded-full border flex items-center justify-center ${
              isCameraEnabled ? "bg-white border-black/20" : "bg-zinc-200 border-zinc-300"
            }`}
            aria-label="Toggle camera"
          >
            {isCameraEnabled ? <Video className="h-4 w-4" /> : <VideoOff className="h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={handleMicIconClick}
            className={`h-9 w-9 rounded-full border flex items-center justify-center ${
              isMicEnabled ? "bg-white border-black/20" : "bg-zinc-200 border-zinc-300"
            }`}
            aria-label="Toggle microphone"
          >
            {isMicEnabled ? <Mic className="h-4 w-4" /> : <MicOff className="h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={handleEndCall}
            className="h-9 w-9 rounded-full border border-red-300 bg-red-500 text-white flex items-center justify-center"
            aria-label="Leave practice"
          >
            <PhoneOff className="h-4 w-4" />
          </button>
        </div>
        </header>

        <div className="flex-1 px-4 py-4">
          <div className="relative h-full flex items-center justify-center rounded-xl border border-black/10 bg-zinc-100">
          {mediaStream && isCameraEnabled ? (
            <video
              ref={videoRef}
              className="w-full h-full object-cover rounded-xl"
              autoPlay
              playsInline
              muted
            />
          ) : (
            <div className="text-center">
              <div className="h-28 w-28 rounded-full bg-sky-100 text-slate-700 font-semibold text-5xl flex items-center justify-center mx-auto mb-6">
                MP
              </div>
              <p className="text-3xl font-semibold text-zinc-700">Waiting for others to join...</p>
              <p className="text-sm text-zinc-500 mt-3">
                Enable camera and microphone for your practice session.
              </p>
              {mediaError && (
                <p className="text-sm text-red-600 mt-3 max-w-md mx-auto">{mediaError}</p>
              )}
            </div>
          )}
          </div>
        </div>

        <div className="h-14 border-t border-black/10 bg-white/70 backdrop-blur-sm flex items-center justify-center gap-3">
          <span className="text-xs text-zinc-500">Status: {mediaStatus}</span>
        </div>
      </section>

      {isMicEnabled && (
        <aside className="w-[340px] rounded-2xl border border-black/10 bg-white p-4 overflow-auto">
          <div className="flex items-center justify-between mb-2">
            <div className="text-sm font-semibold text-zinc-800">Live Transcript</div>
            <div className="text-[11px] text-zinc-500">
              {import.meta.env.VITE_DEEPGRAM_API_KEY ? "Deepgram Nova" : "Deepgram key missing"}
            </div>
          </div>
          <div className="text-sm text-zinc-600 whitespace-pre-wrap leading-6">
            {transcriptText || "Start speaking to see live transcript..."}
            {interimTranscript && <span className="text-zinc-400"> {interimTranscript}</span>}
          </div>
        </aside>
      )}
    </PageTransition>
  );
}
