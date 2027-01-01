import angular from "angular-eslint";
import tseslint from "typescript-eslint";

export default [
  { files: ["**/*.ts"], languageOptions: { parser: tseslint.parser }, processor: angular.processInlineTemplates },
  ...angular.configs.templateRecommended.map(config => ({ ...config, files: ["**/*.html"] })),
];
