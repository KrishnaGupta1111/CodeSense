"use client";

import { CircleCheck, CloudOff, LoaderCircle, SearchX, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { AgentMeters } from "@/components/charts/agent-meters";
import { SeverityGauge } from "@/components/charts/severity-gauge";
import { Hero } from "@/components/hero";
import { GitHubMark } from "@/components/logo";
import { FindingCard } from "@/components/review/finding-card";
import { SEVERITY_COLORS } from "@/components/review/labels";
import { Button, buttonStyles } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Message } from "@/components/ui/message";
import { Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { ApiError, type Review } from "@/lib/api";
import { duration, shortSha, timeAgo } from "@/lib/format";
import { isActive, useReview, useStartReview } from "@/lib/queries";
import { countFindings } from "@/lib/stats";
import { cn } from "@/lib/utils";

export function ReviewView() {
  const { id } = useParams<{ id: string }>();
  const { data: review, isPending, error, refetch } = useReview(id);

  if (isPending) {
    return (
      <>
        <Skeleton className="h-44 rounded-3xl" />
        <Card className="mt-4 overflow-hidden">
          <SkeletonRows />
        </Card>
      </>
    );
  }
  if (!review) return <LoadError error={error} retry={refetch} />;

  const [, repoName] = review.repo.split("/");
  const prUrl = `https://github.com/${review.repo}/pull/${review.pr_number}`;
  const githubUrl = review.github_review_id ? `${prUrl}#pullrequestreview-${review.github_review_id}` : prUrl;

  return (
    <>
      <Hero
        crumbs={[
          { label: "Repositories", href: "/repos" },
          { label: repoName, href: `/repos/${review.repo}` },
        ]}
        title={
          <>
            {review.pr_title} <span className="font-normal text-[#a9c6ff]">#{review.pr_number}</span>
          </>
        }
        aside={
          <a href={githubUrl} target="_blank" rel="noreferrer" className={buttonStyles("light", "self-start lg:self-center")}>
            <GitHubMark />
            {review.github_review_id ? "View on GitHub" : "Open pull request"}
          </a>
        }
      >
        <Facts review={review} />
      </Hero>

      {isActive(review.status) && (
        <Card className="mt-4">
          <Message icon={LoaderCircle} spin title="Reviewing the changes">
            This usually takes under a minute. You can leave this page, the review keeps running.
          </Message>
        </Card>
      )}
      {review.status === "failed" && <Failed review={review} />}
      {review.status === "completed" && review.findings.length === 0 && (
        <Card className="mt-4">
          <Message icon={CircleCheck} title="No problems found">
            The agents had nothing to report on this commit.
          </Message>
        </Card>
      )}
      {review.findings.length > 0 && <Results review={review} />}
    </>
  );
}

function LoadError({ error, retry }: { error: Error | null; retry: () => void }) {
  if (error instanceof ApiError && error.status < 500) {
    return (
      <Card>
        <Message
          icon={SearchX}
          title="Review not found"
          action={
            <Link href="/reviews" className={buttonStyles()}>
              All reviews
            </Link>
          }
        >
          It doesn&apos;t exist, or you don&apos;t have access to its repo.
        </Message>
      </Card>
    );
  }
  return (
    <Card>
      <Message icon={CloudOff} title="Couldn't load this review" action={<Button onClick={retry}>Try again</Button>}>
        GitHub or the backend didn&apos;t answer.
      </Message>
    </Card>
  );
}

function Facts({ review }: { review: Review }) {
  const facts = [
    `Commit ${shortSha(review.head_sha)}`,
    `${review.trigger === "webhook" ? "Started by GitHub" : "Started from the dashboard"} ${timeAgo(review.created_at)}`,
  ];
  if (review.status === "completed") {
    if (review.completed_at) facts.push(`Took ${duration(review.created_at, review.completed_at)}`);
    if (review.tokens_used) facts.push(`${review.tokens_used.toLocaleString("en")} tokens`);
  }
  return (
    <ul className="mt-3 flex flex-wrap gap-2 text-sm">
      {facts.map((fact) => (
        <li key={fact} className="rounded-full border border-white/20 bg-[#0a1f5c]/45 px-3 py-1 text-white">
          {fact}
        </li>
      ))}
    </ul>
  );
}

// the findings, next to a summary that stays in view
function Results({ review }: { review: Review }) {
  const { severities, agents } = countFindings(review.findings);

  return (
    <div className="mt-4 grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
      {/* the backend already sorts them, most severe first */}
      <div className="min-w-0 space-y-4">
        {review.findings.map((finding, i) => (
          <Card key={i} id={`finding-${i}`} className="scroll-mt-20 overflow-hidden lg:scroll-mt-4">
            <FindingCard
              finding={finding}
              href={`https://github.com/${review.repo}/blob/${review.head_sha}/${finding.file_path}#L${finding.line}`}
            />
          </Card>
        ))}
      </div>

      <aside className="grid gap-4 sm:grid-cols-2 xl:sticky xl:top-4 xl:grid-cols-1">
        <Card>
          <CardHeader title="Summary" />
          <div className="p-5 pt-3 sm:p-6 sm:pt-3">
            <SeverityGauge counts={severities} />
          </div>
          <nav aria-label="Findings" className="hidden border-t border-line p-3 xl:block">
            {review.findings.map((finding, i) => (
              <a
                key={i}
                href={`#finding-${i}`}
                className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-ink-muted transition-colors hover:bg-raised hover:text-ink"
              >
                <span className={cn("size-2 shrink-0 rounded-full", SEVERITY_COLORS[finding.severity])} />
                <span className="truncate">{finding.title}</span>
              </a>
            ))}
          </nav>
        </Card>
        <Card>
          <CardHeader title="Agents" description="Who found the problems" />
          <div className="p-5 sm:p-6">
            <AgentMeters counts={agents} />
          </div>
        </Card>
      </aside>
    </div>
  );
}

function Failed({ review }: { review: Review }) {
  const startReview = useStartReview(review.repo);
  return (
    <Card className="mt-4">
      <Message
        icon={TriangleAlert}
        title="The review failed"
        action={
          <Button
            variant="primary"
            onClick={() => startReview.mutate(review.pr_number)}
            disabled={startReview.isPending}
          >
            {startReview.isPending ? "Starting…" : "Try again"}
          </Button>
        }
      >
        {review.error}
      </Message>
    </Card>
  );
}
