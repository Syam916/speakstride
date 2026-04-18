import { useEffect, useState } from "react";
import { useLocation } from "wouter";
import { useCreateSession, useSubmitTranscript } from "@workspace/api-client-react";
import { motion } from "framer-motion";
import { BrainCircuit, CheckCircle2 } from "lucide-react";
import { PageTransition } from "@/components/page-transition";

const STEPS = [
  "Uploading audio securely...",
  "Extracting speech to text...",
  "Analyzing grammar & vocabulary...",
  "Generating personalized feedback..."
];

export default function ProcessingPage() {
  const [currentStep, setCurrentStep] = useState(0);
  const [location, setLocation] = useLocation();
  const createSession = useCreateSession();
  const submitTranscript = useSubmitTranscript();

  // Parse search params manually since wouter useLocation doesn't provide them directly
  const searchParams = new URLSearchParams(window.location.search);
  const promptId = searchParams.get("promptId");
  const duration = parseInt(searchParams.get("duration") || "60");
  const lastRecordingRaw = sessionStorage.getItem("practice:lastRecording");
  const lastRecording = lastRecordingRaw ? (JSON.parse(lastRecordingRaw) as {
    createdAt?: string;
    transcript?: string;
    durationSeconds?: number;
    audioMimeType?: string;
    audioBase64?: string;
  }) : null;

  useEffect(() => {
    const runProcess = async () => {
      try {
        // Fake visual steps delay
        for (let i = 0; i < STEPS.length; i++) {
          setCurrentStep(i);
          await new Promise(r => setTimeout(r, 1200));
        }

        // Call backend APIs
        const session = await createSession.mutateAsync({
          data: {
            type: promptId ? "guided" : "free",
            promptId: promptId ? parseInt(promptId) : null
          }
        });

        // Add a small delay for realistic feel
        await new Promise(r => setTimeout(r, 800));

        const transcriptToSubmit =
          (lastRecording?.transcript && lastRecording.transcript.trim().length > 0)
            ? lastRecording.transcript.trim()
            : "I um think that we should like focus on the new market. It is very good for us. We can make a lot of money and um grow the team.";

        const durationSecondsToSubmit =
          typeof lastRecording?.durationSeconds === "number"
            ? lastRecording.durationSeconds
            : duration;

        await submitTranscript.mutateAsync({
          sessionId: session.id,
          data: {
            transcript: transcriptToSubmit,
            durationSeconds: durationSecondsToSubmit
          }
        });

        // Clear last recording after successful submission
        sessionStorage.removeItem("practice:lastRecording");
        setLocation(`/sessions/${session.id}`);
      } catch (err) {
        console.error("Processing failed", err);
        // Fallback for demo if API is totally unseeded
        setTimeout(() => setLocation(`/dashboard`), 2000);
      }
    };
    
    runProcess();
  }, []);

  return (
    <PageTransition className="min-h-[80vh] flex flex-col items-center justify-center">
      <div className="relative mb-12">
        <div className="absolute inset-0 bg-primary/30 blur-[60px] rounded-full animate-pulse" />
        <div className="relative h-24 w-24 bg-card border-2 border-primary/50 rounded-2xl flex items-center justify-center shadow-2xl shadow-primary/20">
          <BrainCircuit className="h-12 w-12 text-primary animate-bounce" />
        </div>
      </div>

      <h2 className="text-3xl font-display font-bold mb-8 text-white">AI is analyzing your session</h2>

      <div className="w-full max-w-md space-y-4">
        {STEPS.map((step, index) => {
          const isActive = index === currentStep;
          const isDone = index < currentStep;
          
          return (
            <motion.div 
              key={step}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: isActive || isDone ? 1 : 0.4, x: 0 }}
              className={`flex items-center gap-4 p-4 rounded-xl border transition-colors duration-500 ${
                isActive 
                  ? "bg-primary/10 border-primary/30 text-white" 
                  : isDone 
                    ? "bg-white/5 border-white/5 text-muted-foreground" 
                    : "bg-transparent border-transparent text-muted-foreground/50"
              }`}
            >
              {isDone ? (
                <CheckCircle2 className="h-6 w-6 text-green-500 shrink-0" />
              ) : isActive ? (
                <div className="h-6 w-6 rounded-full border-2 border-primary border-t-transparent animate-spin shrink-0" />
              ) : (
                <div className="h-6 w-6 rounded-full border-2 border-white/10 shrink-0" />
              )}
              <span className={`font-medium ${isActive ? 'animate-pulse' : ''}`}>{step}</span>
            </motion.div>
          );
        })}
      </div>
    </PageTransition>
  );
}
