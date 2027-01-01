import React, { useState } from "react";

export function Example({ visible = true }) {
  if (!visible) return null;
  const [count] = useState(1);
  return <button>{count}</button>;
}
