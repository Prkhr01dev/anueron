import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "src/api/schema.ts"] },
  js.configs.recommended,
  {
    files: ["**/*.{ts,tsx}"],
    extends: [tseslint.configs.strictTypeChecked, reactHooks.configs.flat.recommended],
    languageOptions: { parserOptions: { projectService: true }, globals: globals.browser },
    rules: {
      "@typescript-eslint/no-confusing-void-expression": ["error", { ignoreArrowShorthand: true }],
      "@typescript-eslint/restrict-template-expressions": ["error", { allowNumber: true }],
      "no-restricted-syntax": [
        "error",
        {
          selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
          message: "Show outside text as plain text (SECURITY I5).",
        },
        {
          selector: "JSXAttribute[name.name='style']",
          message: "Use a class. The CSP blocks inline styles that are not set by script (I7).",
        },
        {
          selector:
            ":matches(CallExpression[callee.name='useSearchParam'][arguments.0.value='q'], CallExpression[callee.name='changeSearchParams'] > ObjectExpression > Property[key.name='q'])",
          message: "A search can hold a person's name, and addresses end up in histories and logs.",
        },
      ],
    },
  },
  { files: ["src/**"], rules: { "no-console": "error" } },
  {
    // `node:test` returns promises that its runner awaits.
    files: ["**/*.test.ts"],
    rules: { "@typescript-eslint/no-floating-promises": "off" },
  },
  { files: ["**/*.worklet.js"], languageOptions: { globals: globals.audioWorklet } },
);
