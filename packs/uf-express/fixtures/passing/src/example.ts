import express from "express";

export const app = express();
app.get("/{*path}", (_req, res) => {
  res.sendStatus(200);
});
