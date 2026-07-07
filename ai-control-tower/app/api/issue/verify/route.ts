import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import { writeJsonAtomic } from '../../../../lib/atomicWrite';

export async function POST(req: Request) {
  try {
    const { module, issueId, decision } = await req.json();
    // For app/api/issue/verify/route.ts
    const rootDir = process.cwd();
    const liveFile = path.join(rootDir, '..', 'database', 'live', `${module}.live.json`);
    const logFile = path.join(rootDir, '..', 'database', 'live', 'resolved-log.live.json');
    const state = JSON.parse(fs.readFileSync(liveFile, 'utf-8'));
    const issue = state.issues.find((i: any) => i.id === issueId);

    if (!issue) return NextResponse.json({ error: "Issue not found" }, { status: 404 });

    if (decision === 'CONFIRMED') {
      issue.status = 'RESOLVED';
      issue.verification.status = 'CONFIRMED';
      issue.verification.confirmedAt = new Date().toISOString();

      // Append to global resolved log
      const logs = fs.existsSync(logFile) ? JSON.parse(fs.readFileSync(logFile, 'utf-8')) : [];
      logs.push({
        id: issue.id,
        module,
        metric: issue.metric,
        mode: "AGENT_VERIFIED",
        beforeValue: issue.currentValue,
        afterValue: state.metrics[issue.metric].value,
        resolvedAt: new Date().toISOString(),
        note: "Human confirmed physical action completed"
      });
      writeJsonAtomic(logFile, logs);
    } else {
      issue.status = 'OPEN';
      issue.verification.status = 'REJECTED';
      issue.agentNote = "Human rejected physical completion — re-flagged for another attempt";
    }

    writeJsonAtomic(liveFile, state);
    return NextResponse.json({ success: true, status: issue.status });
  } catch (error: any) {
    return NextResponse.json({ error: error.message }, { status: 500 });
  }
}