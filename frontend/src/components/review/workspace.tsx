"use client";

import { CircleCheck, FileCode, FileX, GitCommitHorizontal } from "lucide-react";
import Link from "next/link";
import { useEffect, useEffectEvent, useState } from "react";
import type { ViewType } from "react-diff-view";

import { ChangeCount, DiffFile, fileId, findingId, InlineFinding } from "@/components/review/diff-file";
import { AGENT_ICONS, SEVERITY_COLORS } from "@/components/review/labels";
import { Card } from "@/components/ui/card";
import { Message } from "@/components/ui/message";
import { Segmented } from "@/components/ui/segmented";
import { Skeleton } from "@/components/ui/skeleton";
import type { Review, ReviewFile } from "@/lib/api";
import { plural, shortSha } from "@/lib/format";
import type { IndexedFinding } from "@/lib/diff";
import { useReviewFiles } from "@/lib/queries";
import { countFindings, SEVERITIES } from "@/lib/stats";
import { cn } from "@/lib/utils";

const VIEWS: { value: ViewType; label: string }[] = [
  { value: "unified", label: "Unified" },
  { value: "split", label: "Split" },
];

// the finished review: findings and files on the left, the code on the right
export function Workspace({ review }: { review: Review }) {
  const { data, isPending } = useReviewFiles(String(review.id));
  const [view, setView] = useState<ViewType>("unified");
  const [active, setActive] = useState<number | null>(null);

  const findings: IndexedFinding[] = review.findings.map((finding, index) => ({ index, finding }));
  const reviewed = data?.files.filter((file) => file.patch) ?? [];
  const skipped = data?.files.filter((file) => !file.patch) ?? [];
  // no diff to put them in: github didn't answer, or the file isn't part of it
  const homeless = findings.filter(({ finding }) => !reviewed.some((file) => file.path === finding.file_path));

  function open(index: number) {
    setActive(index);
    document.getElementById(findingId(index))?.scrollIntoView({ block: "center", behavior: "smooth" });
  }

  const onKey = useEffectEvent((event: KeyboardEvent) => {
    const typing = event.target instanceof HTMLElement && event.target.closest("input, textarea, [role=menu]");
    if (typing || event.ctrlKey || event.metaKey || event.altKey || findings.length === 0) return;
    if (event.key === "j") open(active === null ? 0 : Math.min(active + 1, findings.length - 1));
    if (event.key === "k") open(active === null ? 0 : Math.max(active - 1, 0));
  });

  useEffect(() => {
    const listener = (event: KeyboardEvent) => onKey(event);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);

  return (
    <>
      {reviewed.length > 0 && (
        <div className="mt-6 flex min-h-10 items-center justify-between gap-3">
          <h2 className="text-xl font-semibold tracking-tight">{plural(reviewed.length, "changed file")}</h2>
          <div className="flex items-center gap-5">
            {findings.length > 1 && (
              <p className="hidden text-sm text-ink-faint xl:block">
                <Key>J</Key> next, <Key>K</Key> previous
              </p>
            )}
            {/* side by side needs a wide screen */}
            <Segmented
              label="Diff view"
              options={VIEWS}
              value={view}
              onChange={setView}
              className="hidden lg:inline-flex"
            />
          </div>
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 items-start gap-4 xl:grid-cols-[20rem_minmax(0,1fr)]">
        <Card className="xl:sticky xl:top-4 xl:max-h-[calc(100dvh-2rem)] xl:overflow-y-auto">
          <FindingList findings={findings} active={active} onOpen={open} />
          {reviewed.length > 0 && <FileList files={reviewed} />}
          {skipped.length > 0 && <SkippedList files={skipped} />}
        </Card>

        <div className="min-w-0 space-y-4">
          {data?.outdated && (
            <Card className="flex flex-wrap items-center gap-x-3 gap-y-1 px-5 py-3.5">
              <GitCommitHorizontal className="size-5 text-medium" />
              <p className="flex-1">
                This pull request has newer commits. You&apos;re looking at{" "}
                <span className="font-mono text-sm">{shortSha(review.head_sha)}</span>, the one that was reviewed.
              </p>
              <Link href={`/repos/${review.repo}`} className="font-medium text-accent-strong hover:underline">
                Pull requests
              </Link>
            </Card>
          )}

          {isPending && (
            <div role="status" aria-label="Loading the code">
              <Skeleton className="h-96 rounded-2xl" />
            </div>
          )}

          {!isPending && !data && (
            <Card className="px-5 py-3.5 text-ink-muted">
              Couldn&apos;t load the code from GitHub{findings.length > 0 && ", so here are the findings without it"}.
            </Card>
          )}

          {data && reviewed.length === 0 && (
            <Card>
              <Message icon={FileX} title="Nothing to review">
                Every changed file was skipped, so no agent ran.
              </Message>
            </Card>
          )}

          {!isPending &&
            homeless.map((item) => (
              <Card key={item.index} className="p-3">
                <InlineFinding
                  item={item}
                  active={item.index === active}
                  location={`${item.finding.file_path}:${item.finding.line}`}
                />
              </Card>
            ))}

          {reviewed.map((file) => {
            const inFile = findings.filter(({ finding }) => finding.file_path === file.path);
            return (
              <DiffFile
                key={file.path}
                file={file}
                findings={inFile}
                active={inFile.some(({ index }) => index === active) ? active : null}
                view={view}
                href={`https://github.com/${review.repo}/blob/${review.head_sha}/${file.path}`}
              />
            );
          })}
        </div>
      </div>
    </>
  );
}

function FindingList({
  findings,
  active,
  onOpen,
}: {
  findings: IndexedFinding[];
  active: number | null;
  onOpen: (index: number) => void;
}) {
  if (findings.length === 0) {
    return (
      <div className="flex items-center gap-3 p-5">
        <CircleCheck className="size-6 shrink-0 text-ok" />
        <div>
          <h2 className="text-lg font-semibold tracking-tight">No problems found</h2>
          <p className="text-sm text-ink-muted">The agents had nothing to report.</p>
        </div>
      </div>
    );
  }

  const { severities } = countFindings(findings.map(({ finding }) => finding));
  return (
    <section>
      <div className="px-5 pt-5">
        <h2 className="flex items-baseline gap-2">
          <span className="text-3xl font-semibold tracking-tight">{findings.length}</span>
          <span className="text-ink-muted">{findings.length === 1 ? "problem" : "problems"}</span>
        </h2>
        <div aria-hidden className="mt-3 flex h-2 gap-0.5 overflow-hidden rounded-full">
          {SEVERITIES.map(
            (severity) =>
              severities[severity] > 0 && (
                <span key={severity} className={SEVERITY_COLORS[severity]} style={{ flexGrow: severities[severity] }} />
              ),
          )}
        </div>
        <ul className="mt-2.5 flex flex-wrap gap-x-4 text-sm text-ink-muted">
          {SEVERITIES.filter((severity) => severities[severity] > 0).map((severity) => (
            <li key={severity} className="flex items-center gap-1.5">
              <span className={cn("size-2 rounded-full", SEVERITY_COLORS[severity])} />
              {severities[severity]} {severity}
            </li>
          ))}
        </ul>
      </div>

      <ol className="mt-3 space-y-0.5 px-3 pb-3">
        {findings.map(({ index, finding }) => {
          const Icon = AGENT_ICONS[finding.agent];
          return (
            <li key={index}>
              <button
                type="button"
                onClick={() => onOpen(index)}
                aria-current={index === active || undefined}
                className={cn(
                  "flex w-full gap-3 rounded-xl px-2 py-2.5 text-left transition-colors hover:bg-raised",
                  index === active && "bg-accent-soft hover:bg-accent-soft",
                )}
              >
                <span className={cn("mt-1.5 size-2.5 shrink-0 rounded-full", SEVERITY_COLORS[finding.severity])}>
                  <span className="sr-only">{finding.severity}</span>
                </span>
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-2 text-sm leading-5 font-medium">
                    {finding.title.replaceAll("`", "")}
                  </span>
                  <span className="mt-1 flex items-center gap-1.5 text-xs text-ink-muted">
                    <Icon className="size-3.5 shrink-0" aria-label={`${finding.agent} agent`} />
                    <span className="truncate font-mono">
                      {finding.file_path.split("/").pop()}:{finding.line}
                    </span>
                  </span>
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function Key({ children }: { children: React.ReactNode }) {
  return <kbd className="rounded-md border border-line-strong bg-raised px-1.5 py-0.5 font-mono">{children}</kbd>;
}

function FileList({ files }: { files: ReviewFile[] }) {
  return (
    <section className="border-t border-line p-3">
      <h2 className="px-2 pt-1 pb-1.5 text-sm text-ink-faint">Files</h2>
      <ul>
        {files.map((file) => (
          <li key={file.path}>
            <button
              type="button"
              title={file.path}
              onClick={() => document.getElementById(fileId(file.path))?.scrollIntoView({ behavior: "smooth" })}
              className="flex w-full items-center gap-2.5 rounded-xl px-2 py-2 text-left transition-colors hover:bg-raised"
            >
              <FileCode className="size-4 shrink-0 text-ink-faint" strokeWidth={1.75} />
              <span className="min-w-0 flex-1 truncate text-sm">{file.path}</span>
              <ChangeCount file={file} />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

function SkippedList({ files }: { files: ReviewFile[] }) {
  return (
    <section className="border-t border-line p-3">
      <h2 className="px-2 pt-1 pb-1.5 text-sm text-ink-faint">Not reviewed</h2>
      <ul>
        {files.map((file) => (
          <li
            key={file.path}
            title={file.path}
            className="flex items-center gap-2.5 px-2 py-1.5 text-sm text-ink-muted"
          >
            <FileX className="size-4 shrink-0 text-ink-faint" strokeWidth={1.75} />
            <span className="min-w-0 flex-1 truncate">{file.path}</span>
            <span className="max-w-[45%] shrink-0 truncate text-xs text-ink-faint">{file.skipped}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
