import { ApiError } from "./client";

export function aiErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "ai_unavailable") return "AI is unavailable right now.";
    if (err.code === "ai_daily_limit") return "Daily AI limit reached.";
    if (err.code === "ai_unparseable") return "Couldn't understand that — try rephrasing.";
  }
  return "Something went wrong with AI. Try again.";
}
