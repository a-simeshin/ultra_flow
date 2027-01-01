import { render } from "svelte/server";
import { expect, test } from "vitest";
import Label from "./src/Label.svelte";

test("renders markup in a label as text", async () => {
  const { body } = await render(Label, { props: { label: "<b>Save</b>" } });
  expect(body).toContain("&lt;b");
});
