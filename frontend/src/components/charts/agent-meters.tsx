import { AGENT_ICONS } from "@/components/review/labels";
import { AGENTS, type AgentCounts } from "@/lib/stats";
import { cn } from "@/lib/utils";

const TICKS = 24;

// how many of the problems each agent found
export function AgentMeters({ counts }: { counts: AgentCounts }) {
  const total = counts.security + counts.correctness + counts.testing;

  return (
    <ul className="flex flex-1 flex-col justify-around gap-5">
      {AGENTS.map((agent) => {
        const Icon = AGENT_ICONS[agent];
        const share = total ? counts[agent] / total : 0;
        return (
          <li key={agent} className="flex items-center gap-3.5">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent-soft text-accent-strong">
              <Icon className="size-5" strokeWidth={1.75} />
            </span>
            <div className="min-w-0 flex-1">
              <p className="flex justify-between">
                <span className="font-medium capitalize">{agent}</span>
                <span>
                  <span className="font-semibold">{counts[agent]}</span>
                  <span className="ml-1.5 text-sm text-ink-muted">{Math.round(share * 100)}%</span>
                </span>
              </p>
              <div aria-hidden className="mt-1.5 flex gap-[3px]">
                {Array.from({ length: TICKS }, (_, i) => (
                  <span
                    key={i}
                    className={cn("h-3 flex-1 rounded-full", i < Math.round(share * TICKS) ? "bg-accent" : "bg-hover")}
                  />
                ))}
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
