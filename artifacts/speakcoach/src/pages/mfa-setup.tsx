import { useState, useEffect } from "react";
import { useLocation } from "wouter";
import { useTheme } from "@/hooks/use-theme";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { BrainCircuit, Sun, Moon, ShieldCheck, Copy, Check } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { motion } from "framer-motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

function authHeaders(): HeadersInit {
  const token = localStorage.getItem("speakstride_token");
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

type Step = "idle" | "setup" | "verifying" | "done";

export default function MfaSetupPage() {
  const { theme, toggleTheme } = useTheme();
  const [, setLocation] = useLocation();

  const [step, setStep] = useState<Step>("idle");
  const [qrCode, setQrCode] = useState<string | null>(null);
  const [secret, setSecret] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [mfaEmailMode, setMfaEmailMode] = useState(
    () =>
      import.meta.env.VITE_MFA_EMAIL_ENABLED === "1" ||
      import.meta.env.VITE_MFA_EMAIL_ENABLED === "true",
  );

  useEffect(() => {
    let cancelled = false;
    void fetch(`${API_BASE}/api/auth/features`)
      .then((r) => r.json())
      .then((d: { mfa_email_enabled?: boolean }) => {
        if (cancelled || typeof d?.mfa_email_enabled !== "boolean") return;
        setMfaEmailMode(d.mfa_email_enabled);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  // ── Step 1: Fetch QR code ─────────────────────────────────────────────────
  const handleSetup = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/mfa/setup`, {
        method: "POST",
        credentials: "include",
        headers: authHeaders(),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data?.message || "Failed to start MFA setup.");
        return;
      }
      if (data.mfa_method === "email") {
        setMfaEmailMode(true);
        setQrCode(null);
        setSecret(null);
      } else {
        setMfaEmailMode(false);
        setQrCode(data.qr_code);
        setSecret(data.secret);
      }
      setStep("setup");
    } catch {
      setError("Unable to reach the server.");
    } finally {
      setLoading(false);
    }
  };

  // ── Step 2: Confirm OTP ───────────────────────────────────────────────────
  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/mfa/verify-setup`, {
        method: "POST",
        credentials: "include",
        headers: authHeaders(),
        body: JSON.stringify({ code }),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data?.message || "Verification failed.");
        return;
      }
      setStep("done");
    } catch {
      setError("Unable to reach the server.");
    } finally {
      setLoading(false);
    }
  };

  const copySecret = () => {
    if (secret) {
      navigator.clipboard.writeText(secret);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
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
          {/* Header */}
          <div className="flex flex-col items-center text-center mb-6">
            <div className="mx-auto w-14 h-14 bg-primary/8 rounded-2xl border border-primary/15 flex items-center justify-center mb-4">
              <ShieldCheck className="h-7 w-7 text-primary" />
            </div>
            <h1 className="text-2xl font-display font-bold text-foreground mb-1">
              {mfaEmailMode ? "Set up email verification" : "Set up Authenticator"}
            </h1>
            <p className="text-sm text-muted-foreground">
              {mfaEmailMode
                ? "We will email you a one-time code at each sign-in when MFA is enabled."
                : "Add an extra layer of security to your account using a TOTP app (Google Authenticator, Authy, etc.)"}
            </p>
          </div>

          {/* Idle — Start setup */}
          {step === "idle" && (
            <div className="space-y-4">
              <div className="rounded-xl border border-border bg-muted/30 p-4 text-sm text-muted-foreground space-y-2">
                <p className="font-medium text-foreground">How it works:</p>
                <ol className="list-decimal list-inside space-y-1">
                  {mfaEmailMode ? (
                    <>
                      <li>Click begin — we email you a 6-digit code</li>
                      <li>Enter that code here to turn on MFA</li>
                      <li>Each sign-in will email you a new code</li>
                    </>
                  ) : (
                    <>
                      <li>Scan the QR code with your authenticator app</li>
                      <li>Enter the 6-digit code from the app to confirm</li>
                      <li>Every login will require a new code</li>
                    </>
                  )}
                </ol>
              </div>
              {error && <p className="text-xs text-destructive">{error}</p>}
              <Button
                id="btn-start-mfa-setup"
                size="lg"
                className="w-full rounded-lg font-semibold"
                onClick={handleSetup}
                disabled={loading}
              >
                {loading ? "Loading…" : "Begin Setup"}
              </Button>
              <button
                type="button"
                onClick={() => setLocation("/profile")}
                className="w-full text-xs text-muted-foreground hover:text-foreground text-center"
              >
                Cancel — go back to profile
              </button>
            </div>
          )}

          {/* QR or email code step */}
          {step === "setup" && (qrCode || mfaEmailMode) && (
            <form className="space-y-4" onSubmit={handleVerify}>
              {qrCode && !mfaEmailMode && (
                <>
                  <div className="flex justify-center">
                    <img
                      src={qrCode}
                      alt="MFA QR code"
                      className="w-48 h-48 rounded-xl border border-border"
                    />
                  </div>
                  {secret && (
                    <div className="flex items-center gap-2 rounded-lg border border-border bg-muted/30 px-3 py-2">
                      <code className="flex-1 text-xs font-mono text-foreground break-all">
                        {secret}
                      </code>
                      <button
                        type="button"
                        onClick={copySecret}
                        aria-label="Copy secret"
                        className="shrink-0 text-muted-foreground hover:text-foreground transition-colors"
                      >
                        {copied ? (
                          <Check className="h-4 w-4 text-green-500" />
                        ) : (
                          <Copy className="h-4 w-4" />
                        )}
                      </button>
                    </div>
                  )}
                  <p className="text-xs text-muted-foreground text-center">
                    Can&apos;t scan? Enter the code above manually in your authenticator app.
                  </p>
                </>
              )}

              {mfaEmailMode && (
                <p className="text-sm text-muted-foreground text-center">
                  Check your inbox for a message from SpeakStride and enter the 6-digit code below.
                </p>
              )}

              <div className="space-y-1.5">
                <label className="text-sm font-medium text-foreground">
                  {mfaEmailMode ? "Enter the 6-digit code from your email" : "Enter the 6-digit code from your app"}
                </label>
                <Input
                  id="mfa-setup-code"
                  type="text"
                  inputMode="numeric"
                  pattern="[0-9]{6}"
                  maxLength={6}
                  placeholder="000000"
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  required
                  className="text-center text-lg font-mono tracking-widest"
                />
              </div>

              {error && <p className="text-xs text-destructive">{error}</p>}

              <Button
                id="btn-verify-mfa-setup"
                type="submit"
                size="lg"
                className="w-full rounded-lg font-semibold"
                disabled={loading || code.length !== 6}
              >
                {loading ? "Verifying…" : "Verify & Enable MFA"}
              </Button>
            </form>
          )}

          {/* Done */}
          {step === "done" && (
            <div className="space-y-4 text-center">
              <div className="mx-auto w-16 h-16 bg-green-500/10 rounded-full flex items-center justify-center">
                <ShieldCheck className="h-8 w-8 text-green-500" />
              </div>
              <p className="text-foreground font-semibold">MFA is now active!</p>
              <p className="text-sm text-muted-foreground">
                {mfaEmailMode
                  ? "Every sign-in will email you a 6-digit code."
                  : "Every sign-in will require a 6-digit code from your authenticator app."}
              </p>
              <Button
                id="btn-mfa-done"
                size="lg"
                className="w-full rounded-lg font-semibold"
                onClick={() => setLocation("/profile")}
              >
                Go to profile
              </Button>
            </div>
          )}
        </div>
      </motion.div>
    </PageTransition>
  );
}
