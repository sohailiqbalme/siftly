import js from "@eslint/js";
import jsxA11y from "eslint-plugin-jsx-a11y";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["node_modules"] },
  // eslint-plugin-jsx-a11y is installed in the frontend workspace and hoisted
  // to the monorepo root; its DOM rules only fire on DOM JSX elements.
  jsxA11y.flatConfigs.recommended,
  {
    // Node config files are CommonJS by design (Metro and Babel load them
    // with require). TypeScript rules do not apply to them.
    extends: [js.configs.recommended],
    files: ["babel.config.js", "metro.config.js"],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.node,
    },
  },
  {
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    files: ["**/*.{ts,tsx,js}"],
    ignores: ["babel.config.js", "metro.config.js"],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
    },
    plugins: {
      "react-hooks": reactHooks,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
    },
  },
);
