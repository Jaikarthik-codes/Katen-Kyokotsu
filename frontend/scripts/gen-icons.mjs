// Renders public/icon.svg to the PNG icons. Run: node scripts/gen-icons.mjs
import sharp from "sharp";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const pub = (f) => fileURLToPath(new URL(`../public/${f}`, import.meta.url));
const svg = readFileSync(pub("icon.svg"));

await sharp(svg).resize(192, 192).png().toFile(pub("icon-192.png"));
await sharp(svg).resize(512, 512).png().toFile(pub("icon-512.png"));
// Maskable: glyph shrunk into the central safe zone on a full-bleed background.
const inner = await sharp(svg).resize(360, 360).png().toBuffer();
await sharp({ create: { width: 512, height: 512, channels: 4, background: "#0F0F11" } })
  .composite([{ input: inner, gravity: "center" }])
  .png()
  .toFile(pub("icon-maskable-512.png"));
