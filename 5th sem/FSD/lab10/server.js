import cors from "cors";
import express from "express";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FILE = path.join(__dirname, "data", "products.json");

const app = express();
app.use(cors());
app.use(express.json());

const read = () => JSON.parse(fs.readFileSync(FILE, "utf8"));
const write = (list) => fs.writeFileSync(FILE, JSON.stringify(list, null, 2));

app.get("/api/products", (_req, res) => res.json(read()));

app.post("/api/products", (req, res) => {
  const list = read();
  const name = String(req.body.name ?? "").trim();
  const price = Number(req.body.price);
  if (!name || Number.isNaN(price)) {
    return res.status(400).json({ error: "Invalid name or price." });
  }
  const id = list.reduce((max, p) => Math.max(max, p.id), 0) + 1;
  const product = { id, name, price };
  list.push(product);
  write(list);
  res.status(201).json(product);
});

app.put("/api/products/:id", (req, res) => {
  const id = Number(req.params.id);
  const list = read();
  const i = list.findIndex((p) => p.id === id);
  if (i === -1) return res.status(404).json({ error: "Product not found." });
  list[i] = {
    id,
    name: String(req.body.name ?? list[i].name),
    price: Number(req.body.price ?? list[i].price),
  };
  write(list);
  res.json(list[i]);
});

const PORT = 3002;
app.listen(PORT, () => console.log(`REST API: http://localhost:${PORT}`));