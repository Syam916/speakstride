import { useGetAnalyticsOverview } from "@workspace/api-client-react";
import { Link } from "wouter";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Flame, Target, Trophy, ArrowRight, Loader2, PlayCircle, TrendingUp } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { ScoreRadar } from "@/components/score-radar";
import { motion } from "framer-motion";

export default function DashboardPage() {
  const { data, isLoading, isError, error } = useGetAnalyticsOverview();

  if (isLoading) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="flex h-[60vh] flex-col items-center justify-center gap-2 px-4 text-center">
        <p className="text-destructive text-sm font-medium">Could not load your analytics.</p>
        <p className="text-muted-foreground text-xs max-w-md">
          {error instanceof Error ? error.message : "Sign in again or check that the API is running."}
        </p>
      </div>
    );
  }

  const overview = data;

  return (
    <PageTransition className="space-y-6">
      {/* Header */}
      <motion.header
        className="flex flex-col md:flex-row md:items-center justify-between gap-4"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
      >
        <div>
          <h1 className="text-2xl md:text-3xl font-display font-bold text-foreground">
            Welcome back, Alex
          </h1>
          <p className="text-muted-foreground text-sm mt-0.5">
            You're on a {overview.practiceStreak}-day streak — keep the momentum going.
          </p>
        </div>
        <Link href="/practice">
          <Button size="default" className="rounded-lg gap-2 font-semibold shadow-sm hover:shadow-md transition-all duration-200">
            <PlayCircle className="h-4 w-4" />
            Start Practice
          </Button>
        </Link>
      </motion.header>

      {/* Metric cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {[
          {
            icon: <Flame className="h-5 w-5 text-orange-500" />,
            iconBg: "bg-orange-50 dark:bg-orange-500/10 border-orange-100 dark:border-orange-500/20",
            label: "Practice Streak",
            value: `${overview.practiceStreak} days`,
            trend: "Keep it up!",
          },
          {
            icon: <Trophy className="h-5 w-5 text-amber-500" />,
            iconBg: "bg-amber-50 dark:bg-amber-500/10 border-amber-100 dark:border-amber-500/20",
            label: "Average Score",
            value: `${overview.averageScore}/100`,
            trend: "Top 15% of users",
          },
          {
            icon: <TrendingUp className="h-5 w-5 text-primary" />,
            iconBg: "bg-primary/8 border-primary/15",
            label: "Total Sessions",
            value: String(overview.totalSessions ?? 0),
            trend: `+${overview.weeklyImprovement ?? 4} pts this week`,
          },
        ].map((m, i) => (
          <motion.div
            key={m.label}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: i * 0.08 }}
          >
            <MetricCard {...m} />
          </motion.div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <motion.div
          className="lg:col-span-2"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.28 }}
        >
          <Card className="glass-card border-border h-full">
            <CardHeader className="pb-2">
              <CardTitle className="text-base font-semibold text-foreground">Performance Breakdown</CardTitle>
            </CardHeader>
            <CardContent>
              <ScoreRadar data={overview.recentScores} />
            </CardContent>
          </Card>
        </motion.div>

        <div className="space-y-4">
          {/* AI Recommendation */}
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.36 }}
          >
            <Card className="glass-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-base font-semibold text-foreground">AI Recommendation</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground mb-4 leading-relaxed">
                  Your fluency score dipped slightly. Try a pacing-focused session today to build consistency.
                </p>
                <Link href="/practice/prompts">
                  <Button
                    variant="outline"
                    size="sm"
                    className="w-full justify-between rounded-lg border-border hover:bg-secondary hover:text-foreground hover:border-border transition-colors duration-150"
                  >
                    Fluency Prompts
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
              </CardContent>
            </Card>
          </motion.div>

          {/* Weekly goal */}
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.44 }}
          >
            <Card className="glass-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-base font-semibold text-foreground">Weekly Goal</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="flex justify-between text-sm mb-2">
                  <span className="text-muted-foreground">3 / 5 Sessions</span>
                  <span className="text-primary font-semibold">60%</span>
                </div>
                <div className="h-1.5 w-full bg-secondary rounded-full overflow-hidden">
                  <div className="h-full bg-primary rounded-full w-[60%] transition-all duration-700" />
                </div>
                <p className="text-xs text-muted-foreground mt-3">2 more sessions to hit your weekly target</p>
              </CardContent>
            </Card>
          </motion.div>
        </div>
      </div>
    </PageTransition>
  );
}

function MetricCard({ icon, iconBg, label, value, trend }: {
  icon: React.ReactNode;
  iconBg: string;
  label: string;
  value: string;
  trend: string;
}) {
  return (
    <Card className="glass-card border-border">
      <CardContent className="p-5">
        <div className="flex items-start justify-between mb-3">
          <div className={`h-10 w-10 rounded-lg border flex items-center justify-center ${iconBg}`}>
            {icon}
          </div>
        </div>
        <p className="text-xs text-muted-foreground font-medium mb-1">{label}</p>
        <h3 className="text-2xl font-display font-bold text-foreground">{value}</h3>
        <p className="text-xs text-muted-foreground mt-2">{trend}</p>
      </CardContent>
    </Card>
  );
}
