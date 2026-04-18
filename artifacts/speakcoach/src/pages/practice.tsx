import { Link } from "wouter";
import { Card, CardContent } from "@/components/ui/card";
import { Mic, ListChecks, ArrowRight, UploadCloud, FileAudio } from "lucide-react";
import { PageTransition } from "@/components/page-transition";

export default function PracticeModePage() {
  return (
    <PageTransition className="max-w-4xl mx-auto pt-10">
      <div className="text-center mb-12">
        <h1 className="text-4xl font-display font-bold mb-4">Choose Your Practice Mode</h1>
        <p className="text-lg text-muted-foreground">Select how you want to train today.</p>
      </div>

      <div className="grid md:grid-cols-4 gap-6">
        <Link href="/practice/prompts">
          <Card className="glass-card h-full cursor-pointer group border-white/10 hover:border-primary/50 transition-all duration-300 hover:shadow-2xl hover:shadow-primary/20 hover:-translate-y-1">
            <CardContent className="p-8 flex flex-col items-center text-center h-full relative overflow-hidden">
              <div className="absolute top-0 right-0 p-6 opacity-0 group-hover:opacity-100 transition-opacity translate-x-4 group-hover:translate-x-0 duration-300">
                <ArrowRight className="h-6 w-6 text-primary" />
              </div>
              <div className="h-20 w-20 rounded-2xl bg-primary/10 flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
                <ListChecks className="h-10 w-10 text-primary" />
              </div>
              <h2 className="text-2xl font-bold text-white mb-3">Guided Practice</h2>
              <p className="text-muted-foreground">
                Respond to specific prompts tailored to interviews, storytelling, and professional settings. Best for targeted improvement.
              </p>
            </CardContent>
          </Card>
        </Link>

        <Link href="/practice/record/free">
          <Card className="glass-card h-full cursor-pointer group border-white/10 hover:border-accent/50 transition-all duration-300 hover:shadow-2xl hover:shadow-accent/20 hover:-translate-y-1">
            <CardContent className="p-8 flex flex-col items-center text-center h-full relative overflow-hidden">
              <div className="absolute top-0 right-0 p-6 opacity-0 group-hover:opacity-100 transition-opacity translate-x-4 group-hover:translate-x-0 duration-300">
                <ArrowRight className="h-6 w-6 text-accent" />
              </div>
              <div className="h-20 w-20 rounded-2xl bg-accent/10 flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
                <Mic className="h-10 w-10 text-accent" />
              </div>
              <h2 className="text-2xl font-bold text-white mb-3">Free Speaking</h2>
              <p className="text-muted-foreground">
                Record an open-ended presentation or speech. We'll analyze your natural speaking habits without constraints.
              </p>
            </CardContent>
          </Card>
        </Link>

        <Link href="/practice/upload">
          <Card className="glass-card h-full cursor-pointer group border-white/10 hover:border-blue-400/60 transition-all duration-300 hover:shadow-2xl hover:shadow-blue-400/20 hover:-translate-y-1">
            <CardContent className="p-8 flex flex-col items-center text-center h-full relative overflow-hidden">
              <div className="absolute top-0 right-0 p-6 opacity-0 group-hover:opacity-100 transition-opacity translate-x-4 group-hover:translate-x-0 duration-300">
                <ArrowRight className="h-6 w-6 text-blue-400" />
              </div>
              <div className="h-20 w-20 rounded-2xl bg-blue-500/10 flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
                <UploadCloud className="h-10 w-10 text-blue-400" />
              </div>
              <h2 className="text-2xl font-bold text-white mb-3">Upload Transcript</h2>
              <p className="text-muted-foreground">
                Import transcripts from past calls, interviews, or speeches in formats like TXT, PDF, DOCX, VTT, and more.
              </p>
            </CardContent>
          </Card>
        </Link>

        <Link href="/practice/upload-audio">
          <Card className="glass-card h-full cursor-pointer group border-white/10 hover:border-emerald-400/60 transition-all duration-300 hover:shadow-2xl hover:shadow-emerald-400/20 hover:-translate-y-1">
            <CardContent className="p-8 flex flex-col items-center text-center h-full relative overflow-hidden">
              <div className="absolute top-0 right-0 p-6 opacity-0 group-hover:opacity-100 transition-opacity translate-x-4 group-hover:translate-x-0 duration-300">
                <ArrowRight className="h-6 w-6 text-emerald-400" />
              </div>
              <div className="h-20 w-20 rounded-2xl bg-emerald-500/10 flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
                <FileAudio className="h-10 w-10 text-emerald-400" />
              </div>
              <h2 className="text-2xl font-bold text-white mb-3">Upload Audio</h2>
              <p className="text-muted-foreground">
                Upload recordings in formats like MP3, WAV, or M4A, and we&apos;ll transcribe and analyze your speaking performance.
              </p>
            </CardContent>
          </Card>
        </Link>
      </div>
    </PageTransition>
  );
}
