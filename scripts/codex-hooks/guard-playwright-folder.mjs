const OUTPUT_DIRECTORY = '.playwright-mcp/';
const UI_CHECK_AGENT = 'ui-check';

const FILE_OUTPUT_TOOLS = new Map([
  ['browser_take_screenshot', { filenameRequired: true }],
  ['browser_snapshot', { filenameRequired: false }],
  ['browser_find', { filenameRequired: false }],
  ['browser_console_messages', { filenameRequired: false }],
  ['browser_evaluate', { filenameRequired: false }],
  ['browser_network_requests', { filenameRequired: false }],
  ['browser_network_request', { filenameRequired: false }],
]);

const INSPECTION_TOOLS = new Set([
  'browser_navigate',
  'browser_navigate_back',
  'browser_tabs',
  'browser_click',
  'browser_hover',
  'browser_drag',
  'browser_type',
  'browser_fill_form',
  'browser_select_option',
  'browser_press_key',
  'browser_handle_dialog',
  'browser_wait_for',
  'browser_close',
  'browser_resize',
  'browser_emulate_media',
]);

const OUTPUT_PATH_FIELDS = new Set([
  'file_path',
  'filepath',
  'output_dir',
  'output_path',
  'outputDir',
  'outputPath',
  'path',
  'paths',
]);

let rawInput = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => {
  rawInput += chunk;
});
process.stdin.on('end', () => {
  try {
    const input = JSON.parse(rawInput);
    const denial = playwrightFolderGuardDenial(input);
    if (denial) {
      process.stdout.write(`${JSON.stringify(denial)}\n`);
    }
  } catch (error) {
    process.stderr.write(
      `Playwright output guard failed to inspect hook input: ${error.message}\n`,
    );
    process.exitCode = 1;
  }
});

function playwrightFolderGuardDenial(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) {
    return deny('The Playwright guard received malformed hook input.');
  }

  if (input.agent_type !== UI_CHECK_AGENT) {
    return null;
  }

  const toolName = input.tool_name;
  const toolInput = input.tool_input;
  if (
    typeof toolName !== 'string' ||
    !toolName.startsWith('mcp__playwright__') ||
    !toolInput ||
    typeof toolInput !== 'object' ||
    Array.isArray(toolInput)
  ) {
    return deny(
      'ui-check may use only reviewed Playwright MCP tools with valid object arguments.',
    );
  }

  const tool = toolName.slice('mcp__playwright__'.length);
  const fileOutput = FILE_OUTPUT_TOOLS.get(tool);
  if (fileOutput) {
    if (
      [...OUTPUT_PATH_FIELDS].some((field) => Object.hasOwn(toolInput, field))
    ) {
      return deny(
        `ui-check cannot pass unclassified file-output arguments to Playwright tool "${tool}".`,
      );
    }

    if (Object.hasOwn(toolInput, 'filename')) {
      const pathDenial = validateOutputFilename(toolInput.filename);
      if (pathDenial) return deny(pathDenial);
    } else if (fileOutput.filenameRequired) {
      return deny(
        `ui-check screenshots require a non-empty filename under ${OUTPUT_DIRECTORY}.`,
      );
    }
    return null;
  }

  if (!INSPECTION_TOOLS.has(tool)) {
    return deny(
      `ui-check cannot use unreviewed Playwright tool "${tool}"; review its effects before allowing it.`,
    );
  }

  if (
    Object.hasOwn(toolInput, 'filename') ||
    [...OUTPUT_PATH_FIELDS].some((field) => Object.hasOwn(toolInput, field))
  ) {
    return deny(
      `ui-check cannot pass file-output arguments to Playwright tool "${tool}" because its file behavior is not classified.`,
    );
  }

  return null;
}

function validateOutputFilename(filename) {
  if (typeof filename !== 'string' || filename.trim().length === 0) {
    return `Playwright output filenames must be non-empty relative paths under ${OUTPUT_DIRECTORY}.`;
  }

  const portablePath = filename.replaceAll('\\', '/');
  if (
    portablePath.includes('\0') ||
    portablePath.startsWith('/') ||
    /^[a-zA-Z]:/u.test(portablePath)
  ) {
    return `Absolute paths are not allowed; Playwright files must stay under ${OUTPUT_DIRECTORY}.`;
  }

  const normalizedPath = portablePath.replace(/^(\.\/)+/u, '');
  const pathSegments = normalizedPath.split('/');
  if (
    pathSegments.some((segment) => segment === '..' || /^[. ]+$/u.test(segment))
  ) {
    return `Path traversal is not allowed; Playwright files must stay under ${OUTPUT_DIRECTORY}.`;
  }

  const filenamePart = normalizedPath.slice(OUTPUT_DIRECTORY.length);
  if (
    !normalizedPath.startsWith(OUTPUT_DIRECTORY) ||
    filenamePart.length === 0 ||
    filenamePart.split('/').at(-1) === '' ||
    filenamePart.split('/').at(-1) === '.'
  ) {
    return `Playwright files must be saved below ${OUTPUT_DIRECTORY}.`;
  }

  return null;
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
