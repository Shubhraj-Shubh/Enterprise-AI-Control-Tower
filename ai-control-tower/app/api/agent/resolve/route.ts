import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const { module, issueId, mode, planText } = body;

    // --- FILE READING ---
    const rootDir = process.cwd();
    // 🔥 FIX: Added '..' to step out of the 'ai-control-tower' folder
    const liveFile = path.join(rootDir, '..', 'database', 'live', `${module}.live.json`);
    
    const state = JSON.parse(fs.readFileSync(liveFile, 'utf-8'));
    const issue = state.issues.find((i: any) => i.id === issueId);
    
    if (!issue) return NextResponse.json({ error: "Issue not found" }, { status: 404 });

    // --- PROPOSE MODE ---
    if (mode === 'PROPOSE') {
      const pyRes = await fetch('http://127.0.0.1:8000/agent/propose', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ module, issue })
      });
      if (!pyRes.ok) {
        const detail = await safeErrorDetail(pyRes);
        return NextResponse.json({ error: `Propose failed: ${detail}` }, { status: 502 });
      }
      return NextResponse.json(await pyRes.json());
    }

    // --- EXECUTE MODE (one step per call — repeated by the frontend until terminal) ---
    if (mode === 'EXECUTE') {
      const { selectedScenario, selectedScenarioId } = body;
      const pyRes = await fetch('http://127.0.0.1:8000/agent/execute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ module, issue, planText, selectedScenario, selectedScenarioId })
      });
      if (!pyRes.ok) {
        const detail = await safeErrorDetail(pyRes);
        return NextResponse.json({ error: `Execute step failed: ${detail}` }, { status: 502 });
      }
      return NextResponse.json(await pyRes.json());
    }

    return NextResponse.json({ error: `Unknown mode: ${mode}` }, { status: 400 });
  } catch (error: any) {
    console.error("API Error:", error);
    // Covers network-level failures too (e.g. the Python backend isn't running).
    const message = error?.cause?.code === 'ECONNREFUSED'
      ? "Cannot reach the agent backend (is FastAPI running on port 8000?)"
      : (error.message || "Unknown error contacting the agent backend");
    return NextResponse.json({ error: message }, { status: 500 });
  }
}

async function safeErrorDetail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    return body.detail || body.error || `HTTP ${res.status}`;
  } catch {
    return `HTTP ${res.status}`;
  }
}