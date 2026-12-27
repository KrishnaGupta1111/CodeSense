import { AGENT_ICONS, AgentLabel, SeverityPill } from "@/components/review/labels";
import { CodeBlock } from "@/components/ui/code-block";
import type { Finding } from "@/lib/api";

// looks like a comment on github: the agent on the left, what it says on the right
export function FindingCard({ finding, location }: { finding: Finding; location?: string }) {
  const Icon = AGENT_ICONS[finding.agent];
  return (
    <article className="flex gap-3">
      <span className="hidden size-9 shrink-0 place-items-center rounded-full border border-line bg-surface text-ink-muted sm:grid">
        <Icon className="size-4.5" strokeWidth={1.75} />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex min-h-9 flex-wrap items-center gap-x-3 gap-y-1">
          <AgentLabel agent={finding.agent} iconClass="sm:hidden" />
          <SeverityPill severity={finding.severity} />
          {location && <span className="font-mono text-xs break-all text-ink-faint sm:ml-auto">{location}</span>}
        </div>
        <h3 className="mt-1 text-lg leading-6 font-semibold tracking-tight">{withCode(finding.title)}</h3>
        <p className="mt-1.5 max-w-[75ch] text-ink-muted">{withCode(finding.explanation)}</p>
        {finding.suggested_fix.trim() && (
          <div className="mt-4">
            <CodeBlock
              title={finding.agent === "testing" ? "Suggested test" : "Suggested fix"}
              code={finding.suggested_fix}
              path={finding.file_path}
            />
          </div>
        )}
      </div>
    </article>
  );
}

// the agents write code words in `backticks`
function withCode(text: string): React.ReactNode[] {
  return text.split(/`([^`]+)`/).map((part, i) =>
    i % 2 === 0 ? (
      part
    ) : (
      <code key={i} className="rounded-md bg-hover px-1.5 py-0.5 font-mono text-[0.88em] break-words text-ink">
        {part}
      </code>
    ),
  );
}
