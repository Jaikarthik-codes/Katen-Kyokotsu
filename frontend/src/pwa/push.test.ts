import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { server } from "../test/server";
import {
  iosNeedsHomeScreen,
  isPushSubscribed,
  pushSupported,
  subscribeToPush,
  unsubscribeFromPush,
  urlBase64ToUint8Array,
} from "./push";

const KEY = "AQID";
const sub = {
  endpoint: "https://push.example/abc",
  toJSON: () => ({ endpoint: "https://push.example/abc", keys: { p256dh: "pk", auth: "au" } }),
  unsubscribe: vi.fn(async () => true),
};
const pushManager = {
  subscribe: vi.fn(async () => sub),
  getSubscription: vi.fn(async (): Promise<typeof sub | null> => sub),
};

function installBrowser(permission: "granted" | "denied" | "default") {
  const requestPermission = vi.fn(async () => permission);
  vi.stubGlobal("Notification", { permission, requestPermission });
  vi.stubGlobal("PushManager", class {});
  Object.defineProperty(navigator, "serviceWorker", {
    configurable: true,
    value: { ready: Promise.resolve({ pushManager }) },
  });
  return requestPermission;
}

beforeEach(() => {
  sub.unsubscribe.mockClear();
  pushManager.subscribe.mockClear();
  pushManager.getSubscription.mockReset();
  pushManager.getSubscription.mockResolvedValue(sub);
});
afterEach(() => {
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, "serviceWorker");
});

test("urlBase64ToUint8Array decodes", () => {
  expect(Array.from(urlBase64ToUint8Array("AQID"))).toEqual([1, 2, 3]);
  expect(Array.from(urlBase64ToUint8Array("-_8"))).toEqual([251, 255]);
});

test("pushSupported is false without service worker support", () => {
  expect(pushSupported()).toBe(false);
});

test("unsupported browsers resolve to unsupported", async () => {
  expect(await subscribeToPush()).toBe("unsupported");
});

test("denied permission makes no requests", async () => {
  const requestPermission = installBrowser("denied");
  const seen = vi.fn();
  server.events.on("request:start", seen);
  expect(pushSupported()).toBe(true);
  expect(await subscribeToPush()).toBe("denied");
  expect(requestPermission).toHaveBeenCalled();
  expect(seen).not.toHaveBeenCalled();
  expect(pushManager.subscribe).not.toHaveBeenCalled();
});

test("subscribe posts the subscription", async () => {
  installBrowser("granted");
  let body: unknown;
  server.use(
    http.get("/api/push/public-key", () => HttpResponse.json({ public_key: KEY })),
    http.post("/api/push/subscribe", async ({ request }) => {
      body = await request.json();
      return new HttpResponse(null, { status: 201 });
    }),
  );
  expect(await subscribeToPush()).toBe("subscribed");
  expect(pushManager.subscribe).toHaveBeenCalledWith({
    userVisibleOnly: true,
    applicationServerKey: expect.any(Uint8Array),
  });
  expect(body).toEqual({ endpoint: "https://push.example/abc", keys: { p256dh: "pk", auth: "au" } });
});

test("unsubscribe removes the subscription on the server and browser", async () => {
  installBrowser("granted");
  let body: unknown;
  server.use(
    http.delete("/api/push/subscribe", async ({ request }) => {
      body = await request.json();
      return new HttpResponse(null, { status: 204 });
    }),
  );
  await unsubscribeFromPush();
  expect(body).toEqual({ endpoint: "https://push.example/abc" });
  expect(sub.unsubscribe).toHaveBeenCalled();
});

test("unsubscribe with no subscription does nothing", async () => {
  installBrowser("granted");
  pushManager.getSubscription.mockResolvedValue(null);
  await unsubscribeFromPush();
  expect(sub.unsubscribe).not.toHaveBeenCalled();
});

test("iosNeedsHomeScreen is true only on iPhone or iPad outside the Home Screen app", () => {
  const ua = vi.spyOn(navigator, "userAgent", "get");
  try {
    ua.mockReturnValue("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148");
    expect(iosNeedsHomeScreen()).toBe(true);
    Object.defineProperty(navigator, "standalone", { configurable: true, value: true });
    expect(iosNeedsHomeScreen()).toBe(false);
    Reflect.deleteProperty(navigator, "standalone");
    // iPadOS Safari reports a Mac user agent, but has touch points.
    ua.mockReturnValue("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/18.1 Safari/605.1.15");
    vi.spyOn(navigator, "platform", "get").mockReturnValue("MacIntel");
    Object.defineProperty(navigator, "maxTouchPoints", { configurable: true, value: 5 });
    expect(iosNeedsHomeScreen()).toBe(true);
    Reflect.deleteProperty(navigator, "maxTouchPoints");
    expect(iosNeedsHomeScreen()).toBe(false);
  } finally {
    vi.restoreAllMocks();
    Reflect.deleteProperty(navigator, "standalone");
    Reflect.deleteProperty(navigator, "maxTouchPoints");
  }
});

test("isPushSubscribed reads the registration's current subscription", async () => {
  expect(await isPushSubscribed()).toBe(false);
  installBrowser("granted");
  Object.defineProperty(navigator, "serviceWorker", {
    configurable: true,
    value: { getRegistration: async () => ({ pushManager }) },
  });
  expect(await isPushSubscribed()).toBe(true);
  pushManager.getSubscription.mockResolvedValue(null);
  expect(await isPushSubscribed()).toBe(false);
  Object.defineProperty(navigator, "serviceWorker", { configurable: true, value: { getRegistration: async () => undefined } });
  expect(await isPushSubscribed()).toBe(false);
});
