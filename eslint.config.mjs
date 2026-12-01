import js from '@eslint/js';
import jsxA11y from 'eslint-plugin-jsx-a11y';
import reactHooks from 'eslint-plugin-react-hooks';
import eslintConfigPrettier from 'eslint-config-prettier';
import globals from 'globals';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['frontend/dist/**'] },
  {
    files: ['frontend/**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      ...tseslint.configs.recommended,
      reactHooks.configs.flat.recommended,
    ],
    languageOptions: {
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    rules: { complexity: ['error', { max: 15 }] },
  },
  {
    files: ['frontend/vite.config.ts'],
    languageOptions: { globals: globals.node },
  },
  {
    ...jsxA11y.flatConfigs.recommended,
    files: ['frontend/**/*.tsx'],
  },
  eslintConfigPrettier,
);
