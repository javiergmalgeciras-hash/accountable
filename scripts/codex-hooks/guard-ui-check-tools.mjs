const UI_CHECK_AGENT = 'ui-check';

const REVIEWED_PLAYWRIGHT_TOOLS = new Set([
  'mcp__playwright__browser_take_screenshot',
  'mcp__playwright__browser_snapshot',
  'mcp__playwright__browser_find',
  'mcp__playwright__browser_console_messages',
  'mcp__playwright__browser_evaluate',
  'mcp__playwright__browser_network_requests',
  'mcp__playwright__browser_network_request',
  'mcp__playwright__browser_navigate',
  'mcp__playwright__browser_navigate_back',
  'mcp__playwright__browser_tabs',
  'mcp__playwright__browser_click',
  'mcp__playwright__browser_hover',
  'mcp__playwright__browser_drag',
  'mcp__playwright__browser_type',
  'mcp__playwright__browser_fill_form',
  'mcp__playwright__browser_select_option',
  'mcp__playwright__browser_press_key',
  'mcp__playwright__browser_handle_dialog',
  'mcp__playwright__browser_wait_for',
  'mcp__playwright__browser_close',
  'mcp__playwright__browser_resize',
  'mcp__playwright__browser_emulate_media',
]);

// No genuinely read-only project-file tool is exposed to ui-check. The parent
// agent supplies the relevant specification and brand guidance as context.
const READ_ONLY_PROJECT_TOOLS = new Set([]);

let rawInput = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => {
  rawInput += chunk;
});
process.stdin.on('end', () => {
  let input;
  try {
    input = JSON.parse(rawInput);
  } catch {
    // Fail closed because malformed input cannot be safely scoped to an agent.
    process.stderr.write('Failed to parse PreToolUse hook input.\n');
    process.exitCode = 1;
    return;
  }

  const denial = uiCheckToolGuardDenial(input);
  if (denial) {
    process.stdout.write(`${JSON.stringify(denial)}\n`);
  }
});

function uiCheckToolGuardDenial(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) {
    return null;
  }

  if (input.agent_type !== UI_CHECK_AGENT) {
    return null;
  }

  const toolName = input.tool_name;
  const toolInput = input.tool_input;
  if (
    typeof toolName !== 'string' ||
    toolName.length === 0 ||
    !toolInput ||
    typeof toolInput !== 'object' ||
    Array.isArray(toolInput)
  ) {
    return deny(
      'ui-check tool requests must include a tool name and object arguments.',
    );
  }

  if (
    REVIEWED_PLAYWRIGHT_TOOLS.has(toolName) ||
    READ_ONLY_PROJECT_TOOLS.has(toolName)
  ) {
    return null;
  }

  return deny(
    `ui-check may use only reviewed Playwright MCP tools. The parent agent must supply the relevant project specifications and brand standards because no genuinely read-only project-file tool is available. Tool "${toolName}" is not authorized.`,
  );
}

function deny(reason) {
  return {
    hookSpecificOutput: {
      hookEventName: 'PreToolUse',
      permissionDecision: 'deny',
      permissionDecisionReason: reason,
    },
  };
}
