import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import {
  chmodSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { delimiter, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const repositoryRoot = resolve(fileURLToPath(new URL('..', import.meta.url)));
const hookRoot = join(repositoryRoot, 'scripts', 'codex-hooks');
const scratchRoot = join(repositoryRoot, '.cache');
mkdirSync(scratchRoot, { recursive: true });
const scratchDirectory = mkdtempSync(join(scratchRoot, 'codex-hook-tests-'));

try {
  testEnvGuard();
  testStopHook();
  console.log('Codex hook tests passed.');
} finally {
  rmSync(scratchDirectory, { recursive: true, force: true });
}

function runHook(scriptName, input, env = process.env) {
  return spawnSync(process.execPath, [join(hookRoot, scriptName)], {
    cwd: repositoryRoot,
    encoding: 'utf8',
    env,
    input: JSON.stringify(input),
    timeout: 30_000,
    windowsHide: true,
  });
}

function parseHookOutput(result) {
  assert.equal(result.status, 0, result.stderr);
  return result.stdout.trim() ? JSON.parse(result.stdout) : undefined;
}

function assertDenied(toolName, command) {
  const result = runHook('block-env-edit.mjs', {
    tool_name: toolName,
    tool_input: { command },
  });
  const output = parseHookOutput(result);
  assert.equal(output?.hookSpecificOutput?.permissionDecision, 'deny');
  assert.match(output.hookSpecificOutput.permissionDecisionReason, /\.env/u);
}

function assertAllowed(toolName, command) {
  const result = runHook('block-env-edit.mjs', {
    tool_name: toolName,
    tool_input: { command },
  });
  assert.equal(parseHookOutput(result), undefined);
}

function testEnvGuard() {
  const blockedPatch = runHook('block-env-edit.mjs', {
    tool_name: 'apply_patch',
    tool_input: {
      command: '*** Begin Patch\n*** Update File: .env\n*** End Patch',
    },
  });
  assert.equal(
    parseHookOutput(blockedPatch)?.hookSpecificOutput?.permissionDecision,
    'deny',
  );

  const blockedNestedPatch = runHook('block-env-edit.mjs', {
    tool_name: 'apply_patch',
    tool_input: {
      command:
        '*** Begin Patch\n*** Add File: config/local/.env\n*** End Patch',
    },
  });
  assert.equal(
    parseHookOutput(blockedNestedPatch)?.hookSpecificOutput?.permissionDecision,
    'deny',
  );

  assertDenied('Bash', 'Set-Content -Path ".env" -Value "placeholder"');
  assertDenied('Bash', 'Get-Content -LiteralPath ".env"');
  assertDenied('Bash', "Get-Content -Path '[.]env'");
  assertDenied('Bash', "Get-Content ('.' + 'env')");
  assertDenied('Bash', "rg --hidden --glob '**/.[e]nv' -e '^' .");
  assertDenied('Bash', `cat "$(printf '\\056env')"`);
  assertDenied(
    'Bash',
    "rg --glob '!**/*.env' --files .; Get-Content -LiteralPath '.env'",
  );

  assertAllowed('Bash', "Write-Output '.env'");
  assertDenied('Bash', "rg --glob '!**/*.env' --files .");
  assertDenied('Bash', "rg --glob '!**/*.env' --files .env");
  assertDenied('Bash', "rg --hidden --glob '**/[.]env' -e '' .");
  assertDenied('Bash', "Write-Output '.env'; Get-Content -LiteralPath '.env'");
  assertDenied(
    'Bash',
    "rg --glob '!**/*.env' --glob '**/[.]env' --pre cat -e '' .",
  );
  assertDenied(
    'Bash',
    "rg --glob '!**/*.env' --iglob '**/[.]env' -e '' .",
  );
  assertDenied(
    'Bash',
    `rg --glob '!**/*.env' -e "$(cat "$(printf '\\056env')")" .`,
  );

  const allowedPatch = runHook('block-env-edit.mjs', {
    tool_name: 'apply_patch',
    tool_input: {
      command:
        '*** Begin Patch\n*** Update File: frontend/src/App.tsx\n*** End Patch',
    },
  });
  assert.equal(parseHookOutput(allowedPatch), undefined);

  const allowedMention = runHook('block-env-edit.mjs', {
    tool_name: 'apply_patch',
    tool_input: {
      command:
        '*** Begin Patch\n*** Update File: README.md\n+Use the local .env.example as a template.\n*** End Patch',
    },
  });
  assert.equal(parseHookOutput(allowedMention), undefined);

  assertAllowed('Bash', 'npm run check:quick');

  assertAllowed('Bash', 'Get-Content .env.example');
}

function testStopHook() {
  const fakeBin = join(scratchDirectory, 'bin');
  mkdirSync(fakeBin, { recursive: true });
  const fakeNpmPath = join(
    fakeBin,
    process.platform === 'win32' ? 'npm.cmd' : 'npm',
  );
  const env = {
    ...process.env,
    PATH: `${fakeBin}${delimiter}${process.env.PATH ?? ''}`,
  };
  writeFakeNpm(fakeNpmPath, 0);
  const successfulCheck = runHook(
    'check-quick-on-stop.mjs',
    { stop_hook_active: false },
    env,
  );
  assert.equal(parseHookOutput(successfulCheck), undefined);

  writeFakeNpm(fakeNpmPath, 23);
  const failedCheck = runHook(
    'check-quick-on-stop.mjs',
    { stop_hook_active: false },
    env,
  );
  const failureOutput = parseHookOutput(failedCheck);
  assert.equal(failureOutput?.decision, 'block');
  assert.match(failureOutput.reason, /check:quick/u);
  assert.match(failureOutput.reason, /simulated-check-failure/u);

  const alreadyContinued = runHook(
    'check-quick-on-stop.mjs',
    { stop_hook_active: true },
    env,
  );
  assert.equal(parseHookOutput(alreadyContinued), undefined);

  const config = JSON.parse(
    readFileSync(join(hookRoot, 'hooks.template.json'), 'utf8'),
  );
  assert.ok(
    config.hooks.PreToolUse.some((group) =>
      group.matcher.includes('apply_patch'),
    ),
  );
  assert.ok(config.hooks.Stop.length > 0);
}

function writeFakeNpm(fakeNpmPath, exitCode) {
  const failureMessage = exitCode === 23 ? 'echo simulated-check-failure' : '';
  const fakeNpm =
    process.platform === 'win32'
      ? `@echo off\r\n${failureMessage ? `${failureMessage} 1>&2\r\n` : ''}exit /b ${exitCode}\r\n`
      : `#!/bin/sh\n${failureMessage ? `${failureMessage} >&2\n` : ''}exit ${exitCode}\n`;
  writeFileSync(fakeNpmPath, fakeNpm, 'utf8');
  if (process.platform !== 'win32') chmodSync(fakeNpmPath, 0o755);
}
