import { Router, type IRouter } from "express";
import { db, promptsTable } from "@workspace/db";
import { eq } from "drizzle-orm";

const router: IRouter = Router();

router.get("/", async (req, res) => {
  try {
    const { category } = req.query;
    let prompts;
    if (category && typeof category === "string") {
      prompts = await db.select().from(promptsTable).where(eq(promptsTable.category, category));
    } else {
      prompts = await db.select().from(promptsTable);
    }
    return res.json(prompts);
  } catch (err) {
    console.error(err);
    return res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
