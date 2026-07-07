import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';

export async function POST() {
  try {
    // Process.cwd() ai-control-tower me hoga, isliye '..' karke root me jayenge
    const rootDir = path.join(process.cwd(), '..'); 
    const masterDir = path.join(rootDir, 'database', 'master');
    const liveDir = path.join(rootDir, 'database', 'live');

    if (!fs.existsSync(liveDir)) fs.mkdirSync(liveDir, { recursive: true });

    const files = [
      'inventory.master.json',
      'logistics.master.json',
      'procurement.master.json',
      'supply-chain.master.json',
      'warehouse-ops.master.json',
      'resolved-log.master.json',
    ];
    
    for (const file of files) {
      const masterFile = path.join(masterDir, file);
      // Copy karte waqt .master ko .live se replace kar denge
      const liveFile = path.join(liveDir, file.replace('.master.json', '.live.json'));

      if (fs.existsSync(masterFile)) {
        fs.copyFileSync(masterFile, liveFile);
      }
    }

    return NextResponse.json({ success: true, message: "Database reset to master." });
  } catch (error) {
    console.error(error);
    return NextResponse.json({ success: false, error: "Failed to reset database." }, { status: 500 });
  }
}