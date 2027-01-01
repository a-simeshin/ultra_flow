import { once } from "node:events";
import { expect, test } from "vitest";
import { app } from "./src/example";

test("the fallback includes the root path", async () => {
  const server = app.listen(0, "127.0.0.1");
  try {
    await once(server, "listening");
    const address = server.address();
    if (!address || typeof address === "string") throw new Error("Missing TCP address");
    const response = await fetch(`http://127.0.0.1:${address.port}/`);
    expect(response.status).toBe(200);
  } finally {
    server.close();
  }
});
