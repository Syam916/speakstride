import { pgTable, serial, integer, text, real, timestamp } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod/v4";
import { usersTable } from "./users";
import { promptsTable } from "./prompts";

export const sessionsTable = pgTable("sessions", {
  id: serial("id").primaryKey(),
  userId: integer("user_id").notNull().references(() => usersTable.id),
  promptId: integer("prompt_id").references(() => promptsTable.id),
  type: text("type").notNull().default("free"),
  status: text("status").notNull().default("pending"),
  transcript: text("transcript"),
  durationSeconds: integer("duration_seconds"),
  overallScore: real("overall_score"),
  grammarScore: real("grammar_score"),
  fluencyScore: real("fluency_score"),
  vocabularyScore: real("vocabulary_score"),
  clarityScore: real("clarity_score"),
  confidenceScore: real("confidence_score"),
  improvementTips: text("improvement_tips"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
});

export const insertSessionSchema = createInsertSchema(sessionsTable).omit({ id: true, createdAt: true });
export type InsertSession = z.infer<typeof insertSessionSchema>;
export type Session = typeof sessionsTable.$inferSelect;
