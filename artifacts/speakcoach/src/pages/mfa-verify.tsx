import { useState, useMemo } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useLocation } from "wouter";
import { useTheme } from "@/hooks/use-theme";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { BrainCircuit, Sun, Moon, ShieldCheck, AlertCircle } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { motion } from "framer-motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

export default function MfaVerifyPage() {
  const { login } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [, setLocation] = useLocation();

  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const emailChannel = useMemo(() => {
    if (typeof sessionStorage === "undefined") return false;
    return sessionStorage.getItem("mfa_channel") === "email";
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    const pendingToken = sessionStorage.getItem("mfa_pending_token") || "";
    if (!pendingToken) {
      setError("MFA session expired. Please sign in again.");
      setLoading(false);
      setLocation("/auth");
      return;
    }

    try {
      const res = await fetch(`${API_BASE}/api/auth/mfa/validate`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mfa_pending_token: pendingToken, code }),
      });

      const data = await res.json();

      if (!res.ok) {
        setError(data?.message || "Invalid code. Please try again.");
        return;
      }

      // Store tokens for legacy clients
      if (data?.access_token) {
        localStorage.setItem("speakstride_token", data.access_token);
      }
      if (data?.refresh_token) {
        localStorage.setItem("speakstride_refresh_token", data.refresh_token);
      }

      sessionStorage.removeItem("mfa_pending_token");
      sessionStorage.removeItem("mfa_channel");
      login();
      setLocation("/dashboard");
    } catch {
      setError("Unable to reach the server. Please try again.");
    } finally {
      setLoading(false);
    }
  };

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
        className="w-full max-w-md bg-card rounded-2xl border border-border shadow-lg relative z-10 overflow-hidden"
        initial={{ opacity: 0, y: 24, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.4, ease: "easeOut" }}
      >
        <div className="h-0.5 w-full bg-gradient-to-r from-primary/60 via-primary to-purple-500/60" />

        <div className="p-8">
          <div className="flex flex-col items-center text-center mb-6">
            <div className="mx-auto w-14 h-14 bg-primary/8 rounded-2xl border border-primary/15 flex items-center justify-center mb-4">
              <ShieldCheck className="h-7 w-7 text-primary" />
            </div>
            <h1 className="text-2xl font-display font-bold text-foreground mb-1">
              Two-factor verification
            </h1>
            <p className="text-sm text-muted-foreground">
              {emailChannel
                ? "We sent a 6-digit code to your email. Enter it below to finish signing in."
                : "Open your authenticator app and enter the 6-digit code for SpeakStride."}
            </p>
          </div>

          <form className="space-y-4" onSubmit={handleSubmit}>
            <div className="space-y-1.5">
              <label className="text-sm font-medium text-foreground">
                {emailChannel ? "Email code" : "Authenticator code"}
              </label>
              <Input
                id="mfa-verify-code"
                type="text"
                inputMode="numeric"
                pattern="[0-9]{6}"
                maxLength={6}
                placeholder="000000"
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                autoFocus
                required
                className="text-center text-2xl font-mono tracking-[0.4em] h-14"
              />
            </div>

            {error && (
              <p className="text-xs text-destructive flex items-center gap-1.5">
                <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                {error}
              </p>
            )}

            <Button
              id="btn-verify-mfa"
              type="submit"
              size="lg"
              className="w-full rounded-lg font-semibold"
              disabled={loading || code.length !== 6}
            >
              {loading ? "Verifying…" : "Verify"}
            </Button>

            <button
              type="button"
              onClick={() => {
                sessionStorage.removeItem("mfa_pending_token");
                sessionStorage.removeItem("mfa_channel");
                setLocation("/auth");
              }}
              className="w-full text-xs text-muted-foreground hover:text-foreground text-center"
            >
              ← Back to sign in
            </button>
          </form>
        </div>
      </motion.div>
    </PageTransition>
  );
}
