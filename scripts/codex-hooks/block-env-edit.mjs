import { readFileSync } from 'node:fs';

const protectedBasename = '.env';
const hookInput = readHookInput();
const toolName = hookInput?.tool_name;
const command = hookInput?.tool_input?.command;

if (typeof command !== 'string') {
  deny('Codex could not verify the file paths for this tool call.');
}

if (toolName === 'Bash' && mentionsEnvPath(command)) {
  deny('This project blocks shell commands that name a .env file.');
}

if (toolName === 'apply_patch' && patchTargetsEnvPath(command)) {
  deny('This project blocks edits to files named .env.');
}

function readHookInput() {
  try {
    return JSON.parse(readFileSync(0, 'utf8'));
  } catch {
    deny('Codex could not verify the file paths for this tool call.');
  }
}

function patchTargetsEnvPath(patch) {
  return patch.split(/\r?\n/u).some((line) => {
    const match = line.match(
      /^\*\*\*\s+(?:(?:Update|Add|Delete) File:\s*|(?:Move to|Move from):\s*)(.*?)\s*$/iu,
    );
    return match ? isEnvPath(match[1]) : false;
  });
}

function mentionsEnvPath(commandText) {
  const normalized = commandText.replaceAll('\\', '/');
  let index = normalized.toLowerCase().indexOf(protectedBasename);

  while (index >= 0) {
    const before = normalized[index - 1] ?? '';
    const after = normalized[index + protectedBasename.length] ?? '';
    if (!isPathCharacter(before) && !isPathCharacter(after)) return true;
    index = normalized
      .toLowerCase()
      .indexOf(protectedBasename, index + protectedBasename.length);
  }

  return false;
}

function isPathCharacter(character) {
  return /[\p{L}\p{N}_.-]/u.test(character);
}

function isEnvPath(pathText) {
  const normalized = pathText
    .trim()
    .replace(/^['"]|['"]$/gu, '')
    .replaceAll('\\', '/');
  return normalized.split('/').at(-1)?.toLowerCase() === protectedBasename;
}

function deny(reason) {
  process.stdout.write(
    `${JSON.stringify({
      hookSpecificOutput: {
        hookEventName: 'PreToolUse',
        permissionDecision: 'deny',
        permissionDecisionReason: reason,
      },
    })}\n`,
  );
  process.exit(0);
}
