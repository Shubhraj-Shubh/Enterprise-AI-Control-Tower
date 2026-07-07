// app/api/tick/route.ts
import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import { writeJsonAtomic } from '../../../lib/atomicWrite';

const ALLOWED_MODULES = new Set([
  'inventory',
  'logistics',
  'procurement',
  'supply-chain',
  'warehouse-ops',
]);

function isCritical(value: number, thresholds: any, direction: string) {
  if (direction === 'higher_is_better') return value <= thresholds.critical;
  return value >= thresholds.critical;
}

export async function POST(request: Request) {
  try {
    const body = await request.json().catch(() => ({}));
    const module = typeof body?.module === 'string' ? body.module : '';

    if (!module || !ALLOWED_MODULES.has(module)) {
      return NextResponse.json(
        { error: 'Valid module is required for /api/tick.' },
        { status: 400 }
      );
    }

    const rootDir = path.join(process.cwd(), '..');
    const liveFile = path.join(rootDir, 'database', 'live', `${module}.live.json`);
    const logFile = path.join(rootDir, 'database', 'live', 'resolved-log.live.json'); // LOG FILE PATH ADD KIYA

    if (!fs.existsSync(liveFile)) {
      return NextResponse.json({ error: "Live state not found. Reset first." }, { status: 404 });
    }

    const state = JSON.parse(fs.readFileSync(liveFile, 'utf-8'));
    let stateChanged = false;

    for (const [key, metric] of Object.entries<any>(state.metrics)) {
      if (metric.simState === 'STABLE') {
        const drift = (Math.random() * 0.4) - 0.2; 
        metric.value = parseFloat((metric.value + drift).toFixed(1));
        stateChanged = true;
      } 
      else if (metric.simState === 'TRENDING') {
        const gap = metric.trendTarget - metric.value;
        metric.value = parseFloat((metric.value + (gap * metric.trendRate)).toFixed(1));
        stateChanged = true;
      }

      const isCrit = isCritical(metric.value, metric.thresholds, metric.direction);
      const existingIssue = state.issues.find((i: any) => i.metric === key && i.status === 'OPEN');

      if (isCrit && !existingIssue) {
        state.issues.push({
          id: `iss_${Math.random().toString(36).substr(2, 6)}`,
          metric: key,
          status: "OPEN",
          severity: "CRITICAL",
          detectedAt: new Date().toISOString(),
          currentValue: metric.value,
          thresholdBreached: metric.thresholds.critical,
          resolutionMode: null,
          stagedPlan: null
        });
        stateChanged = true;
      } else if (existingIssue) {
        existingIssue.currentValue = metric.value;
        stateChanged = true;
      }
    }

    if (stateChanged) {
      writeJsonAtomic(liveFile, state);
    }

    //attaching history log for the module
    let history = [];
    if (fs.existsSync(logFile)) {
      const fullLog = JSON.parse(fs.readFileSync(logFile, 'utf-8'));
      history = fullLog.filter((log: any) => log.module === module);
    }
    state.resolvedHistory = history;
 

    return NextResponse.json(state);
  } catch (error) {
    console.error(error);
    return NextResponse.json({ error: "Tick simulation failed" }, { status: 500 });
  }
}