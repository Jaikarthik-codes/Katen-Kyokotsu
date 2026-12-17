import { readdirSync, readFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { expect, test } from "vitest";
import { cssDeclarations } from "../test/css";
import { applyTheme } from "./applyTheme";
import { THEMES } from "./themes";
import type { ThemeTokens } from "./themes";

// Spec §9: text must reach WCAG AA contrast (4.5:1) in every bundled theme.
const MIN_RATIO = 4.5;

type RGB = number[];

/** Derived tokens (--line, --track, --accent-text, ...) as declared in tokens.css. */
const TOKENS = cssDeclarations("theme/tokens.css", [":root"]);

/** Resolves a CSS color (hex, var(--x) or color-mix in srgb) under a theme to sRGB channels in 0..1. */
function resolve(value: string, theme: ThemeTokens): RGB {
  const v = value.trim();
  const hex = /^#([0-9a-f]{6})$/i.exec(v);
  if (hex) return [0, 2, 4].map((i) => parseInt(hex[1].slice(i, i + 2), 16) / 255);
  const ref = /^var\((--[\w-]+)\)$/.exec(v);
  if (ref) {
    // The theme's own variables come from applyTheme; derived ones from tokens.css.
    const el = document.createElement("div");
    applyTheme(theme, el);
    const def = el.style.getPropertyValue(ref[1]) || TOKENS[ref[1]];
    if (!def) throw new Error(`Unknown token ${ref[1]}`);
    return resolve(def, theme);
  }
  const mix = /^color-mix\(in srgb,\s*(.+?)\s+([\d.]+)%,\s*(.+)\)$/.exec(v);
  if (mix) {
    const p = Number(mix[2]) / 100;
    const [a, b] = [resolve(mix[1], theme), resolve(mix[3], theme)];
    return a.map((c, i) => c * p + b[i] * (1 - p));
  }
  throw new Error(`Can't resolve color "${value}"`);
}

const linear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const luminance = ([r, g, b]: RGB) => 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);

/** WCAG 2 contrast ratio. */
function contrast(a: RGB, b: RGB): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const PAGE = "var(--bg)";
const NAV = cssDeclarations("components/BottomNav.module.css", [".nav"]).background;

/** Text styled by `selectors` in `file`; it sits on `surface` unless its own rules give it a background. */
const CASES = [
  { name: "active bottom-nav label", file: "components/BottomNav.module.css", selectors: [".link", ".active"], surface: NAV },
  { name: "Back to today", file: "features/today/TodayPage.module.css", selectors: [".backToday"], surface: PAGE },
  { name: "Coach link (Go to Today)", file: "features/coach/coach.module.css", selectors: [".link"], surface: PAGE },
  { name: "routine back/cancel links", file: "features/routines/routines.module.css", selectors: [".link"], surface: PAGE },
  { name: "plain link (global a rule)", file: "styles/global.css", selectors: ["a"], surface: PAGE },
  { name: "Confirm delete button", file: "features/routines/routines.module.css", selectors: [".danger"], surface: PAGE },
  { name: "Late chip", file: "features/today/RoutineRow.module.css", selectors: [".chip", ".late"], surface: "var(--card)" },
  { name: "form error text", file: "features/routines/routines.module.css", selectors: [".error"], surface: PAGE },
  { name: "primary button", file: "features/routines/routines.module.css", selectors: [".primary"], surface: PAGE },
];

test(`text in every bundled theme reaches ${MIN_RATIO}:1`, () => {
  const failures: string[] = [];
  for (const [key, theme] of Object.entries(THEMES)) {
    for (const { name, file, selectors, surface } of CASES) {
      const rules = cssDeclarations(file, selectors);
      expect(rules.color, `${file} ${selectors.join("")} sets no color`).toBeDefined();
      const background = rules.background && !/^(transparent|none)$/.test(rules.background) ? rules.background : surface;
      const ratio = contrast(resolve(rules.color, theme), resolve(background, theme));
      if (ratio < MIN_RATIO) failures.push(`${key}: ${name} ${ratio.toFixed(2)}`);
    }
  }
  expect(failures).toEqual([]);
});

const SRC = join(__dirname, "..");
function styleFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = join(dir, e.name);
    if (e.isDirectory()) return p === join(SRC, "theme") ? [] : styleFiles(p);
    return /\.(css|tsx)$/.test(e.name) && !/\.test\./.test(e.name) ? [p] : [];
  });
}

test("accent-colored text uses --accent-text, never --accent itself", () => {
  const offenders: string[] = [];
  for (const file of styleFiles(SRC)) {
    readFileSync(file, "utf8")
      .split("\n")
      .forEach((line, i) => {
        if (/(?<![\w-])color:\s*["']?var\(--accent\)/.test(line)) {
          offenders.push(`${relative(SRC, file).split(sep).join("/")}:${i + 1}: ${line.trim()}`);
        }
      });
  }
  expect(offenders).toEqual([]);
});
