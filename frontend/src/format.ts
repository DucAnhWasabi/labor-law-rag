/** "2026-12-28" -> "28/12/2026" */
export const vnDate = (iso: string): string => iso.slice(0, 10).split("-").reverse().join("/");

/** "2026-12-28" -> "28 tháng 12 năm 2026": cannot be misread as month first. */
export function vnLongDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} tháng ${m} năm ${y}`;
}

/** Today in Vietnam as YYYY-MM-DD, whatever the time zone of the device. */
export const todayVn = (): string =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Ho_Chi_Minh" }).format(new Date());

export const vnTime = (iso: string): string =>
  new Intl.DateTimeFormat("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(new Date(iso));

export function waitText(seconds: number): string {
  if (seconds < 90) return `${seconds} giây`;
  if (seconds < 90 * 60) return `${Math.ceil(seconds / 60)} phút`;
  return `${Math.ceil(seconds / 3600)} giờ`;
}
