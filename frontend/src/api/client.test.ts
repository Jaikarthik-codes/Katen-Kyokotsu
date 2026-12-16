import { http, HttpResponse } from "msw";
import { describe, expect, test } from "vitest";
import { server } from "../test/server";
import { api, ApiError } from "./client";

describe("api client", () => {
  test("ApiError carries backend code", async () => {
    server.use(
      http.get("/api/x", () => HttpResponse.json({ error: { code: "not_found", message: "Nope" } }, { status: 404 })),
    );
    await expect(api.get("/x")).rejects.toMatchObject({ status: 404, code: "not_found", message: "Nope" });
  });
  test("204 resolves to undefined", async () => {
    server.use(http.delete("/api/x", () => new HttpResponse(null, { status: 204 })));
    await expect(api.del("/x")).resolves.toBeUndefined();
  });
  test("sends JSON body with credentials and serializes query params", async () => {
    let seen: { url: string; body: unknown; ct: string | null } | undefined;
    server.use(
      http.post("/api/y", async ({ request }) => {
        seen = { url: request.url, body: await request.json(), ct: request.headers.get("content-type") };
        return HttpResponse.json({ ok: true });
      }),
    );
    await expect(api.post("/y", { a: 1 })).resolves.toEqual({ ok: true });
    expect(seen).toMatchObject({ body: { a: 1 }, ct: "application/json" });
    server.use(http.get("/api/z", ({ request }) => HttpResponse.json({ q: request.url.split("?")[1] })));
    await expect(api.get("/z", { date: "2026-12-14", skip: undefined })).resolves.toEqual({ q: "date=2026-12-14" });
  });
  test("network failure becomes ApiError status 0", async () => {
    server.use(http.get("/api/n", () => HttpResponse.error()));
    const err = await api.get("/n").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 0, code: "network" });
  });
  test("error details are kept", async () => {
    server.use(
      http.post("/api/auth/unlock", () =>
        HttpResponse.json(
          { error: { code: "wrong_pin", message: "Wrong PIN", details: { attempts_left: 4 } } },
          { status: 401 },
        ),
      ),
    );
    await expect(api.post("/auth/unlock", { pin: "0" })).rejects.toMatchObject({ details: { attempts_left: 4 } });
  });
});
