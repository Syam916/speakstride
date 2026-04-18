import { useState } from "react";
import { Link, useLocation } from "wouter";
import { useTheme } from "@/hooks/use-theme";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { BrainCircuit, Sun, Moon, Mail, ArrowLeft } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { motion } from "framer-motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

export default function ForgotPasswordPage() {
  const { theme, toggleTheme } = useTheme();
  const [, setLocation] = useLocation();
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/forgot-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim().toLowerCase() }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(data?.message || "Request failed.");
        return;
      }
      setMessage(data?.message || "Check your email for next steps.");
    } catch {
      setError("Unable to reach the server.");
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
          <button
            type="button"
            onClick={() => setLocation("/auth")}
            className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground mb-6"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to sign in
          </button>

          <div className="flex flex-col items-center text-center mb-6">
            <div className="mx-auto w-14 h-14 bg-primary/8 rounded-2xl border border-primary/15 flex items-center justify-center mb-4">
              <BrainCircuit className="h-7 w-7 text-primary" />
            </div>
            <h1 className="text-2xl font-display font-bold text-foreground mb-1">Reset password</h1>
            <p className="text-sm text-muted-foreground">
              Enter your email and we will send you a reset link if an account exists.
            </p>
          </div>

          <form className="space-y-4" onSubmit={handleSubmit}>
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
            {error && <p className="text-xs text-destructive">{error}</p>}
            {message && <p className="text-xs text-muted-foreground text-left">{message}</p>}
            <Button type="submit" size="lg" className="w-full rounded-lg font-semibold" disabled={loading}>
              {loading ? "Sending…" : "Send reset link"}
            </Button>
          </form>

          <p className="text-xs text-muted-foreground text-center mt-6">
            <Link href="/auth" className="font-medium text-foreground hover:underline">
              Return to sign in
            </Link>
          </p>
        </div>
      </motion.div>
    </PageTransition>
  );
}
