import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, expect, test, vi } from "vitest";
import { renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { NotificationsSection } from "./NotificationsSection";
import { setupSettingsApi } from "./settingsTestUtils";

const IPHONE_SAFARI =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1";
const IOS_HELP =
  "On iPhone, add this app to your Home Screen first (Share → Add to Home Screen), then open it from there to turn on notifications.";

const sub = {
  endpoint: "https://push.example/abc",
  toJSON: () => ({ endpoint: "https://push.example/abc", keys: { p256dh: "pk", auth: "au" } }),
  unsubscribe: async () => true,
};

/** A push-capable browser whose current subscription is `current` (subscribing sets it). */
function installPushBrowser(current: typeof sub | null) {
  let subscription = current;
  const pushManager = {
    getSubscription: async () => subscription,
    subscribe: async () => (subscription = sub),
  };
  vi.stubGlobal("Notification", { permission: "default", requestPermission: async () => "granted" });
  vi.stubGlobal("PushManager", class {});
  Object.defineProperty(navigator, "serviceWorker", {
    configurable: true,
    value: { ready: Promise.resolve({ pushManager }), getRegistration: async () => ({ pushManager }) },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, "serviceWorker");
});

test("iPhone Safari outside the Home Screen app explains how to turn notifications on", async () => {
  vi.spyOn(navigator, "userAgent", "get").mockReturnValue(IPHONE_SAFARI);
  setupSettingsApi();
  renderWithProviders(<NotificationsSection />);
  expect(await screen.findByText(IOS_HELP)).toBeInTheDocument();
  expect(screen.queryByText(/doesn't support push/)).not.toBeInTheDocument();
});

test("other browsers without push say they don't support it", async () => {
  setupSettingsApi();
  renderWithProviders(<NotificationsSection />);
  expect(await screen.findByText("This browser doesn't support push notifications.")).toBeInTheDocument();
  expect(screen.queryByText(IOS_HELP)).not.toBeInTheDocument();
});

test("shows that this device is subscribed", async () => {
  installPushBrowser(sub);
  setupSettingsApi();
  renderWithProviders(<NotificationsSection />);
  expect(await screen.findByText("Notifications are on for this device.")).toBeInTheDocument();
});

test("shows that this device is not subscribed, and turns on after enabling", async () => {
  installPushBrowser(null);
  setupSettingsApi();
  let subscribed: unknown;
  server.use(
    http.get("/api/push/public-key", () => HttpResponse.json({ public_key: "AQID" })),
    http.post("/api/push/subscribe", async ({ request }) => {
      subscribed = await request.json();
      return new HttpResponse(null, { status: 201 });
    }),
  );
  renderWithProviders(<NotificationsSection />);
  expect(await screen.findByText("Notifications are off for this device.")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Enable on this device" }));
  expect(await screen.findByText("Notifications are on for this device.")).toBeInTheDocument();
  expect(screen.queryByText("Notifications are off for this device.")).not.toBeInTheDocument();
  await waitFor(() => expect(subscribed).toEqual({ endpoint: sub.endpoint, keys: { p256dh: "pk", auth: "au" } }));
});
