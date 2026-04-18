import { useGetSessions } from "@workspace/api-client-react";
import { Link } from "wouter";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Loader2, ArrowRight } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { format } from "date-fns";

export default function HistoryPage() {
  const { data, isLoading, isError, error, refetch } = useGetSessions({ limit: 20 });

  if (isLoading) {
    return <div className="flex h-[60vh] items-center justify-center"><Loader2 className="h-8 w-8 animate-spin text-primary" /></div>;
  }

  if (isError) {
    const message = error instanceof Error ? error.message : "Request failed";
    return (
      <PageTransition className="space-y-6 max-w-5xl mx-auto">
        <header>
          <h1 className="text-3xl font-display font-bold text-foreground mb-2">Practice History</h1>
          <p className="text-muted-foreground">We could not load your sessions from the server.</p>
        </header>
        <Card className="glass-card border-border/40">
          <CardContent className="p-6 space-y-4">
            <p className="text-sm text-destructive">{message}</p>
            <p className="text-sm text-muted-foreground">
              Ensure the Flask backend is running and <code className="text-xs">VITE_API_BASE_URL</code> points to it (e.g. <code className="text-xs">http://localhost:5000</code>), then try again.
            </p>
            <Button type="button" variant="secondary" onClick={() => void refetch()}>
              Retry
            </Button>
          </CardContent>
        </Card>
      </PageTransition>
    );
  }

  const sessions = Array.isArray(data?.sessions) ? data!.sessions : [];
  const hasSessions = sessions.length > 0;

  return (
    <PageTransition className="space-y-6 max-w-5xl mx-auto">
      <header>
        <h1 className="text-3xl font-display font-bold text-foreground mb-2">Practice History</h1>
        <p className="text-muted-foreground">Review your past sessions and track your progress.</p>
        <div className="mt-3">
          {hasSessions ? (
            <span className="inline-flex items-center rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-1 text-xs text-emerald-700 dark:text-emerald-300">
              Loaded from your account
            </span>
          ) : (
            <span className="inline-flex items-center rounded-full border border-border bg-muted/40 px-3 py-1 text-xs text-muted-foreground">
              No completed sessions yet. End a practice call from Record to analyze and save one here.
            </span>
          )}
        </div>
      </header>

      <Card className="glass-card border-border/40">
        <CardContent className="p-0">
          <Table>
            <TableHeader className="bg-muted/40">
              <TableRow className="border-border/50 hover:bg-transparent">
                <TableHead className="text-muted-foreground pl-6">Date</TableHead>
                <TableHead className="text-muted-foreground">Type</TableHead>
                <TableHead className="text-muted-foreground">Duration</TableHead>
                <TableHead className="text-muted-foreground text-right">Score</TableHead>
                <TableHead className="text-right pr-6"></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sessions.map((session) => (
                <TableRow key={session.id} className="border-border/50 hover:bg-muted/40 transition-colors">
                  <TableCell className="font-medium pl-6">
                    {format(new Date(session.createdAt), "MMM d, yyyy")}
                  </TableCell>
                  <TableCell className="capitalize">{session.type}</TableCell>
                  <TableCell>{session.durationSeconds ? `${Math.round(session.durationSeconds / 60)}m ${session.durationSeconds % 60}s` : '-'}</TableCell>
                  <TableCell className="text-right font-bold text-foreground">
                    {session.overallScore ? (
                      <span className={`px-2 py-1 rounded-md ${
                        session.overallScore >= 80 ? 'bg-green-500/15 text-green-700 dark:text-green-300' :
                        session.overallScore >= 70 ? 'bg-yellow-500/15 text-yellow-700 dark:text-yellow-300' :
                        'bg-red-500/15 text-red-700 dark:text-red-300'
                      }`}>
                        {session.overallScore}
                      </span>
                    ) : 'Pending'}
                  </TableCell>
                  <TableCell className="text-right pr-6">
                    <Link href={`/sessions/${session.id}`}>
                      <Button variant="ghost" size="sm" className="hover:bg-muted">
                        View <ArrowRight className="ml-2 h-4 w-4" />
                      </Button>
                    </Link>
                  </TableCell>
                </TableRow>
              ))}
              {sessions.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5} className="text-center py-10 text-muted-foreground">
                    No sessions recorded yet. Start practicing!
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </PageTransition>
  );
}
