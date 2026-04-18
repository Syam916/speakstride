import { useState, useMemo } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useTheme } from "@/hooks/use-theme";
import { useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { BrainCircuit, Sun, Moon, Mail, Lock, User, CheckCircle, AlertCircle } from "lucide-react";
import { Link } from "wouter";
import { PageTransition } from "@/components/page-transition";
import { motion } from "framer-motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

// ─── Password strength ───────────────────────────────────────────────────────
function getPasswordStrength(pwd: string): { score: number; label: string; color: string } {
  if (!pwd) return { score: 0, label: "", color: "" };
  let score = 0;
  if (pwd.length >= 8) score++;
  if (pwd.length >= 12) score++;
  if (/[A-Z]/.test(pwd)) score++;
  if (/[0-9]/.test(pwd)) score++;
  if (/[^A-Za-z0-9]/.test(pwd)) score++;
  if (score <= 1) return { score, label: "Weak", color: "#ef4444" };
  if (score <= 3) return { score, label: "Fair", color: "#f59e0b" };
  if (score === 4) return { score, label: "Strong", color: "#22c55e" };
  return { score, label: "Very strong", color: "#16a34a" };
}

export default function AuthPage() {
  const { login } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [, setLocation] = useLocation();

  const [mode, setMode] = useState<"login" | "signup">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const endpoint =
        mode === "signup" ? "/api/auth/register" : "/api/auth/login";

      const body: Record<string, string> = { email, password };
      if (mode === "signup") body.full_name = fullName;

      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: "POST",
        credentials: "include",       // ← sends / receives HttpOnly cookies
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      const data = await res.json();

      if (!res.ok) {
        setError(data?.message || "Something went wrong. Please try again.");
        return;
      }

      // MFA required — redirect before storing tokens (handles bool or 1 from APIs)
      const needsMfaStep =
        Boolean(data?.mfa_pending_token) &&
        (data?.mfa_required === true || data?.mfa_required === 1);
      if (needsMfaStep) {
        sessionStorage.setItem("mfa_pending_token", String(data.mfa_pending_token));
        if (data?.mfa_channel === "email") {
          sessionStorage.setItem("mfa_channel", "email");
        } else {
          sessionStorage.removeItem("mfa_channel");
        }
        setLocation("/auth/mfa-verify");
        return;
      }

      // Store tokens for legacy Bearer-header clients (kept for compat)
      if (data?.access_token) {
        localStorage.setItem("speakstride_token", data.access_token);
      }
      if (data?.refresh_token) {
        localStorage.setItem("speakstride_refresh_token", data.refresh_token);
      }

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
      {/* Theme toggle */}
      <button
        onClick={toggleTheme}
        aria-label="Toggle theme"
        className="absolute top-5 right-5 h-9 w-9 flex items-center justify-center rounded-lg text-muted-foreground hover:text-foreground hover:bg-secondary border border-border transition-colors duration-150 z-10"
      >
        {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
      </button>

      {/* Glow */}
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
              <BrainCircuit className="h-7 w-7 text-primary" />
            </div>
            <h1 className="text-2xl font-display font-bold text-foreground mb-1">
              {mode === "login" ? "Welcome back" : "Create your account"}
            </h1>
            <p className="text-sm text-muted-foreground">
              {mode === "login"
                ? "Sign in to continue your communication journey."
                : "Sign up to start practicing and tracking your progress."}
            </p>
          </div>

          <Tabs
            value={mode}
            onValueChange={(value) => setMode(value as "login" | "signup")}
            className="w-full"
          >
            <TabsList className="w-full mb-4">
              <TabsTrigger value="login" className="flex-1">Sign in</TabsTrigger>
              <TabsTrigger value="signup" className="flex-1">Create account</TabsTrigger>
            </TabsList>

            <TabsContent value="login" className="mt-0">
              <AuthForm
                mode="login"
                fullName={fullName}
                setFullName={setFullName}
                email={email}
                setEmail={setEmail}
                password={password}
                setPassword={setPassword}
                loading={loading}
                error={error}
                onSubmit={handleSubmit}
              />
            </TabsContent>

            <TabsContent value="signup" className="mt-0">
              <AuthForm
                mode="signup"
                fullName={fullName}
                setFullName={setFullName}
                email={email}
                setEmail={setEmail}
                password={password}
                setPassword={setPassword}
                loading={loading}
                error={error}
                onSubmit={handleSubmit}
              />
            </TabsContent>
          </Tabs>
        </div>
      </motion.div>
    </PageTransition>
  );
}

// ─── AuthForm ────────────────────────────────────────────────────────────────
type AuthFormProps = {
  mode: "login" | "signup";
  fullName: string;
  setFullName: (v: string) => void;
  email: string;
  setEmail: (v: string) => void;
  password: string;
  setPassword: (v: string) => void;
  loading: boolean;
  error: string | null;
  onSubmit: (e: React.FormEvent) => void;
};

function AuthForm({
  mode,
  fullName,
  setFullName,
  email,
  setEmail,
  password,
  setPassword,
  loading,
  error,
  onSubmit,
}: AuthFormProps) {
  const strength = useMemo(
    () => (mode === "signup" ? getPasswordStrength(password) : null),
    [mode, password]
  );

  return (
    <form className="space-y-4" onSubmit={onSubmit}>
      {mode === "signup" && (
        <div className="space-y-1.5">
          <label className="text-sm font-medium text-foreground flex items-center gap-1.5">
            <User className="h-3.5 w-3.5 text-muted-foreground" />
            Full name
          </label>
          <Input
            type="text"
            placeholder="Alex Taylor"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            autoComplete="name"
            required={mode === "signup"}
          />
        </div>
      )}

      <div className="space-y-1.5">
        <label className="text-sm font-medium text-foreground flex items-center gap-1.5">
          <Mail className="h-3.5 w-3.5 text-muted-foreground" />
          Email
        </label>
        <Input
          type="email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="email"
          required
        />
      </div>

      <div className="space-y-1.5">
        <label className="text-sm font-medium text-foreground flex items-center gap-1.5">
          <Lock className="h-3.5 w-3.5 text-muted-foreground" />
          Password
        </label>
        <Input
          type="password"
          placeholder="••••••••"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          minLength={8}
          required
        />

        {/* Password strength meter (signup only) */}
        {mode === "signup" && password && strength && (
          <div className="space-y-1 mt-1">
            <div className="flex gap-1">
              {[1, 2, 3, 4, 5].map((i) => (
                <div
                  key={i}
                  className="h-1 flex-1 rounded-full transition-all duration-300"
                  style={{
                    backgroundColor:
                      i <= strength.score ? strength.color : "var(--border)",
                  }}
                />
              ))}
            </div>
            <p
              className="text-xs font-medium"
              style={{ color: strength.color }}
            >
              {strength.label}
            </p>
          </div>
        )}

        {mode === "signup" && !password && (
          <p className="text-xs text-muted-foreground">
            Use at least 8 characters for a secure password.
          </p>
        )}
      </div>

      {/* Signup password rules */}
      {mode === "signup" && password.length > 0 && (
        <ul className="space-y-0.5 text-xs">
          <PasswordRule ok={password.length >= 8} label="At least 8 characters" />
          <PasswordRule ok={/[A-Z]/.test(password)} label="One uppercase letter" />
          <PasswordRule ok={/[0-9]/.test(password)} label="One number" />
        </ul>
      )}

      {error && (
        <p className="text-xs text-destructive mt-1.5 text-left flex items-center gap-1.5">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          {error}
        </p>
      )}

      <Button
        type="submit"
        id={mode === "login" ? "btn-sign-in" : "btn-create-account"}
        size="lg"
        className="w-full rounded-lg font-semibold bg-primary text-primary-foreground hover:bg-primary/90 shadow-sm hover:shadow-md transition-all duration-200"
        disabled={loading}
      >
        {loading
          ? mode === "login"
            ? "Signing in…"
            : "Creating account…"
          : mode === "login"
          ? "Sign in"
          : "Create account"}
      </Button>

      {mode === "login" && (
        <div className="space-y-2 text-center">
          <p className="text-xs text-muted-foreground text-balance px-1">
            If your account uses two-factor authentication, you&apos;ll enter a verification code on
            the next screen after a correct password.
          </p>
          <p className="text-xs text-muted-foreground">
            <Link
              href="/auth/forgot-password"
              className="font-medium text-foreground hover:underline"
            >
              Forgot password?
            </Link>
          </p>
          <p className="text-xs text-muted-foreground">
            Don't have an account yet? Use the{" "}
            <span className="font-medium text-foreground">Create account</span> tab above to
            get started.
          </p>
        </div>
      )}
    </form>
  );
}

function PasswordRule({ ok, label }: { ok: boolean; label: string }) {
  return (
    <li className={`flex items-center gap-1.5 ${ok ? "text-green-500" : "text-muted-foreground"}`}>
      <CheckCircle className={`h-3 w-3 ${ok ? "opacity-100" : "opacity-30"}`} />
      {label}
    </li>
  );
}
