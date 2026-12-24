import { AgentLabel, SeverityPill } from "@/components/review/labels";
import { CodeBlock } from "@/components/ui/code-block";
import type { Finding } from "@/lib/api";

export function FindingCard({ finding, href }: { finding: Finding; href?: string }) {
  return (
    <article className="p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <SeverityPill severity={finding.severity} />
        <AgentLabel agent={finding.agent} />
        {href && (
          <a
            href={href}
            target="_blank"
            rel="noreferrer"
            className="rounded-full bg-raised px-3 py-1 font-mono text-xs break-all text-ink-muted hover:bg-accent-soft hover:text-accent-strong sm:ml-auto"
          >
            {finding.file_path}:{finding.line}
          </a>
        )}
      </div>
      <h3 className="mt-3 text-lg leading-6 font-semibold tracking-tight">{finding.title}</h3>
      <p className="mt-1.5 max-w-[75ch] text-ink-muted">{finding.explanation}</p>
      {finding.suggested_fix.trim() && (
        <div className="mt-4">
          <CodeBlock
            title={finding.agent === "testing" ? "Suggested test" : "Suggested fix"}
            code={finding.suggested_fix}
          />
        </div>
      )}
    </article>
  );
}
