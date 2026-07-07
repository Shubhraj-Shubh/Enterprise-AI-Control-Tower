import fs from 'fs';

// Writes to a temp file then renames into place, so a concurrent reader
// (e.g. the Python backend loading the same file mid-request) never sees
// a half-written file.
export function writeJsonAtomic(filePath: string, data: unknown) {
  const tmpPath = `${filePath}.tmp`;
  fs.writeFileSync(tmpPath, JSON.stringify(data, null, 2));
  fs.renameSync(tmpPath, filePath);
}
