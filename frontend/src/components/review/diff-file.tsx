"use client";

import { memo, useMemo } from "react";
import { Decoration, Diff, getChangeKey, Hunk, type ViewType } from "react-diff-view";
import "react-diff-view/style/index.css";

import { FindingCard } from "@/components/review/finding-card";
import { Card } from "@/components/ui/card";
import type { ReviewFile } from "@/lib/api";
import { changeKeyOf, colorHunks, parsePatch, type IndexedFinding } from "@/lib/diff";
import { cn } from "@/lib/utils";

// one changed file, with every finding right under its line
export const DiffFile = memo(function DiffFile({
  file,
  findings,
  active,
  view,
  href,
}: {
  file: ReviewFile;
  findings: IndexedFinding[];
  active: number | null; // index of the selected finding, if it is in this file
  view: ViewType;
  href: string;
}) {
  const hunks = useMemo(() => parsePatch(file), [file]);
  const tokens = useMemo(() => colorHunks(hunks, file.path), [hunks, file.path]);

  // two findings can be on the same line, but a line has room for one widget, so group them
  const byLine: Record<string, IndexedFinding[]> = {};
  const outside: IndexedFinding[] = [];
  for (const item of findings) {
    const key = changeKeyOf(hunks, item.finding.line);
    if (key) (byLine[key] ??= []).push(item);
    else outside.push(item);
  }

  const widgets = Object.fromEntries(
    Object.entries(byLine).map(([key, items]) => [
      key,
      <div key={key} className="space-y-3 border-y border-line bg-surface p-3 font-sans text-base">
        {items.map((item) => (
          <InlineFinding key={item.index} item={item} active={item.index === active} />
        ))}
      </div>,
    ]),
  );

  return (
    <Card id={fileId(file.path)} className="scroll-mt-20 overflow-hidden lg:scroll-mt-4">
      <header className="flex items-center justify-between gap-4 px-4 py-3 sm:px-5">
        <a
          href={href}
          target="_blank"
          rel="noreferrer"
          className="min-w-0 font-mono text-sm font-medium break-all hover:text-accent-strong hover:underline"
        >
          {file.path}
        </a>
        <ChangeCount file={file} />
      </header>

      {outside.length > 0 && (
        <div className="space-y-3 border-t border-line p-3">
          {outside.map((item) => (
            <InlineFinding key={item.index} item={item} active={item.index === active} location={`line ${item.finding.line}, not in this diff`} />
          ))}
        </div>
      )}

      <Diff
        viewType={view}
        diffType={file.status === "added" ? "add" : "modify"}
        hunks={hunks}
        tokens={tokens}
        widgets={widgets}
        generateLineClassName={({ changes, defaultGenerate }) => {
          const found = changes.flatMap((change) => (change ? (byLine[getChangeKey(change)] ?? []) : []));
          // the list is sorted by severity, so the first one decides the color
          return cn(defaultGenerate(), found.length > 0 && `finding-line finding-${found[0].finding.severity}`);
        }}
      >
        {(hunks) =>
          hunks.flatMap((hunk) => [
            <Decoration key={`header-${hunk.content}`}>
              <p className="truncate border-y border-line px-4 py-1 text-xs text-ink-faint sm:px-5">{hunk.content}</p>
            </Decoration>,
            <Hunk key={hunk.content} hunk={hunk} />,
          ])
        }
      </Diff>
    </Card>
  );
});

export function InlineFinding({
  item,
  active,
  location,
}: {
  item: IndexedFinding;
  active: boolean;
  location?: string;
}) {
  return (
    <div
      id={findingId(item.index)}
      className={cn(
        "finding scroll-my-24 rounded-xl border border-line bg-raised p-4 transition-colors",
        active && "border-accent bg-accent-soft",
      )}
    >
      <FindingCard finding={item.finding} location={location} />
    </div>
  );
}

export function ChangeCount({ file }: { file: ReviewFile }) {
  return (
    <span className="flex shrink-0 gap-2 font-mono text-xs">
      <span className="text-ok-ink">+{file.additions}</span>
      <span className="text-high-ink">−{file.deletions}</span>
    </span>
  );
}

export function fileId(path: string): string {
  return `file-${path}`;
}

export function findingId(index: number): string {
  return `finding-${index}`;
}
