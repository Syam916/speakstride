import { Router, type IRouter } from "express";
import healthRouter from "./health";
import authRouter from "./auth";
import usersRouter from "./users";
import promptsRouter from "./prompts";
import sessionsRouter from "./sessions";
import analyticsRouter from "./analytics";

const router: IRouter = Router();

router.use(healthRouter);
router.use("/auth", authRouter);
router.use("/users", usersRouter);
router.use("/prompts", promptsRouter);
router.use("/sessions", sessionsRouter);
router.use("/analytics", analyticsRouter);

export default router;
