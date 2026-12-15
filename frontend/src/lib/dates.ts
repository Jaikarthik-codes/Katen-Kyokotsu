// All "YYYY-MM-DD" math happens in UTC so the device timezone never matters.

function parse(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

function format(d: Date): string {
  return d.toISOString().slice(0, 10);
}

export function addDays(iso: string, n: number): string {
  const d = parse(iso);
  d.setUTCDate(d.getUTCDate() + n);
  return format(d);
}

/** Monday = 0 ... Sunday = 6 */
export function weekdayOf(iso: string): number {
  return (parse(iso).getUTCDay() + 6) % 7;
}

export function formatLong(iso: string): string {
  const d = parse(iso);
  const part = (opts: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat("en-GB", { ...opts, timeZone: "UTC" }).format(d);
  return `${part({ weekday: "long" })}, ${d.getUTCDate()} ${part({ month: "long" })}`;
}

/** Inclusive list of dates from `from` to `to`; empty when from > to. */
export function isoRange(from: string, to: string): string[] {
  const out: string[] = [];
  for (let d = from; d <= to; d = addDays(d, 1)) out.push(d);
  return out;
}

/** Current "HH:MM" in an IANA time zone (for reminder/summary hints, never for data dates). */
export function nowInZone(tz: string): string {
  return new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(
    new Date(),
  );
}
