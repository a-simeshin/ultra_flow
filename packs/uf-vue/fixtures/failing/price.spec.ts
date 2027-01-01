import { price } from "./src/price";

test("price includes the currency", () => {
  expect(price(4)).toBe("$4");
});
