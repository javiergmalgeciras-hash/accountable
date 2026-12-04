import { mkdirSync, mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { basename, dirname, join, relative, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const cacheRoot = join(repoRoot, '.cache');
const runDirectoryPrefix = 'pytest-run-';

let runDirectory;
let resolvedCacheRoot;

try {
  mkdirSync(cacheRoot, { recursive: true });
  resolvedCacheRoot = realpathSync(cacheRoot);
  runDirectory = mkdtempSync(join(resolvedCacheRoot, runDirectoryPrefix));
} catch (error) {
  console.error(
    `No se pudo preparar el directorio temporal de pytest: ${error.message}`,
  );
  process.exit(1);
}

const resolvedRunDirectory = realpathSync(runDirectory);
if (
  dirname(resolvedRunDirectory) !== resolvedCacheRoot ||
  !basename(resolvedRunDirectory).startsWith(runDirectoryPrefix)
) {
  console.error('El directorio temporal de pytest queda fuera de .cache.');
  process.exit(1);
}

const pytestTempDirectory = join(runDirectory, 'tmp');
const coverageFile = join(runDirectory, '.coverage');
const uvCommand = process.platform === 'win32' ? 'uv.exe' : 'uv';

console.log(
  `Directorio temporal aislado de pytest: ${relative(repoRoot, runDirectory)}`,
);

let exitCode = 1;

try {
  const result = spawnSync(
    uvCommand,
    [
      'run',
      'pytest',
      `--basetemp=${pytestTempDirectory}`,
      ...process.argv.slice(2),
    ],
    {
      cwd: repoRoot,
      env: { ...process.env, COVERAGE_FILE: coverageFile },
      stdio: 'inherit',
    },
  );

  if (result.error) {
    console.error(`No se pudo iniciar pytest con uv: ${result.error.message}`);
  } else if (result.signal) {
    console.error(`pytest termino por la senal ${result.signal}.`);
  } else {
    exitCode = result.status ?? 1;
  }
} catch (error) {
  console.error(`Fallo al ejecutar pytest: ${error.message}`);
} finally {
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
      `No se pudo limpiar el directorio temporal de pytest: ${error.message}`,
    );
  }
}

process.exitCode = exitCode;
