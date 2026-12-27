"use client";

import { CloudOff, GitPullRequest, SearchX } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Hero } from "@/components/hero";
import { GitHubMark } from "@/components/logo";
import { ReviewStatusLabel } from "@/components/review/status-label";
import { Button, buttonStyles } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Message } from "@/components/ui/message";
import { SkeletonRows } from "@/components/ui/skeleton";
import { ApiError, type PullRequest } from "@/lib/api";
import { plural, timeAgo } from "@/lib/format";
import { usePulls, useStartReview } from "@/lib/queries";

export function PullList() {
  const params = useParams<{ owner: string; repo: string }>();
  const repo = `${params.owner}/${params.repo}`;
  const { data: pulls, isPending, error, refetch } = usePulls(repo);
  const startReview = useStartReview(repo);

  return (
    <>
      <Hero
        crumbs={[{ label: "Repositories", href: "/repos" }]}
        title={params.repo}
        aside={
          <a href={`https://github.com/${repo}`} target="_blank" rel="noreferrer" className={buttonStyles("light", "self-start lg:self-center")}>
            <GitHubMark />
            Open on GitHub
          </a>
        }
      >
        {pulls ? plural(pulls.length, "open pull request") : "Open pull requests"}
      </Hero>

      <Card className="mt-4 overflow-hidden">
        {isPending && <SkeletonRows />}

        {/* a failed refresh keeps the old list on screen, so only complain when there is nothing to show */}
        {error && !pulls && <PullsError error={error} retry={refetch} />}

        {pulls?.length === 0 && (
          <Message icon={GitPullRequest} title="No open pull requests">
            Open one on GitHub and CodeSense reviews it by itself.
          </Message>
        )}

        <ul className="divide-y divide-line">
          {pulls?.map((pr) => (
            <PullRow
              key={pr.number}
              pr={pr}
              starting={startReview.isPending && startReview.variables === pr.number}
              disabled={startReview.isPending}
              onReview={() => startReview.mutate(pr.number)}
            />
          ))}
        </ul>
      </Card>
    </>
  );
}

function PullsError({ error, retry }: { error: Error; retry: () => void }) {
  if (error instanceof ApiError && error.status === 404) {
    return (
      <Message
        icon={SearchX}
        title="Repo not found"
        action={
          <Link href="/repos" className={buttonStyles()}>
            All repositories
          </Link>
        }
      >
        It doesn&apos;t exist, or you don&apos;t have access to it.
      </Message>
    );
  }
  return (
    <Message icon={CloudOff} title="Couldn't load pull requests" action={<Button onClick={retry}>Try again</Button>}>
      GitHub or the backend didn&apos;t answer.
    </Message>
  );
}

function PullRow({
  pr,
  starting,
  disabled,
  onReview,
}: {
  pr: PullRequest;
  starting: boolean;
  disabled: boolean;
  onReview: () => void;
}) {
  const last = pr.latest_review;
  // one review per commit: new commits, or a failed review, can be reviewed again
  const outdated = last !== null && last.head_sha !== pr.head_sha;
  const failed = last?.status === "failed" && !outdated;
  const canReview = last === null || outdated || failed;

  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4 transition-colors hover:bg-raised sm:px-6 lg:flex-nowrap">
      <span className="grid h-10 min-w-10 shrink-0 place-items-center rounded-xl bg-raised px-2 font-mono text-sm text-ink-muted">
        #{pr.number}
      </span>
      <div className="min-w-0 flex-1">
        <a href={pr.url} target="_blank" rel="noreferrer" className="block truncate font-medium hover:underline">
          {pr.title}
        </a>
        <p className="text-sm text-ink-muted">
          {pr.author} · updated {timeAgo(pr.updated_at)}
        </p>
      </div>
      <div className="flex w-full flex-wrap items-center justify-between gap-2 sm:pl-14 lg:w-auto lg:pl-0">
        <span className="flex lg:w-36">
          <ReviewStatusLabel status={last?.status} outdated={outdated} />
        </span>
        <div className="flex justify-end gap-2 lg:w-56">
          {last && last.status !== "failed" && (
            <Link href={`/reviews/${last.id}`} className={buttonStyles()}>
              {outdated ? "Last review" : "View review"}
            </Link>
          )}
          {canReview && (
            <Button variant={failed ? "secondary" : "primary"} onClick={onReview} disabled={disabled}>
              {starting ? "Starting…" : failed ? "Try again" : "Review"}
            </Button>
          )}
        </div>
      </div>
    </li>
  );
}
