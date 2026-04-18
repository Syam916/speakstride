import { Router, type IRouter } from "express";
import { db, sessionsTable, usersTable } from "@workspace/db";
import { eq, desc, avg, and, gte } from "drizzle-orm";

const router: IRouter = Router();

router.get("/overview", async (req, res) => {
  try {
    const userId = 1;

    const [user] = await db.select().from(usersTable).where(eq(usersTable.id, userId));

    const completedSessions = await db
      .select()
      .from(sessionsTable)
      .where(and(eq(sessionsTable.userId, userId), eq(sessionsTable.status, "completed")))
      .orderBy(desc(sessionsTable.createdAt));

    const totalSessions = completedSessions.length;

    const avgScore = totalSessions > 0
      ? completedSessions.reduce((s, c) => s + (c.overallScore || 0), 0) / totalSessions
      : 0;

    const recentSessions = completedSessions.slice(0, 5);
    const olderSessions = completedSessions.slice(5, 10);

    const recentAvg = recentSessions.length > 0
      ? recentSessions.reduce((s, c) => s + (c.overallScore || 0), 0) / recentSessions.length
      : 0;
    const olderAvg = olderSessions.length > 0
      ? olderSessions.reduce((s, c) => s + (c.overallScore || 0), 0) / olderSessions.length
      : recentAvg;

    const weeklyImprovement = recentAvg - olderAvg;

    const recent = recentSessions[0] || null;
    const recentScores = {
      grammar: recent?.grammarScore || 70,
      fluency: recent?.fluencyScore || 68,
      vocabulary: recent?.vocabularyScore || 72,
      clarity: recent?.clarityScore || 71,
      confidence: recent?.confidenceScore || 65,
    };

    return res.json({
      totalSessions,
      practiceStreak: user?.practiceStreak || 0,
      averageScore: Math.round(avgScore * 10) / 10,
      weeklyImprovement: Math.round(weeklyImprovement * 10) / 10,
      fillerWordReduction: 12,
      vocabularyGrowth: 8,
      recentScores,
    });
  } catch (err) {
    console.error(err);
    return res.status(500).json({ error: "Internal server error" });
  }
});

router.get("/trends", async (req, res) => {
  try {
    const userId = 1;
    const days = Number(req.query.days) || 30;

    const cutoff = new Date();
    cutoff.setDate(cutoff.getDate() - days);

    const sessions = await db
      .select()
      .from(sessionsTable)
      .where(and(
        eq(sessionsTable.userId, userId),
        eq(sessionsTable.status, "completed"),
        gte(sessionsTable.createdAt, cutoff)
      ))
      .orderBy(sessionsTable.createdAt);

    const trends = sessions.map((s) => ({
      date: s.createdAt.toISOString().split("T")[0],
      overallScore: s.overallScore || 0,
      grammarScore: s.grammarScore || 0,
      fluencyScore: s.fluencyScore || 0,
      vocabularyScore: s.vocabularyScore || 0,
      clarityScore: s.clarityScore || 0,
      confidenceScore: s.confidenceScore || 0,
    }));

    return res.json(trends);
  } catch (err) {
    console.error(err);
    return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
