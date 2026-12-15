import { readdirSync, readFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { expect, test } from "vitest";

const SRC = join(__dirname, "..");
const HEX = /#[0-9a-fA-F]{3,8}\b/;
const EXT = /\.(ts|tsx|css)$/;

function walk(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = join(dir, e.name);
    if (e.isDirectory()) return p === join(SRC, "theme") ? [] : walk(p);
    return EXT.test(e.name) && !/\.test\./.test(e.name) ? [p] : [];
  });
}

test("no hard-coded colors outside src/theme", () => {
  const files = walk(SRC);
  expect(files.length).toBeGreaterThan(0);
  const offenders: string[] = [];
  for (const file of files) {
    readFileSync(file, "utf8")
      .split("\n")
      .forEach((line, i) => {
        if (HEX.test(line)) offenders.push(`${relative(SRC, file).split(sep).join("/")}:${i + 1}: ${line.trim()}`);
      });
  }
  expect(offenders).toEqual([]);
});
