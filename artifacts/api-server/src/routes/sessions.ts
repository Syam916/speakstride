import { Router, type IRouter } from "express";
import { db, sessionsTable, feedbackTable, promptsTable, usersTable } from "@workspace/db";
import { eq, desc, count } from "drizzle-orm";

const router: IRouter = Router();

const AI_FEEDBACK_TEMPLATES = [
  {
    originalSentence: "I was went to the meeting yesterday.",
    issue: "Incorrect verb tense - double verb usage",
    correctedVersion: "I went to the meeting yesterday.",
    naturalVersion: "I attended the meeting yesterday.",
    explanation: "Use simple past tense 'went' instead of combining 'was' and 'went'. This is a common error when mixing 'was going' and 'went'.",
    severity: "high",
  },
  {
    originalSentence: "The project is very very important for us.",
    issue: "Word repetition - 'very' used twice",
    correctedVersion: "The project is very important for us.",
    naturalVersion: "The project is critically important for our team.",
    explanation: "Avoid repeating the same modifier. Using a stronger, more specific adjective creates more impact and sounds more professional.",
    severity: "low",
  },
  {
    originalSentence: "Um, so basically, uh, we need to, like, improve our communication.",
    issue: "Excessive filler words reducing clarity",
    correctedVersion: "We need to improve our communication.",
    naturalVersion: "Our team needs to prioritize clearer communication going forward.",
    explanation: "Filler words like 'um', 'uh', 'basically', and 'like' undermine credibility. Practice pausing instead of using fillers.",
    severity: "medium",
  },
  {
    originalSentence: "The customers they are not satisfied.",
    issue: "Subject duplication - pronoun echo",
    correctedVersion: "The customers are not satisfied.",
    naturalVersion: "Our customers are expressing dissatisfaction.",
    explanation: "When 'the customers' is the subject, you don't need 'they' again. This is a common grammar pattern interference from other languages.",
    severity: "medium",
  },
  {
    originalSentence: "I think maybe we could possibly consider doing it.",
    issue: "Over-hedging - too many uncertainty markers",
    correctedVersion: "We could consider doing it.",
    naturalVersion: "I recommend we consider this approach.",
    explanation: "Using multiple hedging words ('think', 'maybe', 'possibly') makes you sound unsure. Be direct and confident in professional communication.",
    severity: "medium",
  },
];

function generateAIScores(transcript: string): {
  grammar: number; fluency: number; vocabulary: number; clarity: number; confidence: number; overall: number;
} {
  const wordCount = transcript.split(/\s+/).length;
  const fillerWords = (transcript.match(/\b(um|uh|like|basically|you know|so|well)\b/gi) || []).length;
  const fillerRatio = fillerWords / Math.max(wordCount, 1);

  const grammar = Math.min(100, Math.max(50, 85 - (fillerRatio * 100)));
  const fluency = Math.min(100, Math.max(40, 80 - (fillerRatio * 150)));
  const vocabulary = Math.min(100, Math.max(55, 70 + Math.min(20, wordCount / 10)));
  const clarity = Math.min(100, Math.max(50, 78 - (fillerRatio * 80)));
  const confidence = Math.min(100, Math.max(45, 72 - (fillerRatio * 60)));
  const overall = (grammar + fluency + vocabulary + clarity + confidence) / 5;

  return {
    grammar: Math.round(grammar),
    fluency: Math.round(fluency),
    vocabulary: Math.round(vocabulary),
    clarity: Math.round(clarity),
    confidence: Math.round(confidence),
    overall: Math.round(overall),
  };
}

function selectFeedback(transcript: string, count: number) {
  const shuffled = [...AI_FEEDBACK_TEMPLATES].sort(() => Math.random() - 0.5);
  return shuffled.slice(0, Math.min(count, shuffled.length));
}

router.get("/", async (req, res) => {
  try {
    const userId = 1;
    const limit = Math.min(Number(req.query.limit) || 20, 100);
    const offset = Number(req.query.offset) || 0;

    const sessions = await db
      .select()
      .from(sessionsTable)
      .where(eq(sessionsTable.userId, userId))
      .orderBy(desc(sessionsTable.createdAt))
      .limit(limit)
      .offset(offset);

    const [{ value: total }] = await db
      .select({ value: count() })
      .from(sessionsTable)
      .where(eq(sessionsTable.userId, userId));

    return res.json({ sessions, total });
  } catch (err) {
    console.error(err);
    return res.status(500).json({ error: "Internal server error" });
  }
});

router.post("/", async (req, res) => {
  try {
    const userId = 1;
    const { promptId, type } = req.body;

    const [session] = await db
      .insert(sessionsTable)
      .values({ userId, promptId: promptId || null, type: type || "free", status: "pending" })
      .returning();

    return res.status(201).json(session);
  } catch (err) {
    console.error(err);
    return res.status(500).json({ error: "Internal server error" });
  }
});

router.get("/:sessionId", async (req, res) => {
  try {
    const userId = 1;
    const sessionId = Number(req.params.sessionId);

    const [session] = await db
      .select()
      .from(sessionsTable)
      .where(eq(sessionsTable.id, sessionId));

    if (!session || session.userId !== userId) {
      return res.status(404).json({ error: "Session not found" });
    }

    const feedback = await db
      .select()
      .from(feedbackTable)
      .where(eq(feedbackTable.sessionId, sessionId));

    let promptTitle: string | null = null;
    if (session.promptId) {
      const [prompt] = await db.select().from(promptsTable).where(eq(promptsTable.id, session.promptId));
      promptTitle = prompt?.title || null;
    }

    const tips = session.improvementTips ? JSON.parse(session.improvementTips) : [];

    return res.json({
      ...session,
      feedback,
      promptTitle,
      improvementTips: tips,
    });
  } catch (err) {
    console.error(err);
    return res.status(500).json({ error: "Internal server error" });
  }
});

router.post("/:sessionId/transcript", async (req, res) => {
  try {
    const userId = 1;
    const sessionId = Number(req.params.sessionId);
    const { transcript, durationSeconds } = req.body;

    const [session] = await db
      .select()
      .from(sessionsTable)
      .where(eq(sessionsTable.id, sessionId));

    if (!session || session.userId !== userId) {
      return res.status(404).json({ error: "Session not found" });
    }

    const scores = generateAIScores(transcript);
    const feedbackItems = selectFeedback(transcript, 3 + Math.floor(Math.random() * 2));

    const improvementTips = [
      "Practice pausing instead of using filler words",
      "Vary your sentence length to keep listeners engaged",
      "Use more specific vocabulary to sound more professional",
      "Speak at a consistent pace throughout your presentation",
    ].slice(0, 2 + Math.floor(Math.random() * 2));

    const [updated] = await db
      .update(sessionsTable)
      .set({
        transcript,
        durationSeconds,
        status: "completed",
        overallScore: scores.overall,
        grammarScore: scores.grammar,
        fluencyScore: scores.fluency,
        vocabularyScore: scores.vocabulary,
        clarityScore: scores.clarity,
        confidenceScore: scores.confidence,
        improvementTips: JSON.stringify(improvementTips),
      })
      .where(eq(sessionsTable.id, sessionId))
      .returning();

    await db.insert(feedbackTable).values(
      feedbackItems.map((f) => ({ sessionId, ...f }))
    );

    await db
      .update(usersTable)
      .set({
        totalSessions: session.userId,
      })
      .where(eq(usersTable.id, userId));

    const feedback = await db
      .select()
      .from(feedbackTable)
      .where(eq(feedbackTable.sessionId, sessionId));

    let promptTitle: string | null = null;
    if (updated.promptId) {
      const [prompt] = await db.select().from(promptsTable).where(eq(promptsTable.id, updated.promptId));
      promptTitle = prompt?.title || null;
    }

    return res.json({
      ...updated,
      feedback,
      promptTitle,
      improvementTips,
    });
  } catch (err) {
    console.error(err);
    return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
