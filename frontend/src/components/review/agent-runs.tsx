import { ChevronDown, LoaderCircle, Search } from "lucide-react";
import { Fragment, useState } from "react";

import { AGENT_ICONS } from "@/components/review/labels";
import { Card } from "@/components/ui/card";
import type { AgentRun, Review } from "@/lib/api";
import { plural } from "@/lib/format";
import { cn } from "@/lib/utils";

const MAX_NAMES = 3;

// what each agent did: live while the review runs, a summary afterwards
export function AgentRuns({ review }: { review: Review }) {
  const [open, setOpen] = useState(false);
  // reviews from before we saved this have no runs, and nothing ran if every file was skipped
  if (review.agents.every((run) => run.status === "skipped")) return null;

  // once it's done the findings matter most, so the searches are one click away
  const done = review.status === "completed";
  const searched = review.agents.some((run) => run.searches.length > 0);

  return (
    <Card className="mt-4">
      <div className="grid grid-cols-1 divide-y divide-line lg:grid-cols-3 lg:divide-x lg:divide-y-0">
        {review.agents.map((run) => {
          const Icon = AGENT_ICONS[run.agent];
          const off = run.status === "skipped" || run.status === "pending";
          return (
            <div key={run.agent} className="min-w-0 p-5">
              <div className="flex items-center gap-3">
                <span
                  className={cn(
                    "grid size-10 shrink-0 place-items-center rounded-xl",
                    off ? "bg-raised text-ink-faint" : "bg-accent-soft text-accent-strong",
                  )}
                >
                  <Icon className="size-5" strokeWidth={1.75} />
                </span>
                <div className="min-w-0">
                  <h2 className="leading-5 font-semibold capitalize">{run.agent}</h2>
                  <p className="mt-0.5 flex items-center gap-1.5 text-sm text-ink-muted">
                    {run.status === "running" && <LoaderCircle className="size-3.5 animate-spin text-accent" />}
                    {statusText(run, review)}
                  </p>
                </div>
              </div>
              {(!done || open) && run.searches.length > 0 && <Searches searches={run.searches} />}
            </div>
          );
        })}
      </div>
      {done && searched && (
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="flex w-full items-center justify-center gap-1.5 rounded-b-2xl border-t border-line py-2.5 text-sm font-medium text-accent-strong transition-colors hover:bg-raised"
        >
          {open ? "Hide what they searched for" : "Show what they searched for"}
          <ChevronDown className={cn("size-4 transition-transform", open && "rotate-180")} />
        </button>
      )}
    </Card>
  );
}

function Searches({ searches }: { searches: AgentRun["searches"] }) {
  return (
    <ul className="mt-4 space-y-2.5">
      {searches.map(({ query, found }, i) => (
        <li key={i} className="flex gap-3">
          {/* as wide as the agent's icon, so the text lines up with its name */}
          <span className="flex w-10 shrink-0 justify-center pt-0.5">
            <Search className="size-4 text-ink-faint" strokeWidth={1.75} />
          </span>
          <div className="min-w-0 text-sm">
            <p className="wrap-anywhere">Searched for “{query}”</p>
            <p className="mt-0.5 wrap-anywhere text-ink-muted">
              {found.length === 0 ? (
                "Nothing new found"
              ) : (
                <>
                  Found{" "}
                  {found.slice(0, MAX_NAMES).map((name, i) => (
                    <Fragment key={i}>
                      {i > 0 && ", "}
                      <span className="font-mono text-[13px]">{name}</span>
                    </Fragment>
                  ))}
                  {found.length > MAX_NAMES && ` and ${found.length - MAX_NAMES} more`}
                </>
              )}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

function statusText(run: AgentRun, review: Review) {
  switch (run.status) {
    case "pending":
      return "Waiting to start";
    case "running":
      return run.searches.length > 0 ? "Looking through the code" : "Reading the changes";
    case "skipped":
      return "Skipped, no code to test";
    case "failed":
      return "Failed";
    case "stopped":
      return "Stopped before it was done";
    case "completed":
      return foundText(run, review);
  }
}

function foundText(run: AgentRun, review: Review) {
  const found = run.findings_count ?? 0;
  if (found === 0) return "No problems found";

  // a problem that two agents found is only listed once
  const listed = review.findings.filter((finding) => finding.agent === run.agent).length;
  const repeated = review.status === "completed" ? found - listed : 0;
  const text = `Found ${plural(found, "problem")}`;
  if (repeated === 0) return text;
  return repeated === found ? `${text}, also found by another agent` : `${text}, ${repeated} already listed`;
}
