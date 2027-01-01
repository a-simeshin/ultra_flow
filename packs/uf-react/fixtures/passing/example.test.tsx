import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Example } from "./src/example";

test("renders the initial count", () => {
  expect(renderToStaticMarkup(<Example />)).toContain('<button>0</button>');
});
