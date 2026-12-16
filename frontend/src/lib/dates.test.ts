import { describe, expect, test } from "vitest";
import { addDays, formatLong, isoRange, nowInZone, weekdayOf } from "./dates";

describe("dates", () => {
  test("addDays, weekdayOf, formatLong", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
    expect(weekdayOf("2026-12-14")).toBe(0);
    expect(weekdayOf("2026-12-20")).toBe(6);
    expect(formatLong("2026-12-14")).toBe("Monday, 14 December");
  });
  test("isoRange is inclusive", () => {
    expect(isoRange("2026-12-30", "2027-01-02")).toEqual(["2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02"]);
    expect(isoRange("2026-12-14", "2026-12-14")).toEqual(["2026-12-14"]);
    expect(isoRange("2026-12-15", "2026-12-14")).toEqual([]);
  });
  test("nowInZone formats HH:MM in the zone", () => {
    expect(nowInZone("Asia/Kolkata")).toMatch(/^\d{2}:\d{2}$/);
  });
});
