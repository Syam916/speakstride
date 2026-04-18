import { useGetUserProfile, useUpdateUserProfile } from "@workspace/api-client-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Loader2, Save, User as UserIcon, Shield } from "lucide-react";
import { Link } from "wouter";
import { PageTransition } from "@/components/page-transition";
import { useState, useEffect } from "react";
import { useToast } from "@/hooks/use-toast";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

export default function ProfilePage() {
  const { data: profile, isLoading, refetch } = useGetUserProfile();
  const updateProfile = useUpdateUserProfile();
  const { toast } = useToast();
  const [resendBusy, setResendBusy] = useState(false);
  
  const [formData, setFormData] = useState({
    name: "",
    goal: "",
    dailyGoalMinutes: 15
  });

  useEffect(() => {
    if (profile) {
      setFormData({
        name: profile.name || "",
        goal: profile.goal || "",
        dailyGoalMinutes: profile.dailyGoalMinutes ?? 15,
      });
    }
  }, [profile]);

  if (isLoading) {
    return <div className="flex h-[60vh] items-center justify-center"><Loader2 className="h-8 w-8 animate-spin text-primary" /></div>;
  }

  const isVerified = Boolean((profile as { isVerified?: boolean } | undefined)?.isVerified);
  const mfaEnabled = Boolean((profile as { mfaEnabled?: boolean } | undefined)?.mfaEnabled);

  const handleResendVerification = async () => {
    const email = profile?.email?.trim();
    if (!email) return;
    setResendBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/resend-verification`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const data = await res.json().catch(() => ({}));
      toast({
        title: res.ok ? "Email sent" : "Could not resend",
        description: data?.message || (res.ok ? "Check your inbox." : "Try again later."),
        variant: res.ok ? "default" : "destructive",
      });
    } catch {
      toast({ title: "Network error", variant: "destructive" });
    } finally {
      setResendBusy(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await updateProfile.mutateAsync({ data: formData });
      void refetch();
      toast({
        title: "Profile Updated",
        description: "Your settings have been saved successfully.",
      });
    } catch (err) {
      toast({
        title: "Could not save",
        description: err instanceof Error ? err.message : "Please try again.",
        variant: "destructive",
      });
    }
  };

  return (
    <PageTransition className="max-w-2xl mx-auto space-y-6">
      <header>
        <h1 className="text-3xl font-display font-bold text-white mb-2">Profile Settings</h1>
        <p className="text-muted-foreground">Manage your personal information and practice goals.</p>
      </header>

      {!isVerified && profile?.email && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-100/90 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <span>Your email is not verified yet. Some features may be limited until you confirm it.</span>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="shrink-0 border-amber-500/40"
            disabled={resendBusy}
            onClick={() => void handleResendVerification()}
          >
            {resendBusy ? "Sending…" : "Resend verification email"}
          </Button>
        </div>
      )}

      <Card className="glass-card border-white/5">
        <CardHeader>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 border border-primary/20">
              <Shield className="h-5 w-5 text-primary" />
            </div>
            <div>
              <CardTitle className="text-lg">Security</CardTitle>
              <CardDescription>Two-factor sign-in (email or authenticator app)</CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 rounded-xl border border-white/10 bg-black/20 px-4 py-3">
            <div>
              <p className="text-sm font-medium text-foreground">Two-factor authentication</p>
              <p className="text-xs text-muted-foreground mt-0.5">
                {mfaEnabled
                  ? "On — after your password, you'll enter a code when you sign in."
                  : "Off — add a second step so only you can sign in even if your password leaks."}
              </p>
            </div>
            <Button asChild variant={mfaEnabled ? "secondary" : "default"} size="sm" className="shrink-0">
              <Link href="/auth/mfa-setup">{mfaEnabled ? "Manage MFA" : "Set up MFA"}</Link>
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card className="glass-card border-white/5">
        <CardHeader>
          <div className="flex items-center gap-4">
            <div className="h-16 w-16 rounded-2xl bg-gradient-to-br from-primary to-accent p-0.5">
              <img 
                src={`${import.meta.env.BASE_URL}images/avatar-demo.png`} 
                alt="Avatar" 
                className="w-full h-full object-cover rounded-[14px]"
                onError={(e) => {
                  e.currentTarget.style.display = 'none';
                  e.currentTarget.parentElement!.innerHTML = '<UserIcon class="w-8 h-8 text-white mx-auto mt-4" />';
                }}
              />
            </div>
            <div>
              <CardTitle>{formData.name || "Your profile"}</CardTitle>
              <CardDescription>{profile?.email ?? ""}</CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-6 mt-4">
            <div className="space-y-2">
              <Label htmlFor="name">Display Name</Label>
              <Input 
                id="name" 
                value={formData.name} 
                onChange={e => setFormData(p => ({ ...p, name: e.target.value }))}
                className="bg-black/20 border-white/10 focus-visible:ring-primary"
              />
            </div>
            
            <div className="space-y-2">
              <Label htmlFor="goal">Primary Focus Goal</Label>
              <Input 
                id="goal" 
                value={formData.goal} 
                onChange={e => setFormData(p => ({ ...p, goal: e.target.value }))}
                className="bg-black/20 border-white/10 focus-visible:ring-primary"
                placeholder="e.g. Prepare for technical interviews"
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="dailyGoal">Daily Practice Goal (minutes)</Label>
              <Input 
                id="dailyGoal" 
                type="number"
                value={formData.dailyGoalMinutes} 
                onChange={e => setFormData(p => ({ ...p, dailyGoalMinutes: parseInt(e.target.value) || 15 }))}
                className="bg-black/20 border-white/10 focus-visible:ring-primary max-w-[200px]"
              />
            </div>

            <Button type="submit" disabled={updateProfile.isPending} className="w-full sm:w-auto">
              {updateProfile.isPending ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
              Save Changes
            </Button>
          </form>
        </CardContent>
      </Card>
    </PageTransition>
  );
}
