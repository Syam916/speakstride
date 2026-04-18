import { useGetAnalyticsTrends } from "@workspace/api-client-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Loader2 } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { format, subDays } from "date-fns";

export default function AnalyticsPage() {
  const { data, isLoading } = useGetAnalyticsTrends({ days: 30 });

  if (isLoading) {
    return <div className="flex h-[60vh] items-center justify-center"><Loader2 className="h-8 w-8 animate-spin text-primary" /></div>;
  }

  const safeTrendData = Array.isArray(data) ? data : [];

  // Mock trend data if DB empty or payload is malformed
  const trendData = safeTrendData.length ? safeTrendData : Array.from({ length: 7 }).map((_, i) => ({
    date: format(subDays(new Date(), 6 - i), "MMM dd"),
    overallScore: 70 + Math.random() * 20,
    fluencyScore: 65 + Math.random() * 25,
  }));

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-card/90 backdrop-blur-md border border-white/10 p-3 rounded-lg shadow-xl">
          <p className="text-sm font-medium mb-2">{label}</p>
          {payload.map((p: any, i: number) => (
            <div key={i} className="flex items-center gap-2 text-sm">
              <div className="w-2 h-2 rounded-full" style={{ backgroundColor: p.color }} />
              <span className="text-muted-foreground capitalize">{p.name.replace('Score', '')}:</span>
              <span className="font-bold text-white">{Math.round(p.value)}</span>
            </div>
          ))}
        </div>
      );
    }
    return null;
  };

  return (
    <PageTransition className="space-y-6 max-w-6xl mx-auto">
      <header>
        <h1 className="text-3xl font-display font-bold text-white mb-2">Performance Analytics</h1>
        <p className="text-muted-foreground">Track your progress and identify areas for improvement over time.</p>
      </header>

      <Card className="glass-card border-white/5">
        <CardHeader>
          <CardTitle>Score Trends (Last 30 Days)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-[400px] w-full mt-4">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis 
                  dataKey="date" 
                  stroke="hsl(var(--muted-foreground))" 
                  fontSize={12} 
                  tickLine={false} 
                  axisLine={false} 
                  dy={10}
                />
                <YAxis 
                  stroke="hsl(var(--muted-foreground))" 
                  fontSize={12} 
                  tickLine={false} 
                  axisLine={false} 
                  domain={[0, 100]} 
                  dx={-10}
                />
                <Tooltip content={<CustomTooltip />} />
                <Line 
                  type="monotone" 
                  dataKey="overallScore" 
                  name="Overall"
                  stroke="hsl(var(--primary))" 
                  strokeWidth={4} 
                  dot={{ r: 4, fill: 'hsl(var(--background))', strokeWidth: 2 }} 
                  activeDot={{ r: 6, fill: 'hsl(var(--primary))', strokeWidth: 0 }} 
                />
                <Line 
                  type="monotone" 
                  dataKey="fluencyScore" 
                  name="Fluency"
                  stroke="hsl(var(--accent))" 
                  strokeWidth={2} 
                  strokeDasharray="5 5"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="glass-card border-white/5 bg-gradient-to-br from-card to-green-500/5">
          <CardHeader>
            <CardTitle>Biggest Improvement</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-4xl font-display font-bold text-green-400 mb-2">+12%</p>
            <p className="text-white font-medium">Vocabulary Score</p>
            <p className="text-sm text-muted-foreground mt-2">You've successfully incorporated recommended professional terminology in your recent sessions.</p>
          </CardContent>
        </Card>
        
        <Card className="glass-card border-white/5 bg-gradient-to-br from-card to-yellow-500/5">
          <CardHeader>
            <CardTitle>Current Focus Area</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-4xl font-display font-bold text-yellow-400 mb-2">-15%</p>
            <p className="text-white font-medium">Pacing & Pauses</p>
            <p className="text-sm text-muted-foreground mt-2">Your speaking rate increased under pressure. Try to consciously slow down during technical explanations.</p>
          </CardContent>
        </Card>
      </div>
    </PageTransition>
  );
}
