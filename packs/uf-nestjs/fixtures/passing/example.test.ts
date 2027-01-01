import { Test } from "@nestjs/testing";
import { expect, test } from "vitest";
import { AccessModule } from "./src/example";

test("the access module defaults to reader", async () => {
  const context = await Test.createTestingModule({ imports: [AccessModule] }).compile();
  try {
    expect(context.get("role")).toBe("reader");
  } finally {
    await context.close();
  }
});
