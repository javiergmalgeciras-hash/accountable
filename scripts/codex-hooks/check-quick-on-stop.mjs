import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

const maximumDiagnosticLength = 6000;
const timeoutMilliseconds = 15 * 60 * 1000;
const repositoryRoot = resolve(
  dirname(fileURLToPath(import.meta.url)),
  '../..',
);

if (stopHookWasAlreadyUsed()) {
  process.exit(0);
}

const isWindows = process.platform === 'win32';
const command = isWindows ? process.env.ComSpec || 'cmd.exe' : 'npm';
const args = isWindows
  ? ['/d', '/s', '/c', 'npm.cmd run check:quick']
  : ['run', 'check:quick'];
const result = spawnSync(command, args, {
  cwd: repositoryRoot,
  encoding: 'utf8',
  maxBuffer: 8 * 1024 * 1024,
  timeout: timeoutMilliseconds,
  windowsHide: true,
});

if (result.status === 0 && !result.error) {
  process.exit(0);
}

const commandOutput = [result.stdout, result.stderr, result.error?.message]
  .filter((part) => typeof part === 'string' && part.length > 0)
  .join('\n')
  .trim();
const status =
  result.status === null
    ? 'did not finish successfully'
    : `exited with status ${result.status}`;

process.stdout.write(
  `${JSON.stringify({
    decision: 'block',
    reason: [
      `npm run check:quick ${status}. Fix the reported failures, then stop again.`,
      commandOutput.slice(-maximumDiagnosticLength),
    ]
      .filter(Boolean)
      .join('\n\n'),
  })}\n`,
);

function stopHookWasAlreadyUsed() {
  try {
    const hookInput = JSON.parse(readFileSync(0, 'utf8'));
    return hookInput.stop_hook_active === true;
  } catch {
    return false;
  }
}
