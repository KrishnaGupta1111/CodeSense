"use client";

import { ArrowRight, CloudOff, GitPullRequest, ShieldAlert, SearchCode, ShieldCheck, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ActivityChart } from "@/components/charts/activity-chart";
import { AgentMeters } from "@/components/charts/agent-meters";
import { SeverityGauge } from "@/components/charts/severity-gauge";
import { Hero } from "@/components/hero";
import { SEVERITY_COLORS } from "@/components/review/labels";
import { ReviewResult, ReviewRow } from "@/components/review/review-row";
import { Button, buttonStyles } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Message } from "@/components/ui/message";
import { Segmented } from "@/components/ui/segmented";
import { Skeleton } from "@/components/ui/skeleton";
import type { ReviewSummary } from "@/lib/api";
import { greeting, plural, timeAgo } from "@/lib/format";
import { useMe, useReviews } from "@/lib/queries";
import { inLastDays, problemCount, problemsPerDay, SEVERITIES, summarize } from "@/lib/stats";
import { cn } from "@/lib/utils";

const RANGES = [
  { value: 7, label: "7 days" },
  { value: 30, label: "30 days" },
  { value: 90, label: "90 days" },
];

export function Overview() {
  const me = useMe();
  const { data: reviews, isPending, refetch } = useReviews();

  return (
    <>
      <Hero
        className="sm:py-10"
        title={
          <span className="sm:text-4xl">
            {greeting()}, {me.data?.login}
          </span>
        }
        actions={
          <>
            <Link href="/repos" className={buttonStyles("light")}>
              Review a pull request
              <ArrowRight />
            </Link>
            <Link href="/reviews" className={buttonStyles("glass")}>
              All reviews
            </Link>
          </>
        }
        aside={reviews && reviews.length > 0 && <LatestReview review={reviews[0]} />}
      >
        <p>{reviews ? headline(reviews) : "Security, correctness and testing agents read every pull request you open."}</p>
      </Hero>

      {isPending && <OverviewSkeleton />}

      {!isPending && !reviews && (
        <Card className="mt-4">
          <Message icon={CloudOff} title="Couldn't load your reviews" action={<Button onClick={() => refetch()}>Try again</Button>}>
            GitHub or the backend didn&apos;t answer.
          </Message>
        </Card>
      )}

      {reviews?.length === 0 && (
        <Card className="mt-4">
          <Message
            icon={GitPullRequest}
            title="No reviews yet"
            action={
              <Link href="/repos" className={buttonStyles("primary")}>
                Choose a repo
              </Link>
            }
          >
            Pick a pull request to review, or open a new one on GitHub and it&apos;s reviewed by itself.
          </Message>
        </Card>
      )}

      {reviews && reviews.length > 0 && <Dashboard reviews={reviews} />}
    </>
  );
}

function headline(reviews: ReviewSummary[]): string {
  const week = inLastDays(reviews, 7);
  if (week.length === 0) return "No reviews in the last 7 days.";
  const { problems, severities } = summarize(week);
  if (problems === 0) return `${plural(week.length, "review")} in the last 7 days, and no problems found.`;
  return `${plural(week.length, "review")} in the last 7 days found ${plural(problems, "problem")}, ${severities.high} of them high severity.`;
}

function LatestReview({ review }: { review: ReviewSummary }) {
  return (
    <Link
      href={`/reviews/${review.id}`}
      className="group block w-full shrink-0 rounded-2xl bg-white/85 p-5 text-ink shadow-float backdrop-blur-md transition-colors hover:bg-white lg:w-96"
    >
      <span className="flex items-center justify-between text-sm text-ink-muted">
        Latest review
        <span>{timeAgo(review.created_at)}</span>
      </span>
      <span className="mt-2 line-clamp-2 text-lg leading-6 font-semibold tracking-tight">{review.pr_title}</span>
      <span className="mt-1 block text-sm text-ink-muted">
        {review.repo.split("/")[1]} #{review.pr_number}
      </span>
      <span className="mt-4 flex items-center justify-between gap-3 max-sm:[&>span]:pl-0">
        <ReviewResult review={review} />
        <ArrowRight className="size-5 shrink-0 text-accent transition-transform group-hover:translate-x-0.5" />
      </span>
    </Link>
  );
}

function Dashboard({ reviews }: { reviews: ReviewSummary[] }) {
  const [days, setDays] = useState(30);
  const shown = inLastDays(reviews, days);
  const { severities, agents, problems } = summarize(shown);
  const pullRequests = new Set(shown.map((review) => `${review.repo}#${review.pr_number}`)).size;
  const clean = shown.filter((review) => review.status === "completed" && problemCount(review.severities) === 0).length;
  const withHigh = shown.filter((review) => review.severities.high > 0).length;

  return (
    <>
      <div className="mt-6 mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold tracking-tight">Last {days} days</h2>
        <Segmented label="Time range" options={RANGES} value={days} onChange={setDays} />
      </div>

      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <Stat icon={GitPullRequest} label="Reviews" value={shown.length}>
          of {plural(pullRequests, "pull request")}
        </Stat>
        <Stat icon={SearchCode} label="Problems found" value={problems}>
          {shown.length ? `${(problems / shown.length).toFixed(1)} per review` : "No reviews"}
        </Stat>
        <Stat icon={ShieldAlert} label="High severity" value={severities.high}>
          in {plural(withHigh, "review")}
        </Stat>
        <Stat icon={ShieldCheck} label="Clean reviews" value={clean}>
          no problems found
        </Stat>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 sm:mt-4 sm:gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Problems found" description="Per day, by severity">
            <ul className="flex flex-wrap justify-end gap-x-4 text-sm text-ink-muted">
              {SEVERITIES.map((severity) => (
                <li key={severity} className="flex items-center gap-1.5 capitalize">
                  <span className={cn("size-2.5 rounded-[3px]", SEVERITY_COLORS[severity])} />
                  {severity}
                </li>
              ))}
            </ul>
          </CardHeader>
          <div className="p-5 pt-7 sm:p-6 sm:pt-7">
            <ActivityChart key={days} days={problemsPerDay(shown, days)} />
          </div>
        </Card>

        <Card className="flex flex-col">
          <CardHeader title="Severity" description="How serious the problems were" />
          <div className="flex flex-1 flex-col justify-center p-5 sm:p-6">
            <SeverityGauge counts={severities} />
          </div>
        </Card>

        <Card className="overflow-hidden xl:col-span-2">
          <CardHeader title="Recent reviews">
            <Link href="/reviews" className="shrink-0 text-sm font-medium text-accent-strong hover:underline">
              View all
            </Link>
          </CardHeader>
          <ul className="mt-5 divide-y divide-line border-t border-line">
            {reviews.slice(0, 5).map((review) => (
              <ReviewRow key={review.id} review={review} />
            ))}
          </ul>
        </Card>

        <Card className="flex flex-col">
          <CardHeader title="Agents" description="Who found the problems" />
          <div className="flex flex-1 flex-col justify-center p-5 sm:p-6">
            <AgentMeters counts={agents} />
          </div>
        </Card>
      </div>
    </>
  );
}

function Stat({
  icon: Icon,
  label,
  value,
  children,
}: {
  icon: LucideIcon;
  label: string;
  value: number | string;
  children: React.ReactNode;
}) {
  return (
    <Card className="p-4 sm:p-6">
      <p className="flex items-center justify-between font-medium text-ink-muted">
        {label}
        <span className="hidden size-10 place-items-center rounded-xl bg-accent-soft text-accent-strong sm:grid">
          <Icon className="size-5" strokeWidth={1.75} />
        </span>
      </p>
      <p className="mt-2 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">{value}</p>
      <p className="mt-1 text-sm text-ink-muted">{children}</p>
    </Card>
  );
}

function OverviewSkeleton() {
  return (
    <div role="status" aria-label="Loading" className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {[1, 2, 3, 4].map((i) => (
        <Skeleton key={i} className="h-40 rounded-2xl" />
      ))}
      <Skeleton className="h-80 rounded-2xl sm:col-span-2 xl:col-span-3" />
      <Skeleton className="hidden h-80 rounded-2xl xl:block" />
    </div>
  );
}
