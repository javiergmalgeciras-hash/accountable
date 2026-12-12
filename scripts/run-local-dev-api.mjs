import { spawn } from 'node:child_process';
import { resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const repositoryRoot = resolve(fileURLToPath(new URL('..', import.meta.url)));
const apiEnvironment = { ...process.env, PILATES_LOCAL_AUTH: '1' };

// Keep local development independent from E2E mode and external credentials.
for (const name of [
  'PILATES_E2E_AUTH',
  'SUPABASE_URL',
  'SUPABASE_PUBLISHABLE_KEY',
  'SUPABASE_SECRET_KEY',
  'MIGRATION_DATABASE_URL',
]) {
  delete apiEnvironment[name];
}

const api = spawn(
  'uv',
  [
    'run',
    'uvicorn',
    'backend.app.main:app',
    '--reload',
    '--host',
    '127.0.0.1',
    '--port',
    '8000',
  ],
  {
    cwd: repositoryRoot,
    env: apiEnvironment,
    stdio: 'inherit',
  },
);

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => api.kill(signal));
}

api.on('error', (error) => {
  process.stderr.write(`No se pudo iniciar la API local: ${error.message}\n`);
  process.exitCode = 1;
});

api.on('exit', (code, signal) => {
  process.exitCode = code ?? (signal ? 1 : 0);
});
