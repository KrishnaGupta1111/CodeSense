"use client";

import { CloudOff, LoaderCircle, SearchX, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Hero } from "@/components/hero";
import { GitHubMark } from "@/components/logo";
import { AgentRuns } from "@/components/review/agent-runs";
import { Workspace } from "@/components/review/workspace";
import { Button, buttonStyles } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Message } from "@/components/ui/message";
import { Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { ApiError, type Review } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { isActive, useReview, useStartReview } from "@/lib/queries";

export function ReviewView() {
  const { id } = useParams<{ id: string }>();
  const { data: review, isPending, error, refetch } = useReview(id);

  if (isPending) {
    return (
      <>
        <Skeleton className="h-44 rounded-2xl" />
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
        title={review.pr_title}
        aside={
          <a href={githubUrl} target="_blank" rel="noreferrer" className={buttonStyles("light", "self-start lg:self-center")}>
            <GitHubMark />
            {review.github_review_id ? "View on GitHub" : "Open pull request"}
          </a>
        }
      >
        Pull request #{review.pr_number} ·{" "}
        {review.status === "completed" ? "reviewed" : "started"} {timeAgo(review.created_at)}
      </Hero>

      {isActive(review.status) && (
        <Card className="mt-4">
          <Message icon={LoaderCircle} spin title="Reviewing the changes">
            This usually takes under a minute. You can leave this page, the review keeps running.
          </Message>
        </Card>
      )}
      {review.status === "failed" && <Failed review={review} />}
      <AgentRuns review={review} />
      {review.status === "completed" && <Workspace review={review} />}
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
