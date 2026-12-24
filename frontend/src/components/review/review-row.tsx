import { Check, ChevronRight, GitPullRequest } from "lucide-react";
import Link from "next/link";

import { Pill, SeverityPill } from "@/components/review/labels";
import { ReviewStatusLabel } from "@/components/review/status-label";
import type { ReviewSummary } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { problemCount, SEVERITIES } from "@/lib/stats";

export function ReviewRow({ review }: { review: ReviewSummary }) {
  return (
    <li>
      <Link
        href={`/reviews/${review.id}`}
        className="group flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-4 transition-colors hover:bg-raised sm:flex-nowrap sm:px-6"
      >
        <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-raised text-ink-muted transition-colors group-hover:bg-accent-soft group-hover:text-accent-strong">
          <GitPullRequest className="size-5" strokeWidth={1.75} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate font-medium">{review.pr_title}</span>
          <span className="block truncate text-sm text-ink-muted">
            {review.repo.split("/")[1]} #{review.pr_number} · {timeAgo(review.created_at)}
          </span>
        </span>
        <ReviewResult review={review} />
        <ChevronRight className="hidden size-4 shrink-0 text-ink-faint transition-transform group-hover:translate-x-0.5 sm:block" />
      </Link>
    </li>
  );
}

// what came out of a review: the problems by severity, or its status when there are none
export function ReviewResult({ review }: { review: ReviewSummary }) {
  if (review.status !== "completed") return <ReviewStatusLabel status={review.status} />;
  if (problemCount(review.severities) === 0) {
    return (
      <Pill className="bg-ok-soft text-ok-ink">
        <Check />
        No problems
      </Pill>
    );
  }
  return (
    <span className="flex flex-wrap gap-1.5 max-sm:w-full max-sm:pl-14">
      {SEVERITIES.map(
        (severity) =>
          review.severities[severity] > 0 && (
            <SeverityPill key={severity} severity={severity} count={review.severities[severity]} />
          ),
      )}
    </span>
  );
}
