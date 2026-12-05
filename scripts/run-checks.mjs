import { spawnSync } from 'node:child_process';
import { join } from 'node:path';
import process from 'node:process';

const npmCli = process.env.npm_execpath;
if (!npmCli) {
  console.error('No se encontró npm_execpath. Ejecuta este script mediante `npm run check`.');
  process.exit(1);
}

process.env.UV_CACHE_DIR ||= join(process.cwd(), '.cache', 'uv-task');

const quick = process.argv.includes('--quick');
const checks = [
  ['Prettier (frontend)', ['run', 'format:check']],
  ['ESLint (frontend)', ['run', 'lint:frontend']],
  ['ruff format (backend)', ['run', 'format:check:backend']],
  ['ruff check (backend)', ['run', 'lint:backend']],
  ['TypeScript (frontend)', ['run', 'typecheck:frontend']],
  ['ty (backend)', ['run', 'typecheck:backend']],
  ['gitleaks (working tree)', ['run', 'secrets:check:dir']],
  ['gitleaks (Git history)', ['run', 'secrets:check:git']],
  ['Pruebas de hooks de Codex', ['run', 'test:hooks']],
  ['Pruebas unitarias y end-to-end', ['test', ...(quick ? ['--', '--quick'] : [])]],
];

let failures = 0;

for (const [label, args] of checks) {
  const displayLabel =
    quick && label === 'Pruebas unitarias y end-to-end' ? `${label} (sin E2E)` : label;
  console.log(`\n=== ${displayLabel} ===`);

  const result = spawnSync(process.execPath, [npmCli, ...args], {
    stdio: 'inherit',
    env: process.env,
  });

  if (result.error) {
    console.error(`${label}: no se pudo iniciar: ${result.error.message}`);
    failures += 1;
  } else if (result.status !== 0) {
    const reason = result.signal ? `señal ${result.signal}` : `código ${result.status}`;
    console.error(`${label}: falló (${reason}).`);
    failures += 1;
  } else {
    console.log(`${label}: correcto.`);
  }
}

if (failures > 0) {
  console.error(`\nResultado: ${failures} de ${checks.length} comprobaciones fallaron.`);
  process.exitCode = 1;
} else {
  console.log(`\nResultado: las ${checks.length} comprobaciones pasaron.`);
}
