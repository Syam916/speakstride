import { Switch, Route, Router as WouterRouter, Redirect } from "wouter";
import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AuthProvider, useAuth } from "@/hooks/use-auth";
import { useToast } from "@/hooks/use-toast";
import { ThemeProvider } from "@/hooks/use-theme";
import { Layout } from "@/components/layout";
import NotFound from "@/pages/not-found";
import { useEffect } from "react";
import { ToastAction } from "@/components/ui/toast";

import LandingPage from "@/pages/landing";
import AuthPage from "@/pages/auth";
import ForgotPasswordPage from "@/pages/forgot-password";
import ResetPasswordPage from "@/pages/reset-password";
import VerifyEmailPage from "@/pages/verify-email";
import MfaVerifyPage from "@/pages/mfa-verify";
import MfaSetupPage from "@/pages/mfa-setup";
import DashboardPage from "@/pages/dashboard";
import PracticeModePage from "@/pages/practice";
import UploadTranscriptPage from "@/pages/upload-transcript";
import UploadAudioPage from "@/pages/upload-audio";
import PromptsPage from "@/pages/prompts";
import RecordPage from "@/pages/record";
import ProcessingPage from "@/pages/processing";
import ResultsPage from "@/pages/results";
import HistoryPage from "@/pages/history";
import AnalyticsPage from "@/pages/analytics";
import ProfilePage from "@/pages/profile";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false },
  },
});
const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

function AsyncAnalysisNotifier() {
  const { toast } = useToast();
  const queryClient = useQueryClient();

  useEffect(() => {
    const notifyPendingError = () => {
      const pendingError = localStorage.getItem("speakstride_pending_analysis_error");
      if (!pendingError) return;
      localStorage.removeItem("speakstride_pending_analysis_error");
      toast({
        title: "Background Analysis",
        description: pendingError,
        variant: "destructive",
      });
    };

    const interval = window.setInterval(async () => {
      notifyPendingError();
      const jobId = localStorage.getItem("speakstride_pending_analysis_job_id");
      if (!jobId) return;

      try {
        const token = localStorage.getItem("speakstride_token");
        const response = await fetch(`${API_BASE}/api/transcripts/jobs/${jobId}`, {
          headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        });
        if (!response.ok) return;
        const payload = await response.json();
        const status = payload?.status;
        if (status === "completed") {
          localStorage.removeItem("speakstride_pending_analysis_job_id");
          void queryClient.invalidateQueries({ queryKey: ["/api/sessions"] });
          toast({
            title: "Analysis completed",
            description: "Session analysis is ready. You can view it in History.",
            action: (
              <ToastAction altText="Open History" onClick={() => (window.location.href = "/history")}>
                Open History
              </ToastAction>
            ),
          });
        } else if (status === "failed") {
          localStorage.removeItem("speakstride_pending_analysis_job_id");
          toast({
            title: "Analysis failed",
            description: payload?.error || "Background analysis failed.",
            variant: "destructive",
          });
        }
      } catch {
        // Keep polling silently; transient network failures are expected.
      }
    }, 3500);

    return () => {
      window.clearInterval(interval);
    };
  }, [toast, queryClient]);

  return null;
}

function ProtectedRoute({ component: Component }: { component: any }) {
  const { isAuthenticated, isReady } = useAuth();
  if (!isReady) return null;
  if (!isAuthenticated) return <Redirect to="/auth" />;
  return (
    <Layout>
      <Component />
    </Layout>
  );
}

function Router() {
  return (
    <Switch>
      <Route path="/" component={LandingPage} />
      <Route path="/auth" component={AuthPage} />
      <Route path="/auth/forgot-password" component={ForgotPasswordPage} />
      <Route path="/auth/reset-password" component={ResetPasswordPage} />
      <Route path="/auth/verify-email" component={VerifyEmailPage} />
      <Route path="/auth/mfa-verify" component={MfaVerifyPage} />
      <Route path="/auth/mfa-setup"><ProtectedRoute component={MfaSetupPage} /></Route>
      <Route path="/dashboard"><ProtectedRoute component={DashboardPage} /></Route>
      <Route path="/practice"><ProtectedRoute component={PracticeModePage} /></Route>
      <Route path="/practice/upload"><ProtectedRoute component={UploadTranscriptPage} /></Route>
      <Route path="/practice/upload-audio"><ProtectedRoute component={UploadAudioPage} /></Route>
      <Route path="/practice/prompts"><ProtectedRoute component={PromptsPage} /></Route>
      <Route path="/practice/record/:id">
        {(params) => <ProtectedRoute component={() => <RecordPage params={params} />} />}
      </Route>
      <Route path="/practice/processing"><ProtectedRoute component={ProcessingPage} /></Route>
      <Route path="/sessions/:id">
        {(params) => <ProtectedRoute component={() => <ResultsPage params={params} />} />}
      </Route>
      <Route path="/history"><ProtectedRoute component={HistoryPage} /></Route>
      <Route path="/analytics"><ProtectedRoute component={AnalyticsPage} /></Route>
      <Route path="/profile"><ProtectedRoute component={ProfilePage} /></Route>
      <Route component={NotFound} />
    </Switch>
  );
}

function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider>
          <AuthProvider>
            <WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/, "")}>
              <AsyncAnalysisNotifier />
              <Router />
            </WouterRouter>
          </AuthProvider>
          <Toaster />
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}

export default App;
