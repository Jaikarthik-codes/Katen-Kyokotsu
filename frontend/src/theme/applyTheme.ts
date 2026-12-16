import type { ThemeTokens } from "./themes";

export function applyTheme(t: ThemeTokens, el: HTMLElement = document.documentElement): void {
  const set = (name: string, value: string) => el.style.setProperty(name, value);
  set("--bg", t.bg);
  set("--card", t.card);
  set("--text", t.text);
  set("--muted", t.muted);
  set("--accent", t.accent);
  set("--accent-ink", t.accentInk);
  set("--done", t.done);
  set("--warm", t.warm);
  set("--radius", `${t.radius}px`);
  set("--font", `"${t.font}", system-ui, -apple-system, "Segoe UI", sans-serif`);
}
