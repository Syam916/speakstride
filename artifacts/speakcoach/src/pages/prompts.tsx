import { useGetPrompts } from "@workspace/api-client-react";
import { Link } from "wouter";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Loader2, Clock, Play } from "lucide-react";
import { PageTransition } from "@/components/page-transition";

export default function PromptsPage() {
  const { data: prompts, isLoading } = useGetPrompts();

  if (isLoading) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  // Fallback mock prompts if DB is empty
  const displayPrompts = prompts?.length ? prompts : [
    { id: 1, category: "Interview", title: "Tell me about a time you failed", description: "Explain a situation where things didn't go as planned and what you learned from it.", duration: 120 },
    { id: 2, category: "Professional", title: "Project Update Update", description: "Give a 1-minute status update on a current project to stakeholders.", duration: 60 },
    { id: 3, category: "Storytelling", title: "The hardest decision", description: "Tell a compelling story about the hardest professional decision you've had to make.", duration: 180 },
    { id: 4, category: "General", title: "Explain a complex topic", description: "Explain a complex technical concept to a non-technical audience.", duration: 120 },
  ];

  return (
    <PageTransition className="space-y-8 max-w-5xl mx-auto">
      <header>
        <h1 className="text-3xl font-display font-bold text-white mb-2">Select a Prompt</h1>
        <p className="text-muted-foreground">Choose a scenario to practice. Take a moment to prepare before you start recording.</p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {displayPrompts.map((prompt) => (
          <Card key={prompt.id} className="glass-card flex flex-col">
            <CardHeader>
              <div className="text-xs font-semibold text-primary uppercase tracking-wider mb-2">
                {prompt.category}
              </div>
              <CardTitle className="text-xl leading-tight">{prompt.title}</CardTitle>
              <CardDescription className="text-muted-foreground mt-2 line-clamp-2">
                {prompt.description}
              </CardDescription>
            </CardHeader>
            <CardContent className="mt-auto flex items-center justify-between pt-4">
              <div className="flex items-center text-sm text-muted-foreground">
                <Clock className="h-4 w-4 mr-2" />
                Target: {prompt.duration / 60} mins
              </div>
              <Link href={`/practice/record/${prompt.id}`}>
                <Button variant="secondary" className="rounded-full bg-white/10 hover:bg-white/20 text-white">
                  Select <Play className="ml-2 h-4 w-4" />
                </Button>
              </Link>
            </CardContent>
          </Card>
        ))}
      </div>
    </PageTransition>
  );
}
