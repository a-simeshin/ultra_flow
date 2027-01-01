const { canScan } = require("./src/example");

test("a denied camera permission keeps the scanner closed", () => {
  expect(canScan("denied")).toBe(false);
});
