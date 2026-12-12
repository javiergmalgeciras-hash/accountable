import { spawnSync } from 'node:child_process';
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  realpathSync,
  rmSync,
} from 'node:fs';
import { basename, dirname, join, relative, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const repositoryRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const cacheRoot = join(repositoryRoot, '.cache');
const runDirectoryPrefix = 'vitest-run-';
const frontendRoot = join(repositoryRoot, 'frontend');
const vitestCandidates = [
  join(frontendRoot, 'node_modules', 'vitest', 'vitest.mjs'),
  join(repositoryRoot, 'node_modules', 'vitest', 'vitest.mjs'),
];
const vitestCli = vitestCandidates.find((candidate) => existsSync(candidate));

if (!vitestCli) {
  console.error('No se encontró el ejecutable local de Vitest.');
  process.exit(1);
}

let runDirectory;
let resolvedCacheRoot;

try {
  mkdirSync(cacheRoot, { recursive: true });
  resolvedCacheRoot = realpathSync(cacheRoot);
  runDirectory = mkdtempSync(join(resolvedCacheRoot, runDirectoryPrefix));
} catch (error) {
  console.error(
    `No se pudo preparar la cobertura aislada de Vitest: ${error.message}`,
  );
  process.exit(1);
}

const resolvedRunDirectory = realpathSync(runDirectory);
if (
  dirname(resolvedRunDirectory) !== resolvedCacheRoot ||
  !basename(resolvedRunDirectory).startsWith(runDirectoryPrefix)
) {
  console.error('El directorio de cobertura de Vitest queda fuera de .cache.');
  process.exit(1);
}

console.log(
  `Directorio temporal aislado de Vitest: ${relative(repositoryRoot, runDirectory)}`,
);

let exitCode = 1;

try {
  const result = spawnSync(
    process.execPath,
    [
      vitestCli,
      'run',
      '--coverage',
      '--configLoader',
      'runner',
      ...process.argv.slice(2),
      `--coverage.reportsDirectory=${runDirectory}`,
    ],
    {
      cwd: frontendRoot,
      env: process.env,
      stdio: 'inherit',
    },
  );

  if (result.error) {
    console.error(`No se pudo iniciar Vitest: ${result.error.message}`);
  } else if (result.signal) {
    console.error(`Vitest terminó por la señal ${result.signal}.`);
  } else {
    exitCode = result.status ?? 1;
  }
} catch (error) {
  console.error(`Falló Vitest: ${error.message}`);
} finally {
  if (existsSync(runDirectory)) {
    try {
      const cleanupPath = realpathSync(runDirectory);
      if (
        dirname(cleanupPath) !== resolvedCacheRoot ||
        !basename(cleanupPath).startsWith(runDirectoryPrefix)
      ) {
        throw new Error('El destino de limpieza queda fuera de .cache.');
      }
      rmSync(cleanupPath, { recursive: true, force: true });
    } catch (error) {
      console.warn(
        `No se pudo limpiar el directorio temporal de Vitest: ${error.message}`,
      );
    }
  }
}

process.exitCode = exitCode;
