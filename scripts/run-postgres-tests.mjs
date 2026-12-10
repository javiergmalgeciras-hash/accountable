import { spawnSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const urlValue = process.env.PILATES_TEST_POSTGRES_URL;

if (!urlValue) {
  console.error(
    'Define PILATES_TEST_POSTGRES_URL para la base PostgreSQL desechable pilates_test.',
  );
  process.exit(2);
}

let databaseUrl;
try {
  databaseUrl = new URL(urlValue);
} catch {
  console.error('PILATES_TEST_POSTGRES_URL no es una URL válida.');
  process.exit(2);
}

const loopbackHosts = new Set(['localhost', '127.0.0.1', '[::1]', '::1']);
if (
  databaseUrl.protocol !== 'postgresql+psycopg:' ||
  !loopbackHosts.has(databaseUrl.hostname) ||
  decodeURIComponent(databaseUrl.pathname.slice(1)) !== 'pilates_test'
) {
  console.error(
    'La prueba PostgreSQL solo admite postgresql+psycopg en loopback y la base pilates_test.',
  );
  process.exit(2);
}

const env = { ...process.env };
for (const key of [
  'DATABASE_URL',
  'MIGRATION_DATABASE_URL',
  'PILATES_DATABASE_URL',
]) {
  delete env[key];
}
for (const key of Object.keys(env)) {
  if (key.startsWith('SUPABASE_')) delete env[key];
}
env.PILATES_TEST_POSTGRES_URL = urlValue;

const uvCommand = process.platform === 'win32' ? 'uv.exe' : 'uv';
const result = spawnSync(
  uvCommand,
  [
    'run',
    '--locked',
    '--no-sync',
    'pytest',
    '-o',
    'addopts=',
    '-p',
    'no:cacheprovider',
    '-q',
    'backend/tests/test_postgres_support.py',
    'backend/tests/test_postgres_integration.py',
    'backend/tests/test_privileged_function_security_postgres.py',
    'backend/tests/test_startup_migrations.py',
    'backend/tests/test_student_account_status_postgres.py',
  ],
  { cwd: repoRoot, env, stdio: 'inherit' },
);

if (result.error) {
  console.error(`No se pudo iniciar pytest con uv: ${result.error.message}`);
  process.exitCode = 1;
} else if (result.signal) {
  console.error(`pytest terminó por la señal ${result.signal}.`);
  process.exitCode = 1;
} else {
  process.exitCode = result.status ?? 1;
}
