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
  testPlaywrightFolderGuard();
  testUiCheckToolGuard();
  testStopHook();
  console.log('Codex hook tests passed.');
} finally {
  rmSync(scratchDirectory, { recursive: true, force: true });
}

function runHook(scriptName, input, env = process.env) {
  return runHookRaw(scriptName, JSON.stringify(input), env);
}

function runHookRaw(scriptName, input, env = process.env) {
  return spawnSync(process.execPath, [join(hookRoot, scriptName)], {
    cwd: repositoryRoot,
    encoding: 'utf8',
    env,
    input,
    timeout: 30_000,
    windowsHide: true,
  });
}

function assertPlaywrightAllowed(agentType, tool, toolInput = {}) {
  const result = runHook('guard-playwright-folder.mjs', {
    agent_type: agentType,
    tool_name: `mcp__playwright__${tool}`,
    tool_input: toolInput,
  });
  assert.equal(parseHookOutput(result), undefined, result.stderr);
}

function assertPlaywrightDenied(agentType, tool, toolInput, reasonPattern) {
  const result = runHook('guard-playwright-folder.mjs', {
    agent_type: agentType,
    tool_name: `mcp__playwright__${tool}`,
    tool_input: toolInput,
  });
  const output = parseHookOutput(result);
  assert.equal(output?.hookSpecificOutput?.permissionDecision, 'deny');
  assert.match(
    output.hookSpecificOutput.permissionDecisionReason,
    reasonPattern,
  );
}

function assertUiCheckToolAllowed(agentType, toolName, toolInput = {}) {
  const result = runHook('guard-ui-check-tools.mjs', {
    agent_type: agentType,
    tool_name: toolName,
    tool_input: toolInput,
  });
  assert.equal(parseHookOutput(result), undefined, result.stderr);
}

function assertUiCheckToolDenied(
  agentType,
  toolName,
  toolInput,
  reasonPattern,
) {
  const result = runHook('guard-ui-check-tools.mjs', {
    agent_type: agentType,
    tool_name: toolName,
    tool_input: toolInput,
  });
  const output = parseHookOutput(result);
  assert.equal(output?.hookSpecificOutput?.permissionDecision, 'deny');
  assert.match(
    output.hookSpecificOutput.permissionDecisionReason,
    reasonPattern,
  );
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
  assertDenied('Bash', "rg --glob '!**/*.env' --iglob '**/[.]env' -e '' .");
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

function testPlaywrightFolderGuard() {
  assertPlaywrightAllowed('ui-check', 'browser_take_screenshot', {
    filename: '.playwright-mcp/agenda-dark.png',
  });
  assertPlaywrightAllowed('ui-check', 'browser_take_screenshot', {
    filename: '.playwright-mcp\\agenda\\agenda-dark.png',
  });
  assertPlaywrightAllowed('ui-check', 'browser_snapshot', {
    filename: './.playwright-mcp/agenda.txt',
  });
  assertPlaywrightAllowed('ui-check', 'browser_snapshot');
  assertPlaywrightAllowed('ui-check', 'browser_find', { text: 'Agenda' });
  assertPlaywrightAllowed('ui-check', 'browser_navigate', {
    url: 'http://localhost:5173',
  });
  assertPlaywrightAllowed('ui-check', 'browser_resize', {
    width: 390,
    height: 844,
  });

  for (const filename of [undefined, null, '', '   ', 42, {}]) {
    const toolInput = {};
    if (filename !== undefined) toolInput.filename = filename;
    assertPlaywrightDenied(
      'ui-check',
      'browser_take_screenshot',
      toolInput,
      /filename|relative paths/u,
    );
  }

  for (const filename of [
    'agenda.png',
    'screenshots/agenda.png',
    '.playwright-mcp-old/agenda.png',
    '.playwright-mcp',
    '.playwright-mcp/',
    '.playwright-mcp/.',
    '.playwright-mcp/../agenda.png',
    '.playwright-mcp/.. /agenda.png',
    '.playwright-mcp/.../agenda.png',
    '.playwright-mcp\\..\\agenda.png',
    'nested/../.playwright-mcp/agenda.png',
    '/tmp/agenda.png',
    '\\tmp\\agenda.png',
    'C:\\Users\\Javier\\agenda.png',
    'C:agenda.png',
    '\\\\server\\share\\agenda.png',
  ]) {
    assertPlaywrightDenied(
      'ui-check',
      'browser_take_screenshot',
      { filename },
      /\.playwright-mcp\/|Absolute paths|Path traversal/u,
    );
  }

  assertPlaywrightDenied(
    'ui-check',
    'browser_snapshot',
    { filename: 'docs/agenda.txt' },
    /\.playwright-mcp\//u,
  );
  assertPlaywrightDenied(
    'ui-check',
    'browser_network_requests',
    { filename: '.playwright-mcp/../requests.json' },
    /Path traversal/u,
  );
  assertPlaywrightDenied(
    'ui-check',
    'browser_take_screenshot',
    null,
    /valid object arguments/u,
  );
  assertPlaywrightDenied(
    'ui-check',
    'browser_take_screenshot',
    [],
    /valid object arguments/u,
  );
  assertPlaywrightDenied(
    'ui-check',
    'browser_navigate',
    { url: 'http://localhost:5173', filename: '.playwright-mcp/route.txt' },
    /file-output arguments/u,
  );
  assertPlaywrightDenied(
    'ui-check',
    'browser_take_screenshot',
    { filename: '.playwright-mcp/agenda.png', output_path: 'agenda.png' },
    /unclassified file-output arguments/u,
  );

  for (const tool of [
    'browser_start_video',
    'browser_download',
    'future_export',
  ]) {
    assertPlaywrightDenied(
      'ui-check',
      tool,
      { filename: '.playwright-mcp/agenda.png' },
      /unreviewed Playwright tool/u,
    );
  }

  assertPlaywrightAllowed('reviewer', 'browser_take_screenshot', {
    filename: 'outside-reviewer-scope.png',
  });
  assertPlaywrightAllowed('main', 'browser_take_screenshot', {
    filename: 'outside-main-scope.png',
  });
  assertPlaywrightAllowed(undefined, 'future_export', {
    filename: '../outside',
  });

  const malformedInput = runHookRaw(
    'guard-playwright-folder.mjs',
    '{ malformed json',
  );
  assert.equal(malformedInput.status, 1);
  assert.match(malformedInput.stderr, /failed to inspect hook input/u);

  const template = JSON.parse(
    readFileSync(join(hookRoot, 'hooks.template.json'), 'utf8'),
  );
  const active = JSON.parse(
    readFileSync(join(repositoryRoot, '.codex', 'hooks.json'), 'utf8'),
  );
  const guardGroup = template.hooks.PreToolUse.find(
    (group) => group.matcher === '^mcp__playwright__.*$',
  );
  const toolGuardGroup = template.hooks.PreToolUse.find(
    (group) => group.matcher === '^.*$',
  );
  assert.ok(guardGroup, 'the template must register the Playwright MCP hook');
  assert.equal(guardGroup.hooks.length, 1);
  assert.equal(guardGroup.hooks[0].type, 'command');
  assert.equal(guardGroup.hooks[0].onFailure, 'block');
  assert.equal(guardGroup.hooks[0].timeout, 5);
  assert.match(guardGroup.hooks[0].command, /guard-playwright-folder\.mjs$/u);
  assert.ok(
    toolGuardGroup,
    'the template must register the ui-check tool guard',
  );
  assert.equal(toolGuardGroup.hooks.length, 1);
  assert.equal(toolGuardGroup.hooks[0].type, 'command');
  assert.equal(toolGuardGroup.hooks[0].onFailure, 'block');
  assert.equal(toolGuardGroup.hooks[0].timeout, 5);
  assert.match(toolGuardGroup.hooks[0].command, /guard-ui-check-tools\.mjs$/u);

  const activeGuardGroup = active.hooks.PreToolUse.find(
    (group) => group.matcher === '^mcp__playwright__.*$',
  );
  const activeToolGuardGroup = active.hooks.PreToolUse.find(
    (group) => group.matcher === '^.*$',
  );
  const baseTemplate = structuredClone(template);
  const baseActive = structuredClone(active);
  baseTemplate.hooks.PreToolUse = baseTemplate.hooks.PreToolUse.filter(
    (group) => !['^mcp__playwright__.*$', '^.*$'].includes(group.matcher),
  );
  baseActive.hooks.PreToolUse = baseActive.hooks.PreToolUse.filter(
    (group) => !['^mcp__playwright__.*$', '^.*$'].includes(group.matcher),
  );
  baseTemplate.description = active.description;
  assert.deepEqual(
    baseActive,
    baseTemplate,
    'the active file must preserve all existing hooks from the template base',
  );

  if (activeGuardGroup) {
    assert.deepEqual(activeGuardGroup, guardGroup);
  }
  if (activeToolGuardGroup) {
    assert.deepEqual(activeToolGuardGroup, toolGuardGroup);
  }

  if (activeGuardGroup && activeToolGuardGroup) {
    assert.deepEqual(active, template);
  } else {
    console.warn(
      'Active .codex/hooks.json is missing one or more template guards; apply the template hook groups to activate them.',
    );
  }
}

function testUiCheckToolGuard() {
  for (const [toolName, toolInput] of [
    ['mcp__playwright__browser_navigate', { url: 'http://localhost:5173' }],
    [
      'mcp__playwright__browser_take_screenshot',
      { filename: '.playwright-mcp/test-allowed.png', scale: 'css' },
    ],
    ['mcp__playwright__browser_snapshot', {}],
    ['mcp__playwright__browser_find', { text: 'Agenda' }],
    ['mcp__playwright__browser_click', { target: 'navigation link' }],
    ['mcp__playwright__browser_evaluate', { function: '() => document.title' }],
    ['mcp__playwright__browser_network_requests', { static: false }],
    ['mcp__playwright__browser_resize', { width: 390, height: 844 }],
  ]) {
    assertUiCheckToolAllowed('ui-check', toolName, toolInput);
  }

  for (const [toolName, toolInput] of [
    ['apply_patch', { command: '*** Begin Patch\n*** End Patch' }],
    ['Edit', { file_path: 'docs/spec.md', content: 'changed' }],
    ['Write', { file_path: 'docs/spec.md', content: 'changed' }],
    ['Bash', { command: 'Get-Content docs/spec.md' }],
    [
      'mcp__node_repl__js',
      { code: "require('node:fs').writeFileSync('x', 'x')" },
    ],
    ['request_permissions_tool', {}],
    ['mcp__codex_tui', {}],
    ['mcp__filesystem__read_file', { path: 'docs/spec.md' }],
    ['mcp__future__write_file', { path: 'docs/spec.md' }],
    ['mcp__playwright__browser_run_code_unsafe', { code: 'async () => {}' }],
    [
      'mcp__playwright__browser_future_export',
      { filename: '.playwright-mcp/x' },
    ],
  ]) {
    assertUiCheckToolDenied(
      'ui-check',
      toolName,
      toolInput,
      /not authorized|object arguments|parent agent must supply/iu,
    );
  }

  assertUiCheckToolDenied(
    'ui-check',
    'mcp__node_repl__js',
    null,
    /object arguments/u,
  );
  assertUiCheckToolDenied(
    'ui-check',
    'mcp__playwright__browser_snapshot',
    [],
    /object arguments/u,
  );
  assertUiCheckToolDenied('ui-check', null, {}, /object arguments/u);

  const malformedJson = runHookRaw(
    'guard-ui-check-tools.mjs',
    '{ malformed json',
  );
  assert.equal(malformedJson.status, 1);
  assert.match(malformedJson.stderr, /Failed to parse PreToolUse hook input/u);
  assert.equal(malformedJson.stdout, '');

  for (const agentType of ['main', 'reviewer', undefined]) {
    assertUiCheckToolAllowed(agentType, 'apply_patch', {
      command: '*** Begin Patch\n*** End Patch',
    });
    assertUiCheckToolAllowed(agentType, 'mcp__node_repl__js', {
      code: '1 + 1',
    });
    assertUiCheckToolAllowed(agentType, 'mcp__future__write_file', {});
  }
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
  assert.ok(
    config.hooks.PreToolUse.some(
      (group) => group.matcher === '^mcp__playwright__.*$',
    ),
  );
  assert.ok(config.hooks.PreToolUse.some((group) => group.matcher === '^.*$'));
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
