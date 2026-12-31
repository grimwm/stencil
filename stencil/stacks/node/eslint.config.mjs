import js from "/lint/node_modules/@eslint/js/src/index.js";
import globals from "/lint/node_modules/globals/index.js";

export default [
  { ignores: ["**/node_modules/**"] },
  js.configs.recommended,
  { languageOptions: { globals: { ...globals.node, ...globals.browser } } },
  { files: ["**/*.cjs"], languageOptions: { sourceType: "commonjs" } },
];
