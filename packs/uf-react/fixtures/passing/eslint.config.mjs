import hooks from "eslint-plugin-react-hooks";

export default [{
  files: ["**/*.tsx"],
  languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
  plugins: { "react-hooks": hooks },
  rules: { "react-hooks/rules-of-hooks": "error" },
}];
