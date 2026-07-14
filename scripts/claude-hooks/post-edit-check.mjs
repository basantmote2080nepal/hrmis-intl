#!/usr/bin/env node
/**
 * PostToolUse hook (Edit|Write): auto-fix + verify the edited file.
 *   .py        → ruff check --fix && ruff format
 *   .ts/.tsx   → eslint --fix (only when the owning app has an eslint config)
 * Exit codes: 0 = clean/skipped, 2 = unfixable problems (fed back to the agent).
 * Convention (from ECC): never block on infrastructure errors — exit 0.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';

function readStdin() {
  try {
    return readFileSync(0, 'utf8');
  } catch {
    return '';
  }
}

let input;
try {
  input = JSON.parse(readStdin());
} catch {
  process.exit(0); // parse errors never block
}

const filePath =
  input?.tool_input?.file_path ?? input?.tool_response?.filePath ?? '';
if (!filePath || !existsSync(filePath)) process.exit(0);

const repoRoot = path.resolve(import.meta.dirname, '..', '..');
const rel = path.relative(repoRoot, filePath);
if (rel.startsWith('..')) process.exit(0); // outside repo
if (rel.includes(`generated${path.sep}`)) process.exit(0); // never lint generated contracts

const ext = path.extname(filePath);

function run(cmd, args, cwd) {
  try {
    execFileSync(cmd, args, { cwd, stdio: ['ignore', 'pipe', 'pipe'], shell: process.platform === 'win32' });
    return null;
  } catch (err) {
    return `${err.stdout ?? ''}${err.stderr ?? ''}`.trim() || String(err.message);
  }
}

if (ext === '.py') {
  const apiDir = path.join(repoRoot, 'apps', 'api');
  // uv may not be on the hook environment's PATH — fall back to the project
  // venv's ruff; if neither resolves, that's infrastructure → exit 0.
  const isWin = process.platform === 'win32';
  const venvRuff = path.join(apiDir, '.venv', isWin ? 'Scripts' : 'bin', isWin ? 'ruff.exe' : 'ruff');
  const [ruffCmd, ruffPrefix] =
    run('uv', ['--version'], apiDir) === null
      ? ['uv', ['run', 'ruff']]
      : existsSync(venvRuff)
        ? [venvRuff, []]
        : [null, []];
  if (!ruffCmd) process.exit(0);
  run(ruffCmd, [...ruffPrefix, 'check', '--fix', filePath], apiDir);
  run(ruffCmd, [...ruffPrefix, 'format', filePath], apiDir);
  const remaining = run(ruffCmd, [...ruffPrefix, 'check', filePath], apiDir);
  if (remaining) {
    console.error(`[post-edit-check] ruff issues remain:\n${remaining}`);
    process.exit(2);
  }
} else if (ext === '.ts' || ext === '.tsx') {
  // find owning workspace (apps/web, apps/mobile, packages/contracts)
  const seg = rel.split(path.sep);
  const wsDir =
    seg[0] === 'apps' || seg[0] === 'packages'
      ? path.join(repoRoot, seg[0], seg[1] ?? '')
      : null;
  if (wsDir && existsSync(path.join(wsDir, 'eslint.config.js'))) {
    run('pnpm', ['exec', 'eslint', '--fix', filePath], wsDir);
    const remaining = run('pnpm', ['exec', 'eslint', filePath], wsDir);
    if (remaining) {
      console.error(`[post-edit-check] eslint issues remain:\n${remaining}`);
      process.exit(2);
    }
  }
}

process.exit(0);
