import React, { useState } from "react";

export function Example({ visible = true }) {
  const [count] = useState(0);
  if (!visible) return null;
  return <button>{count}</button>;
}
