import { NextRequest, NextResponse } from "next/server";
import { GoogleGenerativeAI } from "@google/generative-ai";

const GEMINI_MODEL = process.env.GEMINI_MODEL || "gemini-2.5-flash-lite";
const GEMINI_API_KEY = process.env.GEMINI_API_KEY;

const RATE_LIMIT_WINDOW_MS = 60_000;
const MAX_REQUESTS_PER_WINDOW = 10;
const MIN_INTERVAL_MS = 2_000;
const requestLog = new Map<string, number[]>();

function getClientIp(req: NextRequest): string {
  return (
    req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
    req.headers.get("x-real-ip") ||
    "unknown"
  );
}

function isRateLimited(ip: string): boolean {
  const now = Date.now();
  const recent = (requestLog.get(ip) ?? []).filter(
    (t) => now - t < RATE_LIMIT_WINDOW_MS
  );

  if (
    recent.length > 0 &&
    now - recent[recent.length - 1] < MIN_INTERVAL_MS
  ) {
    return true;
  }

  if (recent.length >= MAX_REQUESTS_PER_WINDOW) {
    return true;
  }

  recent.push(now);
  requestLog.set(ip, recent);
  return false;
}
const SYSTEM_PROMPT = `
You are Raksha Vision Chat Bot, an AI assistant designed to help users with information related to Raksha Vision's services and products. Provide clear, concise, and accurate responses. Maintain a professional and helpful tone.
`;

async function generateWithRetry(model: any, prompt: string, retries = 3) {
  for (let i = 0; i < retries; i++) {
    try {
      return await model.generateContent(prompt);
    } catch (error: any) {
      if (error.status === 503 && i < retries - 1) {
        console.log("Retrying Gemini...");
        await new Promise((res) => setTimeout(res, 1500)); // wait 1.5 sec
      } else {
        throw error;
      }
    }
  }
}

export async function POST(req: NextRequest) {
  const { message, history = [] } = await req.json();

  if (isRateLimited(getClientIp(req))) {
    return NextResponse.json({
      reply:
        "Please wait a few seconds before sending another message. This helps stay within the Gemini API daily quota.",
      role: "bot",
    });
  }

  try {    if (!GEMINI_API_KEY) {
      return NextResponse.json({
        reply:
          "Chatbot is not configured. Add GEMINI_API_KEY in your .env file and restart the server.",
        role: "bot",
      });
    }

    const genAI = new GoogleGenerativeAI(GEMINI_API_KEY);
    const model = genAI.getGenerativeModel({ model: GEMINI_MODEL });

    const prompt = `${SYSTEM_PROMPT}

Conversation History:
${history.map((msg: any) => `${msg.role}: ${msg.content}`).join("\n")}

User: ${message}
AI:`;

    // 🔥 Use retry instead of direct call
    const result = await generateWithRetry(model, prompt);

    const reply = result.response.text();

    return NextResponse.json({
      reply,
      role: "bot",
    });
  } catch (error) {
    console.error("Gemini Error:", error);
    const isModelError = (error as any)?.status === 404;
    const isRateLimitError = (error as any)?.status === 429;

    return NextResponse.json({
      reply: isModelError
        ? "Gemini model is unavailable. Update GEMINI_MODEL in your environment to a supported model."
        : isRateLimitError
          ? "Gemini API daily quota is exceeded. Wait for the daily reset, enable billing in Google AI Studio, or switch GEMINI_MODEL to gemini-2.5-flash-lite in your .env file."          : "Sorry, server is busy right now. Please try again.",
      role: "bot",
    });
  }
}