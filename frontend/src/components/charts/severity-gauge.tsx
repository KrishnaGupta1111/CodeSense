import { SEVERITY_COLORS } from "@/components/review/labels";
import { problemCount, SEVERITIES, type SeverityCounts } from "@/lib/stats";
import { cn } from "@/lib/utils";

const RADIUS = 80;
const LENGTH = Math.PI * RADIUS; // half a circle
const GAP = 4;
const ARC = `M 20 100 A ${RADIUS} ${RADIUS} 0 0 1 180 100`;
const STROKES = { high: "stroke-high", medium: "stroke-medium", low: "stroke-low" };

// half a ring, split by severity, with the total in the middle
export function SeverityGauge({ counts }: { counts: SeverityCounts }) {
  const total = problemCount(counts);
  const shown = SEVERITIES.filter((severity) => counts[severity] > 0);
  const usable = LENGTH - GAP * (shown.length - 1);

  const arcs = shown.map((severity, i) => {
    const before = shown.slice(0, i).reduce((sum, s) => sum + counts[s], 0);
    return { severity, length: (counts[severity] / total) * usable, start: (before / total) * usable + GAP * i };
  });

  return (
    <div>
      <div className="relative mx-auto max-w-60">
        <svg viewBox="0 0 200 110" fill="none" strokeWidth="16" aria-hidden>
          <path d={ARC} className="stroke-hover" />
          {arcs.length > 0 && <path d={ARC} className="stroke-surface" strokeWidth="17" />}
          {arcs.map(({ severity, length, start }) => (
            <path
              key={severity}
              d={ARC}
              className={STROKES[severity]}
              strokeDasharray={`${length} ${LENGTH * 2}`}
              strokeDashoffset={-start}
            />
          ))}
        </svg>
        <p className="absolute inset-x-0 bottom-0 text-center">
          <span className="block text-4xl leading-none font-semibold tracking-tight">{total}</span>
          <span className="mt-1 block text-sm text-ink-muted">{total === 1 ? "problem" : "problems"}</span>
        </p>
      </div>
      <dl className="mt-6 grid grid-cols-3 divide-x divide-line">
        {SEVERITIES.map((severity) => (
          <div key={severity} className="flex flex-col items-center">
            <dt className="flex items-center gap-1.5 text-sm text-ink-muted capitalize">
              <span className={cn("size-2.5 rounded-[3px]", SEVERITY_COLORS[severity])} />
              {severity}
            </dt>
            <dd className="text-xl font-semibold">{counts[severity]}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
