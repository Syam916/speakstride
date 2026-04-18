import { Link } from "wouter";
import { Button } from "@/components/ui/button";
import { Mic, Activity, BrainCircuit, ChevronRight, Sun, Moon } from "lucide-react";
import { PageTransition } from "@/components/page-transition";
import { useTheme } from "@/hooks/use-theme";
import { motion } from "framer-motion";

const BG_WORDS = [
  { text: "Voices",      x: "8%",   y: "12%", size: "7rem",  dur: 22, delay: 0,   opacity: 0.04 },
  { text: "Consistency", x: "55%",  y: "6%",  size: "5rem",  dur: 28, delay: 3,   opacity: 0.035 },
  { text: "Discipline",  x: "72%",  y: "30%", size: "6rem",  dur: 25, delay: 6,   opacity: 0.04 },
  { text: "Voices",      x: "2%",   y: "60%", size: "4.5rem",dur: 32, delay: 1.5, opacity: 0.03 },
  { text: "Discipline",  x: "40%",  y: "75%", size: "5.5rem",dur: 20, delay: 9,   opacity: 0.035 },
  { text: "Consistency", x: "78%",  y: "68%", size: "4rem",  dur: 26, delay: 4,   opacity: 0.03 },
  { text: "Voices",      x: "25%",  y: "42%", size: "9rem",  dur: 35, delay: 12,  opacity: 0.025 },
  { text: "Discipline",  x: "60%",  y: "50%", size: "3.5rem",dur: 18, delay: 7,   opacity: 0.035 },
];

function FloatingWord({ word }: { word: typeof BG_WORDS[0] }) {
  return (
    <motion.span
      className="absolute select-none pointer-events-none font-extrabold uppercase tracking-widest text-foreground whitespace-nowrap"
      style={{ left: word.x, top: word.y, fontSize: word.size, opacity: word.opacity }}
      animate={{ y: ["0%", "-4%", "4%", "0%"], x: ["0%", "2%", "-2%", "0%"], rotate: [-1, 1, -0.5, 0.5, -1] }}
      transition={{ duration: word.dur, delay: word.delay, repeat: Infinity, ease: "easeInOut" }}
    >
      {word.text}
    </motion.span>
  );
}

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <PageTransition className="min-h-screen bg-background relative overflow-hidden flex flex-col">

      {/* Floating background words */}
      <div className="absolute inset-0 z-0 pointer-events-none overflow-hidden">
        {BG_WORDS.map((w, i) => <FloatingWord key={i} word={w} />)}
      </div>

      {/* Subtle tinted glow */}
      <div className="absolute inset-0 z-0 pointer-events-none">
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[700px] h-[400px] rounded-full bg-primary/5 blur-[100px]" />
      </div>

      {/* Nav */}
      <nav className="relative z-10 px-6 py-5 flex justify-between items-center max-w-7xl mx-auto w-full border-b border-border/60 bg-background/80 backdrop-blur-sm">
        <motion.div
          className="flex items-center gap-2"
          initial={{ opacity: 0, x: -16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.45 }}
        >
          <BrainCircuit className="h-7 w-7 text-primary" />
          <span className="font-display font-bold text-xl tracking-tight text-foreground">SpeakStride</span>
        </motion.div>

        <motion.div
          className="flex items-center gap-2"
          initial={{ opacity: 0, x: 16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.45 }}
        >
          {/* Theme toggle */}
          <button
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="h-9 w-9 flex items-center justify-center rounded-lg text-muted-foreground hover:text-foreground hover:bg-secondary transition-colors duration-150"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          <Link href="/auth">
            <Button variant="outline" className="rounded-lg px-5 text-sm border-border hover:bg-secondary hover:text-foreground transition-colors duration-150">
              Sign In
            </Button>
          </Link>
        </motion.div>
      </nav>

      {/* Hero */}
      <main className="flex-1 relative z-10 flex flex-col items-center justify-center px-4 text-center pb-24 pt-4">
        <motion.div
          className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary/8 border border-primary/15 text-primary text-xs font-semibold tracking-wide mb-8"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
        >
          <span className="flex h-1.5 w-1.5 rounded-full bg-primary animate-pulse" />
          AI-Powered Communication Coaching
        </motion.div>

        <motion.h1
          className="text-5xl md:text-7xl font-display font-extrabold tracking-tight max-w-4xl mb-6 leading-[1.08] text-foreground"
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.18 }}
        >
          Master Your{" "}
          <span className="text-gradient">Spoken Word</span>
        </motion.h1>

        <motion.p
          className="text-lg md:text-xl text-muted-foreground max-w-xl mb-10 leading-relaxed"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.3 }}
        >
          Practice speaking, get instant AI feedback on fluency and grammar, and track your progress over time.
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.42 }}
        >
          <Link href="/auth">
            <Button
              size="lg"
              className="rounded-lg px-8 text-base font-semibold bg-primary text-primary-foreground hover:bg-primary/90 shadow-sm hover:shadow-md transition-all duration-200 group"
            >
              Start Practicing Free
              <ChevronRight className="ml-1.5 h-4 w-4 group-hover:translate-x-0.5 transition-transform duration-150" />
            </Button>
          </Link>
        </motion.div>

        {/* Feature cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 mt-24 max-w-4xl w-full text-left">
          {[
            {
              icon: <Mic className="h-5 w-5 text-primary" />,
              title: "Daily Practice",
              desc: "Respond to curated prompts — interview prep, storytelling, professional scenarios.",
              delay: 0.54,
            },
            {
              icon: <BrainCircuit className="h-5 w-5 text-primary" />,
              title: "Instant AI Analysis",
              desc: "Sentence-by-sentence feedback on grammar, filler words, vocabulary, and clarity.",
              delay: 0.64,
            },
            {
              icon: <Activity className="h-5 w-5 text-primary" />,
              title: "Track Progress",
              desc: "Watch your confidence and fluency scores climb with beautiful visual analytics.",
              delay: 0.74,
            },
          ].map((card) => (
            <motion.div
              key={card.title}
              className="bg-card rounded-xl border border-border p-5 hover:border-primary/25 hover:shadow-md transition-all duration-200"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: card.delay }}
            >
              <div className="h-10 w-10 rounded-lg bg-primary/8 flex items-center justify-center mb-3">
                {card.icon}
              </div>
              <h3 className="text-base font-semibold mb-1.5 text-foreground">{card.title}</h3>
              <p className="text-sm text-muted-foreground leading-relaxed">{card.desc}</p>
            </motion.div>
          ))}
        </div>
      </main>
    </PageTransition>
  );
}
