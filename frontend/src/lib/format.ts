const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

export function timeAgo(date: string): string {
  const seconds = (Date.parse(date) - Date.now()) / 1000;
  const minutes = seconds / 60;
  const hours = minutes / 60;
  const days = hours / 24;

  if (Math.abs(minutes) < 1) return "just now";
  if (Math.abs(hours) < 1) return relative.format(Math.round(minutes), "minute");
  if (Math.abs(days) < 1) return relative.format(Math.round(hours), "hour");
  if (Math.abs(days) < 30) return relative.format(Math.round(days), "day");
  return new Date(date).toLocaleDateString("en", { day: "numeric", month: "short", year: "numeric" });
}

export function duration(start: string, end: string): string {
  return formatSeconds((Date.parse(end) - Date.parse(start)) / 1000);
}

export function formatSeconds(value: number): string {
  const seconds = Math.round(value);
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

// "1 problem", "2 problems"
export function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 5 || hour >= 18) return "Good evening";
  return hour < 12 ? "Good morning" : "Good afternoon";
}

export function shortSha(sha: string): string {
  return sha.slice(0, 7);
}
