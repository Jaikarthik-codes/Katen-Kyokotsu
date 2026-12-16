import { readFileSync } from "node:fs";
import { join } from "node:path";

const SRC = join(__dirname, "..");

/**
 * Declarations that reach an element carrying all of `selectors` (e.g. [".chip", ".late"]), read
 * from a flat CSS file under src/ and merged in source order (later rules win). Only rules whose
 * selector list names one of `selectors` exactly are read; there is no nesting or specificity.
 */
export function cssDeclarations(file: string, selectors: string[]): Record<string, string> {
  const css = readFileSync(join(SRC, file), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  const out: Record<string, string> = {};
  for (const [, selectorList, body] of css.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
    if (!selectorList.split(",").some((s) => selectors.includes(s.trim()))) continue;
    for (const decl of body.split(";")) {
      const i = decl.indexOf(":");
      if (i > 0) out[decl.slice(0, i).trim()] = decl.slice(i + 1).trim();
    }
  }
  return out;
}
