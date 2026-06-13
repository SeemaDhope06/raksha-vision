import { NextResponse } from "next/server";
import { spawn } from "child_process";
import path from "path";

export async function GET() {
  try {
    const workspaceRoot = process.cwd();
    const scriptPath = path.join(workspaceRoot, "python", "start_stream.py");

    const child = spawn("pyw", ["-3.12", scriptPath], {
      cwd: workspaceRoot,
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    });
    child.unref();
    return NextResponse.json(
      { message: "Live stream started successfully" },
      { status: 200 }
    );
  } catch (error) {
    console.error("Error starting live stream:", error);
    return NextResponse.json(
      { error: "Failed to start live stream" },
      { status: 500 }
    );
  }
}
