import { double } from "./src/example";

test("double multiplies by two", () => {
  expect(double(3)).toBe(6);
});
