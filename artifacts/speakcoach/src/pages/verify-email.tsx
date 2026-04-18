import { useEffect, useState } from "react";
import { useLocation } from "wouter";
import { useTheme } from "@/hooks/use-theme";
import { Button } from "@/components/ui/button";
import { BrainCircuit, Sun, Moon, Loader2 } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { motion } from "framer-motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

export default function VerifyEmailPage() {
  const { theme, toggleTheme } = useTheme();
  const [, setLocation] = useLocation();
  const [token] = useState(() => {
    const q = typeof window !== "undefined" ? window.location.search : "";
    return new URLSearchParams(q).get("token")?.trim() ?? "";
  });

  const [status, setStatus] = useState<"idle" | "loading" | "ok" | "err">("idle");
  const [detail, setDetail] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setStatus("err");
      setDetail("Missing verification token.");
      return;
    }
    let cancelled = false;
    (async () => {
      setStatus("loading");
      try {
        const res = await fetch(`${API_BASE}/api/auth/verify-email`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token }),
        });
        const data = await res.json().catch(() => ({}));
        if (cancelled) return;
        if (!res.ok) {
          setStatus("err");
          setDetail(data?.message || "Verification failed.");
          return;
        }
        setStatus("ok");
        setDetail(data?.message || "Your email is verified.");
      } catch {
        if (!cancelled) {
          setStatus("err");
          setDetail("Unable to reach the server.");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <PageTransition className="min-h-screen bg-background flex items-center justify-center p-4 relative overflow-hidden">
      <button
        type="button"
        onClick={toggleTheme}
        aria-label="Toggle theme"
        className="absolute top-5 right-5 h-9 w-9 flex items-center justify-center rounded-lg text-muted-foreground hover:text-foreground hover:bg-secondary border border-border transition-colors duration-150 z-10"
      >
        {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
      </button>

      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] bg-primary/5 blur-[100px] rounded-full pointer-events-none" />

      <motion.div
        className="w-full max-w-md bg-card rounded-2xl border border-border shadow-lg relative z-10 overflow-hidden text-center p-8"
        initial={{ opacity: 0, y: 24, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.4, ease: "easeOut" }}
      >
        <div className="h-0.5 w-full bg-gradient-to-r from-primary/60 via-primary to-purple-500/60 -mx-8 -mt-8 mb-8" />
        <div className="mx-auto w-14 h-14 bg-primary/8 rounded-2xl border border-primary/15 flex items-center justify-center mb-4">
          <BrainCircuit className="h-7 w-7 text-primary" />
        </div>
        <h1 className="text-2xl font-display font-bold text-foreground mb-2">Email verification</h1>
        {status === "loading" && (
          <div className="flex flex-col items-center gap-3 py-6">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
            <p className="text-sm text-muted-foreground">Confirming your email…</p>
          </div>
        )}
        {status === "ok" && <p className="text-sm text-muted-foreground mb-6">{detail}</p>}
        {status === "err" && <p className="text-sm text-destructive mb-6">{detail}</p>}
        <Button
          type="button"
          variant="secondary"
          className="w-full"
          onClick={() => setLocation("/auth")}
        >
          Go to sign in
        </Button>
      </motion.div>
    </PageTransition>
  );
}
