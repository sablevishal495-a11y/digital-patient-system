const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

const parts = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Kolkata",
  day: "numeric",
  month: "numeric",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function read(iso: string): Record<string, string> {
  return Object.fromEntries(parts.formatToParts(new Date(iso)).map((p) => [p.type, p.value]));
}

/** `14 Jul 2026`, the same in every language, so that a date can never be misread. */
export function formatDate(iso: string): string {
  const p = read(iso);
  return `${Number(p.day)} ${MONTHS[Number(p.month) - 1]} ${p.year}`;
}

/** `14 Jul 2026, 15:05`, always India time. */
export function formatDateTime(iso: string): string {
  const p = read(iso);
  return `${formatDate(iso)}, ${p.hour}:${p.minute}`;
}
