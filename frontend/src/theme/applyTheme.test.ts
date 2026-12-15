import { describe, expect, test } from "vitest";
import { applyTheme } from "./applyTheme";
import { THEMES, themeTokensFor } from "./themes";
import type { CustomTheme } from "../api/types";

const CUSTOM: CustomTheme = {
  bg: "#111111",
  card: "#222222",
  text: "#EEEEEE",
  muted: "#999999",
  accent: "#FF7A1A",
  accent_ink: "#000000",
  done: "#00FF00",
  warm: "#FACC15",
  font: "Inter",
  radius: 10,
};

describe("themes", () => {
  test("shinobi-ember is the default theme", () => {
    expect(themeTokensFor(undefined).accent).toBe("#FF7A1A");
  });
  test("applyTheme writes CSS variables", () => {
    applyTheme(THEMES["zen-garden"]);
    expect(document.documentElement.style.getPropertyValue("--accent")).toBe("#4F7A5A");
    expect(document.documentElement.style.getPropertyValue("--radius")).toBe("18px");
  });
  test("custom theme uses saved colors", () => {
    const t = themeTokensFor({ theme: "custom", custom_theme: { ...CUSTOM, accent: "#123456" } });
    expect(t.accent).toBe("#123456");
    expect(t.accentInk).toBe("#000000");
  });
  test("custom theme without saved colors falls back to the default", () => {
    expect(themeTokensFor({ theme: "custom", custom_theme: null }).accent).toBe("#FF7A1A");
  });
});
