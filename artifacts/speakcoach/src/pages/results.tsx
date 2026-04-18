import { useGetSession } from "@workspace/api-client-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Loader2, AlertCircle, CheckCircle2, Lightbulb, Play, BrainCircuit } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { ScoreRadar } from "@/components/score-radar";
import { Link } from "wouter";

export default function ResultsPage({ params }: { params: { id: string } }) {
  const { data: session, isLoading, error } = useGetSession(Number(params.id));

  if (isLoading) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (error || !session) {
    return (
      <div className="text-center py-20">
        <AlertCircle className="mx-auto h-12 w-12 text-destructive mb-4" />
        <h2 className="text-2xl font-bold">Session not found</h2>
        <Link href="/dashboard"><Button className="mt-4">Back to Dashboard</Button></Link>
      </div>
    );
  }

  // Provide mock feedback if none exists
  const feedback = session.feedback?.length ? session.feedback : [
    {
      id: 1,
      originalSentence: "I um think that we should like focus on the new market.",
      issue: "Filler words 'um' and 'like' disrupt flow.",
      correctedVersion: "I think we should focus on the new market.",
      naturalVersion: "I strongly believe we should pivot to the new market.",
      explanation: "Removing fillers immediately makes you sound more confident. The natural version uses stronger verbs.",
      severity: "medium" as const
    },
    {
      id: 2,
      originalSentence: "It is very good for us.",
      issue: "Weak vocabulary 'very good'.",
      correctedVersion: "It is highly beneficial for us.",
      naturalVersion: "This presents a lucrative opportunity for our team.",
      explanation: "Using precise adjectives elevates professional communication.",
      severity: "low" as const
    }
  ];

  const scores = {
    grammar: session.grammarScore || 85,
    fluency: session.fluencyScore || 70,
    vocabulary: session.vocabularyScore || 75,
    clarity: session.clarityScore || 88,
    confidence: session.confidenceScore || 80,
  };

  return (
    <PageTransition className="space-y-8 max-w-6xl mx-auto pb-10">
      <header className="flex flex-col md:flex-row justify-between items-start md:items-end gap-4">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <span className="px-3 py-1 rounded-full bg-primary/20 text-primary text-xs font-bold uppercase tracking-wider">
              {session.type}
            </span>
            <span className="text-muted-foreground text-sm">
              {new Date(session.createdAt).toLocaleDateString()}
            </span>
          </div>
          <h1 className="text-4xl font-display font-bold text-foreground">Session Analysis</h1>
        </div>
        <div className="flex gap-3">
          <Button variant="outline" className="glass-card">
            <Play className="h-4 w-4 mr-2" /> Play Recording
          </Button>
          <Link href="/practice">
            <Button>Practice Again</Button>
          </Link>
        </div>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="glass-card lg:col-span-1 border-border/40 bg-gradient-to-b from-card to-card/50">
          <CardHeader className="pb-2">
            <CardTitle className="text-center text-muted-foreground text-sm uppercase tracking-wider">Overall Score</CardTitle>
            <div className="text-center mt-2">
              <span className="text-6xl font-display font-extrabold text-foreground">
                {session.overallScore || 80}
              </span>
              <span className="text-xl text-muted-foreground">/100</span>
            </div>
          </CardHeader>
          <CardContent>
            <div className="mt-4">
              <ScoreRadar data={scores} />
            </div>
          </CardContent>
        </Card>

        <Card className="glass-card lg:col-span-2 border-border/40">
          <Tabs defaultValue="feedback" className="w-full">
            <CardHeader className="border-b border-border/40 pb-0 px-6">
              <TabsList className="bg-transparent border-b border-transparent w-full justify-start rounded-none p-0 h-auto gap-6">
                <TabsTrigger value="feedback" className="data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-primary rounded-none pb-4 px-0">
                  AI Corrections
                </TabsTrigger>
                <TabsTrigger value="transcript" className="data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-primary rounded-none pb-4 px-0">
                  Transcript
                </TabsTrigger>
                <TabsTrigger value="tips" className="data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-primary rounded-none pb-4 px-0">
                  Improvement Tips
                </TabsTrigger>
              </TabsList>
            </CardHeader>
            <CardContent className="p-6">
              <TabsContent value="feedback" className="mt-0 space-y-6">
                {feedback.map((item, idx) => (
                  <div key={idx} className="bg-muted/30 rounded-xl p-5 border border-border/40 relative overflow-hidden">
                    <div className={`absolute left-0 top-0 bottom-0 w-1 ${
                      item.severity === 'high' ? 'bg-destructive' : 
                      item.severity === 'medium' ? 'bg-yellow-500' : 'bg-blue-500'
                    }`} />
                    
                    <div className="mb-4">
                      <p className="text-sm text-muted-foreground mb-1">You said:</p>
                      <p className="text-lg text-foreground/80 font-medium line-through decoration-red-500/50 decoration-2">
                        "{item.originalSentence}"
                      </p>
                    </div>
                    
                    <div className="grid md:grid-cols-2 gap-4 mb-4">
                      <div className="bg-muted/70 rounded-lg p-4 border border-border/40">
                        <div className="flex items-center text-sm text-green-700 dark:text-green-400 mb-2 font-medium">
                          <CheckCircle2 className="h-4 w-4 mr-2" /> Grammatically Correct
                        </div>
                        <p className="text-foreground">"{item.correctedVersion}"</p>
                      </div>
                      <div className="bg-primary/10 rounded-lg p-4 border border-primary/20">
                        <div className="flex items-center text-sm text-primary mb-2 font-medium">
                          <Lightbulb className="h-4 w-4 mr-2" /> More Natural / Professional
                        </div>
                        <p className="text-foreground">"{item.naturalVersion}"</p>
                      </div>
                    </div>
                    
                    <div className="bg-muted/40 rounded-lg p-3 text-sm text-muted-foreground flex gap-3">
                      <BrainCircuit className="h-5 w-5 shrink-0 text-muted-foreground/70" />
                      <p><strong>Coach Note:</strong> {item.explanation}</p>
                    </div>
                  </div>
                ))}
              </TabsContent>
              
              <TabsContent value="transcript" className="mt-0">
                <div className="bg-muted/60 rounded-xl p-6 border border-border/40 font-mono text-sm leading-loose text-foreground h-[400px] overflow-y-auto">
                  {session.transcript || "I um think that we should like focus on the new market. It is very good for us. We can make a lot of money and um grow the team. The current approach is not working well."}
                </div>
              </TabsContent>

              <TabsContent value="tips" className="mt-0">
                <div className="space-y-4">
                  {(session.improvementTips || ["Pause before speaking instead of using filler words.", "Use stronger verbs like 'accelerate' or 'leverage'.", "Maintain consistent eye contact with the camera."]).map((tip, i) => (
                    <div key={i} className="flex gap-4 items-start bg-muted/40 p-4 rounded-xl border border-border/30">
                      <div className="h-8 w-8 rounded-full bg-primary/20 text-primary flex items-center justify-center font-bold shrink-0">
                        {i + 1}
                      </div>
                      <p className="text-foreground pt-1">{tip}</p>
                    </div>
                  ))}
                </div>
              </TabsContent>
            </CardContent>
          </Tabs>
        </Card>
      </div>
    </PageTransition>
  );
}
