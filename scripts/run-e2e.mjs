import { spawn } from 'node:child_process';
import { rm } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import { TEST_NOW } from '../e2e/clock.ts';

const repositoryRoot = resolve(fileURLToPath(new URL('..', import.meta.url)));
const apiUrl = 'http://127.0.0.1:8001/api/health';
const webUrl = 'http://127.0.0.1:5174';
const databasePath = `.cache/playwright-${process.pid}-${Date.now()}.sqlite`;
const databaseUrl = `sqlite:///${databasePath}`;
const backendEnv = {
  ...process.env,
  DATABASE_URL: databaseUrl,
  PILATES_DATABASE_URL: databaseUrl,
  PILATES_E2E_AUTH: '1',
  PILATES_TEST_NOW: TEST_NOW,
};
const serverProcesses = [];

function launch(command, args, options) {
  const child = spawn(command, args, { stdio: 'inherit', ...options });
  child.spawnError = undefined;
  child.on('error', (error) => {
    child.spawnError = error;
  });
  return child;
}

function delay(milliseconds) {
  return new Promise((resolveDelay) => setTimeout(resolveDelay, milliseconds));
}

async function waitForServer(child, url, label) {
  const deadline = Date.now() + 120_000;

  while (Date.now() < deadline) {
    if (child.spawnError) throw child.spawnError;
    if (child.exitCode !== null) {
      throw new Error(
        `${label} terminó antes de iniciar (código ${child.exitCode}).`,
      );
    }

    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch {
      // El servidor aún está iniciando.
    }

    await delay(250);
  }

  throw new Error(`${label} no estuvo disponible en ${url} en 120 segundos.`);
}

async function stop(child) {
  if (child.exitCode !== null || child.signalCode !== null) return;

  child.kill('SIGTERM');
  await Promise.race([
    new Promise((resolveExit) => child.once('exit', resolveExit)),
    delay(3000),
  ]);
  if (child.exitCode === null && child.signalCode === null) {
    child.kill('SIGKILL');
    await Promise.race([
      new Promise((resolveExit) => child.once('exit', resolveExit)),
      delay(1000),
    ]);
  }
}

async function run() {
  const prepare = launch(
    'uv',
    ['run', 'python', '-m', 'backend.app.seed', '--yes'],
    {
      cwd: repositoryRoot,
      env: backendEnv,
    },
  );
  const prepareResult = await new Promise((resolveExit, rejectExit) => {
    prepare.once('error', rejectExit);
    prepare.once('exit', (code, signal) => resolveExit({ code, signal }));
  });
  if (prepareResult.code !== 0) {
    throw new Error(
      `La preparación de datos E2E falló (${prepareResult.signal ?? prepareResult.code}).`,
    );
  }

  const accountSetup = launch(
    'uv',
    ['run', 'python', '-m', 'scripts.prepare_e2e_accounts'],
    { cwd: repositoryRoot, env: backendEnv },
  );
  const accountSetupResult = await new Promise((resolveExit, rejectExit) => {
    accountSetup.once('error', rejectExit);
    accountSetup.once('exit', (code, signal) => resolveExit({ code, signal }));
  });
  if (accountSetupResult.code !== 0) {
    throw new Error(
      `La preparación de identidades sintéticas falló (${accountSetupResult.signal ?? accountSetupResult.code}).`,
    );
  }

  const python =
    process.platform === 'win32'
      ? '.venv/Scripts/python.exe'
      : '.venv/bin/python';
  serverProcesses.push(
    launch(
      python,
      [
        '-m',
        'uvicorn',
        'backend.app.main:app',
        '--host',
        '127.0.0.1',
        '--port',
        '8001',
      ],
      {
        cwd: repositoryRoot,
        env: backendEnv,
      },
    ),
  );
  await waitForServer(serverProcesses[0], apiUrl, 'La API E2E');

  serverProcesses.push(
    launch(
      process.execPath,
      [
        '../node_modules/vite/bin/vite.js',
        'preview',
        '--configLoader',
        'runner',
        '--host',
        '127.0.0.1',
        '--port',
        '5174',
        '--strictPort',
      ],
      {
        cwd: join(repositoryRoot, 'frontend'),
        env: { ...process.env, PILATES_API_ORIGIN: 'http://127.0.0.1:8001' },
      },
    ),
  );
  await waitForServer(serverProcesses[1], webUrl, 'El frontend E2E');

  const playwright = launch(
    process.execPath,
    [
      join(repositoryRoot, 'node_modules', 'playwright', 'cli.js'),
      'test',
      ...process.argv.slice(2),
    ],
    { cwd: repositoryRoot, env: { ...process.env, PILATES_E2E_MANAGED: '1' } },
  );
  const result = await new Promise((resolveExit, rejectExit) => {
    playwright.once('error', rejectExit);
    playwright.once('exit', (code, signal) => resolveExit({ code, signal }));
  });

  if (result.code !== 0) {
    throw new Error(`Playwright falló (${result.signal ?? result.code}).`);
  }
}

try {
  await run();
} catch (error) {
  console.error(error instanceof Error ? error.message : error);
  process.exitCode = 1;
} finally {
  await Promise.all(serverProcesses.reverse().map(stop));
  await rm(databasePath, { force: true });
}
