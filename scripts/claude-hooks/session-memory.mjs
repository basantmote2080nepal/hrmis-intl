#!/usr/bin/env node
/**
 * Session persistence (modeled on ECC hooks/memory-persistence, self-contained).
 *   --load  (SessionStart): print saved session notes to stdout → injected as context
 *   --save  (Stop):         append a session marker so the next session knows where work stopped
 * Notes live in .claude/memory/session-notes.md (gitignored, machine-local).
 * Never blocks: all failures exit 0.
 */
import { readFileSync, writeFileSync, mkdirSync, existsSync, appendFileSync } from 'node:fs';
import path from 'node:path';

const repoRoot = path.resolve(import.meta.dirname, '..', '..');
const memDir = path.join(repoRoot, '.claude', 'memory');
const notesFile = path.join(memDir, 'session-notes.md');
const mode = process.argv[2];

try {
  if (mode === '--load') {
    if (existsSync(notesFile)) {
      const text = readFileSync(notesFile, 'utf8').trim();
      if (text) {
        console.log('## Previous session notes (.claude/memory/session-notes.md)\n');
        // keep the injection bounded — last ~60 lines
        console.log(text.split('\n').slice(-60).join('\n'));
      }
    }
  } else if (mode === '--save') {
    mkdirSync(memDir, { recursive: true });
    if (!existsSync(notesFile)) writeFileSync(notesFile, '# Session notes\n\n');
    appendFileSync(
      notesFile,
      `\n---\nSession ended: ${new Date().toISOString()}\n(To leave notes for the next session, edit this file before closing.)\n`
    );
  }
} catch (err) {
  console.error(`[session-memory] ${err.message}`);
}
process.exit(0);
