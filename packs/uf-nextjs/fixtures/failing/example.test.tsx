import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Example } from "./src/example";

test("renders the initial image description", () => {
  expect(renderToStaticMarkup(<Example />)).toContain('alt="Home"');
});
