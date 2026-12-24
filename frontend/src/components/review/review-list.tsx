"use client";

import { CloudOff, GitPullRequest, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Hero } from "@/components/hero";
import { ReviewRow } from "@/components/review/review-row";
import { Button, buttonStyles } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Message } from "@/components/ui/message";
import { SearchInput } from "@/components/ui/search-input";
import { Segmented } from "@/components/ui/segmented";
import { SkeletonRows } from "@/components/ui/skeleton";
import type { ReviewSummary } from "@/lib/api";
import { useReviews } from "@/lib/queries";
import { problemCount } from "@/lib/stats";

type Filter = "all" | "high" | "clean" | "failed";

const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "high", label: "High severity" },
  { value: "clean", label: "No problems" },
  { value: "failed", label: "Failed" },
];

function matches(review: ReviewSummary, filter: Filter, search: string): boolean {
  const text = `${review.pr_title} ${review.repo} #${review.pr_number}`.toLowerCase();
  if (!text.includes(search.trim().toLowerCase())) return false;
  if (filter === "high") return review.severities.high > 0;
  if (filter === "clean") return review.status === "completed" && problemCount(review.severities) === 0;
  if (filter === "failed") return review.status === "failed";
  return true;
}

export function ReviewList() {
  const { data: reviews, isPending, refetch } = useReviews();
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const shown = reviews?.filter((review) => matches(review, filter, search));

  return (
    <>
      <Hero title="Reviews">Every review in the repos you can see, newest first.</Hero>

      {reviews && reviews.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <Segmented label="Show" options={FILTERS} value={filter} onChange={setFilter} className="max-w-full overflow-x-auto" />
          <SearchInput label="Search reviews" value={search} onChange={setSearch} />
        </div>
      )}

      <Card className="mt-4 overflow-hidden">
        {isPending && <SkeletonRows />}
        {!isPending && !reviews && (
          <Message icon={CloudOff} title="Couldn't load your reviews" action={<Button onClick={() => refetch()}>Try again</Button>}>
            GitHub or the backend didn&apos;t answer.
          </Message>
        )}
        {reviews?.length === 0 && (
          <Message
            icon={GitPullRequest}
            title="No reviews yet"
            action={
              <Link href="/repos" className={buttonStyles("primary")}>
                Choose a repo
              </Link>
            }
          >
            Pick a pull request to review, or open a new one on GitHub.
          </Message>
        )}
        {reviews && reviews.length > 0 && shown?.length === 0 && (
          <Message icon={Search} title="Nothing matches">
            Try another filter or search.
          </Message>
        )}
        <ul className="divide-y divide-line">
          {shown?.map((review) => (
            <ReviewRow key={review.id} review={review} />
          ))}
        </ul>
      </Card>
    </>
  );
}
