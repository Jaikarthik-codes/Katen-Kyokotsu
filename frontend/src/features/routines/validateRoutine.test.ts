import { expect, test } from "vitest";
import type { RoutineInput } from "../../api/types";
import { cleanRoutine, validateRoutine } from "./validateRoutine";

const BASE: RoutineInput = { name: "Read", type: "check", schedule_type: "daily" };

test("valid check routine has no errors", () => {
  expect(validateRoutine(BASE)).toEqual({});
});
test("name is required and at most 80 characters", () => {
  expect(validateRoutine({ ...BASE, name: "  " }).name).toBeDefined();
  expect(validateRoutine({ ...BASE, name: "x".repeat(81) }).name).toBeDefined();
});
test("count needs a target", () => {
  expect(validateRoutine({ ...BASE, type: "count", target_count: null }).target_count).toBeDefined();
  expect(validateRoutine({ ...BASE, type: "count", target_count: 1001 }).target_count).toBeDefined();
  expect(validateRoutine({ ...BASE, type: "count", target_count: 8 })).toEqual({});
});
test("duration needs minutes 1-1440 and time needs a time", () => {
  expect(validateRoutine({ ...BASE, type: "duration", target_minutes: 0 }).target_minutes).toBeDefined();
  expect(validateRoutine({ ...BASE, type: "time", target_time: null }).target_time).toBeDefined();
});
test("description is at most 500 characters once trimmed", () => {
  expect(validateRoutine({ ...BASE, description: "x".repeat(501) }).description).toBeDefined();
  expect(validateRoutine({ ...BASE, description: ` ${"x".repeat(500)} ` })).toEqual({});
});
test("unit is at most 20 characters", () => {
  expect(validateRoutine({ ...BASE, type: "count", target_count: 2, unit: "x".repeat(21) }).unit).toBeDefined();
});
test("chosen days need at least one day", () => {
  expect(validateRoutine({ ...BASE, schedule_type: "weekdays", weekdays: [] }).weekdays).toBeDefined();
  expect(validateRoutine({ ...BASE, schedule_type: "weekdays", weekdays: [0] })).toEqual({});
});
test("times per week must be 1-7", () => {
  expect(validateRoutine({ ...BASE, schedule_type: "times_per_week", times_per_week: 8 }).times_per_week).toBeDefined();
  expect(validateRoutine({ ...BASE, schedule_type: "times_per_week", times_per_week: 3 })).toEqual({});
});
test("cleanRoutine nulls the other targets and the stale schedule field", () => {
  const out = cleanRoutine({
    ...BASE,
    type: "count",
    target_count: 8,
    target_minutes: 5,
    target_time: "07:00",
    schedule_type: "daily",
    weekdays: [1],
    times_per_week: 3,
  });
  expect(out).toMatchObject({ target_count: 8, target_minutes: null, target_time: null, weekdays: null, times_per_week: null });
});
