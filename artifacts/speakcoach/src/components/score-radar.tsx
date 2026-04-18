import { Radar, RadarChart, PolarGrid, PolarAngleAxis, ResponsiveContainer, PolarRadiusAxis } from "recharts";

interface ScoreRadarProps {
  data?: {
    grammar?: number;
    fluency?: number;
    vocabulary?: number;
    clarity?: number;
    confidence?: number;
  };
}

export function ScoreRadar({ data }: ScoreRadarProps) {
  const safeData = {
    grammar: data?.grammar ?? 0,
    fluency: data?.fluency ?? 0,
    vocabulary: data?.vocabulary ?? 0,
    clarity: data?.clarity ?? 0,
    confidence: data?.confidence ?? 0,
  };

  const chartData = [
    { subject: "Grammar", score: safeData.grammar },
    { subject: "Fluency", score: safeData.fluency },
    { subject: "Vocabulary", score: safeData.vocabulary },
    { subject: "Clarity", score: safeData.clarity },
    { subject: "Confidence", score: safeData.confidence },
  ];

  return (
    <div className="h-[300px] w-full font-sans">
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart cx="50%" cy="50%" outerRadius="70%" data={chartData}>
          <PolarGrid stroke="hsl(var(--border))" />
          <PolarAngleAxis 
            dataKey="subject" 
            tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 13, fontWeight: 500 }} 
          />
          <PolarRadiusAxis angle={30} domain={[0, 100]} tick={false} axisLine={false} />
          <Radar
            name="Score"
            dataKey="score"
            stroke="hsl(var(--primary))"
            strokeWidth={3}
            fill="url(#colorScore)"
            fillOpacity={0.5}
          />
          <defs>
            <linearGradient id="colorScore" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="hsl(var(--primary))" stopOpacity={0.8}/>
              <stop offset="95%" stopColor="hsl(var(--accent))" stopOpacity={0.2}/>
            </linearGradient>
          </defs>
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
