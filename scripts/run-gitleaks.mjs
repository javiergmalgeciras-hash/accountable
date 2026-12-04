import { accessSync, constants, statSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const repoRoot = dirname(dirname(fileURLToPath(import.meta.url)));
const localBinaryName =
  process.platform === 'win32' ? 'gitleaks.exe' : 'gitleaks';
const localBinary = join(repoRoot, '.cache', 'tools', localBinaryName);
const pathBinary = process.platform === 'win32' ? 'gitleaks.exe' : 'gitleaks';

function isExecutable(filePath) {
  try {
    if (!statSync(filePath).isFile()) return false;
    if (process.platform !== 'win32') accessSync(filePath, constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

const executable = isExecutable(localBinary) ? localBinary : pathBinary;
const result = spawnSync(executable, process.argv.slice(2), {
  cwd: repoRoot,
  stdio: 'inherit',
});

if (result.error) {
  console.error(`No se pudo iniciar Gitleaks: ${result.error.message}`);
  process.exitCode = 1;
} else if (result.signal) {
  console.error(`Gitleaks terminó por la señal ${result.signal}.`);
  process.exitCode = 1;
} else {
  process.exitCode = result.status ?? 1;
}
