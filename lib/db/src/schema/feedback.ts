import { pgTable, serial, integer, text } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod/v4";
import { sessionsTable } from "./sessions";

export const feedbackTable = pgTable("feedback", {
  id: serial("id").primaryKey(),
  sessionId: integer("session_id").notNull().references(() => sessionsTable.id),
  originalSentence: text("original_sentence").notNull(),
  issue: text("issue").notNull(),
  correctedVersion: text("corrected_version").notNull(),
  naturalVersion: text("natural_version").notNull(),
  explanation: text("explanation").notNull(),
  severity: text("severity").notNull().default("medium"),
});

export const insertFeedbackSchema = createInsertSchema(feedbackTable).omit({ id: true });
export type InsertFeedback = z.infer<typeof insertFeedbackSchema>;
export type Feedback = typeof feedbackTable.$inferSelect;
