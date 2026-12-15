import type { CustomTheme, Settings, ThemeKey } from "../api/types";

export interface ThemeTokens {
  bg: string;
  card: string;
  text: string;
  muted: string;
  accent: string;
  accentInk: string;
  done: string;
  warm: string;
  font: string;
  radius: number;
}

export const THEMES: Record<Exclude<ThemeKey, "custom">, ThemeTokens & { label: string }> = {
  "shinobi-ember": {
    label: "Shinobi Ember",
    bg: "#0F0F11",
    card: "#1A1A1E",
    text: "#F4F1EC",
    muted: "#A8A29E",
    accent: "#FF7A1A",
    accentInk: "#0F0F11",
    done: "#FF7A1A",
    warm: "#FACC15",
    font: "Space Grotesk",
    radius: 6,
  },
  "midnight-focus": {
    label: "Midnight Focus",
    bg: "#0B0D14",
    card: "#151926",
    text: "#ECEEF6",
    muted: "#9AA3B8",
    accent: "#8B7CF6",
    accentInk: "#0B0D14",
    done: "#34D399",
    warm: "#F5A524",
    font: "Inter",
    radius: 14,
  },
  sunrise: {
    label: "Sunrise",
    bg: "#FFF7EF",
    card: "#FFFFFF",
    text: "#2B1D14",
    muted: "#7A5E4C",
    accent: "#E85A2C",
    accentInk: "#2B1D14",
    done: "#2F9E6B",
    warm: "#A3611A",
    font: "Nunito",
    radius: 20,
  },
  "zen-garden": {
    label: "Zen Garden",
    bg: "#F2F0E8",
    card: "#FBFAF6",
    text: "#1F2A22",
    muted: "#5D6B60",
    accent: "#4F7A5A",
    accentInk: "#FFFFFF",
    done: "#3E8E5E",
    warm: "#9A5B23",
    font: "DM Sans",
    radius: 18,
  },
  "sakura-night": {
    label: "Sakura Night",
    bg: "#140F1A",
    card: "#201829",
    text: "#F7EEF4",
    muted: "#BBA9C1",
    accent: "#F49AC1",
    accentInk: "#1A1020",
    done: "#8FDCC2",
    warm: "#FFC56E",
    font: "Zen Maru Gothic",
    radius: 22,
  },
  stardust: {
    label: "Stardust",
    bg: "#070B1F",
    card: "#111839",
    text: "#EAF0FF",
    muted: "#9FB0D9",
    accent: "#5EE7F5",
    accentInk: "#06122A",
    done: "#5EE7F5",
    warm: "#FFD166",
    font: "Sora",
    radius: 16,
  },
};

export const DEFAULT_THEME_KEY = "shinobi-ember";

function fromCustom(c: CustomTheme): ThemeTokens {
  return {
    bg: c.bg,
    card: c.card,
    text: c.text,
    muted: c.muted,
    accent: c.accent,
    accentInk: c.accent_ink,
    done: c.done,
    warm: c.warm,
    font: c.font,
    radius: c.radius,
  };
}

export function themeTokensFor(s?: Pick<Settings, "theme" | "custom_theme">): ThemeTokens {
  if (s?.theme === "custom" && s.custom_theme) return fromCustom(s.custom_theme);
  if (s && s.theme !== "custom" && s.theme in THEMES) return THEMES[s.theme];
  return THEMES[DEFAULT_THEME_KEY];
}
