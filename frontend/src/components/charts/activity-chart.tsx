"use client";

import { useState } from "react";

import { SEVERITY_COLORS } from "@/components/review/labels";
import { plural } from "@/lib/format";
import { problemCount, SEVERITIES, type problemsPerDay } from "@/lib/stats";
import { cn } from "@/lib/utils";

type Day = ReturnType<typeof problemsPerDay>[number];

function dayLabel(date: Date): string {
  return date.toLocaleDateString("en", { day: "numeric", month: "short" });
}

// round steps, so the axis reads 0 2 4 6 and not 0 1.75 3.5
function axisTicks(max: number): number[] {
  const step = [1, 2, 5, 10, 20, 50, 100].find((s) => max / s <= 4) ?? 200;
  const count = Math.max(Math.ceil(max / step), 2);
  return Array.from({ length: count + 1 }, (_, i) => i * step);
}

// one column per day, split by severity
export function ActivityChart({ days }: { days: Day[] }) {
  const [hovered, setHovered] = useState<number | null>(null);
  const ticks = axisTicks(Math.max(...days.map((day) => problemCount(day.counts))));
  const top = ticks[ticks.length - 1];
  const labelEvery = Math.ceil(days.length / 7);
  const active = hovered === null ? null : days[hovered];

  return (
    <figure>
      <div aria-hidden className="flex gap-3">
        <div className="relative h-52 w-5 shrink-0 text-right text-xs text-ink-faint tabular-nums">
          {ticks.map((tick) => (
            <span key={tick} className="absolute right-0 translate-y-1/2" style={{ bottom: `${(tick / top) * 100}%` }}>
              {tick}
            </span>
          ))}
        </div>

        <div className="min-w-0 flex-1">
          <div className="relative h-52" onPointerLeave={() => setHovered(null)}>
            {ticks.map((tick) => (
              <div
                key={tick}
                className={cn("absolute inset-x-0 border-t border-line", tick === 0 && "border-line-strong")}
                style={{ bottom: `${(tick / top) * 100}%` }}
              />
            ))}
            <div className="absolute inset-0 flex">
              {days.map((day, i) => (
                <div
                  key={day.date.toISOString()}
                  onPointerEnter={() => setHovered(i)}
                  className={cn("flex flex-1 justify-center rounded-t-lg px-px", hovered === i && "bg-accent/6")}
                >
                  <div className="flex w-full max-w-6 origin-bottom animate-grow flex-col justify-end gap-0.5 self-stretch">
                    {/* most severe at the bottom, where the columns are easiest to compare */}
                    {[...SEVERITIES].reverse().map(
                      (severity) =>
                        day.counts[severity] > 0 && (
                          <div
                            key={severity}
                            className={cn("first:rounded-t", SEVERITY_COLORS[severity])}
                            style={{ height: `${(day.counts[severity] / top) * 100}%` }}
                          />
                        ),
                    )}
                  </div>
                </div>
              ))}
            </div>

            {active && hovered !== null && (
              <div
                className="pointer-events-none absolute top-0 z-10 w-40 rounded-xl border border-line bg-surface p-3 text-sm shadow-float"
                // on the left half the tooltip opens to the right, and the other way around
                style={
                  hovered < days.length / 2
                    ? { left: `calc(${((hovered + 1) / days.length) * 100}% + 8px)` }
                    : { right: `calc(${((days.length - hovered) / days.length) * 100}% + 8px)` }
                }
              >
                <p className="font-semibold">{dayLabel(active.date)}</p>
                <p className="mb-1.5 text-xs text-ink-muted">{plural(active.reviews, "review")}</p>
                {SEVERITIES.map((severity) => (
                  <p key={severity} className="flex items-center gap-2 text-ink-muted capitalize">
                    <span className={cn("h-0.5 w-3 rounded-full", SEVERITY_COLORS[severity])} />
                    {severity}
                    <span className="ml-auto font-semibold text-ink">{active.counts[severity]}</span>
                  </p>
                ))}
              </div>
            )}
          </div>

          <div className="mt-2 flex text-xs text-ink-faint">
            {days.map((day, i) => (
              <span key={day.date.toISOString()} className="flex flex-1 justify-center whitespace-nowrap last:justify-end">
                {/* zero width, so a label can be wider than its column. the last one ends at the edge of the chart */}
                <span className={cn("flex w-0 justify-center", i === days.length - 1 && "justify-end")}>
                  {(days.length - 1 - i) % labelEvery === 0 && (i > 0 || labelEvery === 1) && dayLabel(day.date)}
                </span>
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* the same numbers for screen readers */}
      <table className="sr-only">
        <caption>Problems found per day</caption>
        <thead>
          <tr>
            <th>Day</th>
            {SEVERITIES.map((severity) => (
              <th key={severity}>{severity}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {days
            .filter((day) => day.reviews > 0)
            .map((day) => (
              <tr key={day.date.toISOString()}>
                <td>{dayLabel(day.date)}</td>
                {SEVERITIES.map((severity) => (
                  <td key={severity}>{day.counts[severity]}</td>
                ))}
              </tr>
            ))}
        </tbody>
      </table>
    </figure>
  );
}
