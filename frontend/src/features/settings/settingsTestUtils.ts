import { delay, http, HttpResponse } from "msw";
import type { Category, Device, Settings } from "../../api/types";
import { SETTINGS_FIXTURE } from "../../test/fixtures";
import { server } from "../../test/server";

export const CATEGORIES: Category[] = [
  { id: "c1", name: "Health", color: "green", icon: "heart", position: 0 },
];
export const DEVICES: Device[] = [
  { id: "d1", label: "Phone", created_at: "2026-12-01T00:00:00Z", last_seen_at: "2026-12-14T08:00:00Z", current: true },
  { id: "d2", label: "Laptop", created_at: "2026-12-02T00:00:00Z", last_seen_at: "2026-12-10T08:00:00Z", current: false },
];

/** Registers settings/categories/devices handlers; returns captured PATCH /settings bodies. */
export function setupSettingsApi(settings: Settings = SETTINGS_FIXTURE, { patchDelayMs = 0 } = {}) {
  const patches: Record<string, unknown>[] = [];
  let current = settings;
  server.use(
    http.get("/api/settings", () => HttpResponse.json(current)),
    http.patch("/api/settings", async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      patches.push(body);
      if (patchDelayMs) await delay(patchDelayMs);
      current = { ...current, ...body } as Settings;
      return HttpResponse.json(current);
    }),
    http.get("/api/categories", () => HttpResponse.json(CATEGORIES)),
    http.get("/api/auth/devices", () => HttpResponse.json(DEVICES)),
  );
  return patches;
}
