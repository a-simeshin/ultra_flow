import tseslint from "typescript-eslint";
import vue from "eslint-plugin-vue";

export default [
  ...tseslint.configs.recommended,
  ...vue.configs["flat/essential"],
  {
    files: ["**/*.vue"],
    languageOptions: { parserOptions: { parser: tseslint.parser } },
  },
];
