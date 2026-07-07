import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';
import { writeJsonAtomic } from '../../../../lib/atomicWrite';

export async function POST(request: Request) {
  try {
    const { module, issueId, newValue } = await request.json();
    const rootDir = path.join(process.cwd(), '..');
    const liveFile = path.join(rootDir, 'database', 'live', `${module}.live.json`);
    const logFile = path.join(rootDir, 'database', 'live', 'resolved-log.live.json');

    const state = JSON.parse(fs.readFileSync(liveFile, 'utf-8'));
    const issue = state.issues.find((i: any) => i.id === issueId);
    
    if (!issue) return NextResponse.json({ error: "Issue not found" }, { status: 404 });

    const metric = state.metrics[issue.metric];
    const dataType = metric.dataType || 'number';

    // Coerce the incoming value per the metric's declared dataType, so this
    // route works for any future metric shape (not just numeric KPIs).
    if (dataType === 'boolean') {
      metric.value = (newValue === true || newValue === 'true');
    } else if (dataType === 'string') {
      metric.value = String(newValue);
    } else {
      metric.value = parseFloat(newValue);
    }
    metric.lastModifiedBy = "MANUAL";

    // Check if back to healthy threshold. Only numeric metrics have a
    // meaningful critical-threshold comparison; boolean/string metrics are
    // treated as resolved as soon as a human sets them (there's no "good"
    // numeric band to compare against).
    let isResolved = false;
    if (dataType === 'number') {
      isResolved = metric.direction === 'higher_is_better'
        ? metric.value > metric.thresholds.critical
        : metric.value < metric.thresholds.critical;
    } else {
      isResolved = true;
    }

    if (isResolved) {
       issue.status = "RESOLVED";
       issue.resolutionMode = "MANUAL";
       metric.simState = "STABLE";
       metric.trendTarget = null;
       metric.trendRate = null;
       
       // Add to global resolved log
       if (!fs.existsSync(logFile)) fs.writeFileSync(logFile, JSON.stringify([]));
       const log = JSON.parse(fs.readFileSync(logFile, 'utf-8'));
       log.push({
         id: issue.id,
         module: module,
         metric: issue.metric,
         mode: "MANUAL",
         beforeValue: issue.currentValue,
         afterValue: metric.value,
         resolvedAt: new Date().toISOString()
       });
       writeJsonAtomic(logFile, log);
    } else {
       issue.currentValue = metric.value;
    }

    writeJsonAtomic(liveFile, state);
    return NextResponse.json({ success: true, state });
  } catch(error) {
    console.error(error);
    return NextResponse.json({ error: "Failed to manually resolve" }, { status: 500 });
  }
}