"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { API_URL, type Finding, type Review, type Severity } from "@/lib/api";

const SEVERITY_STYLES: Record<Severity, string> = {
  high: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300",
  medium: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  low: "bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300",
};

export function ReviewView() {
  const { id } = useParams<{ id: string }>();
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;

    async function load() {
      try {
        const res = await fetch(`${API_URL}/reviews/${id}`, { credentials: "include" });
        if (stopped) return;
        if (!res.ok) {
          setError(res.status === 401 ? "Please sign in first." : "Review not found.");
          return;
        }
        const data: Review = await res.json();
        if (stopped) return;
        setReview(data);
        // the review runs in the background, so keep asking until it's done
        if (data.status === "pending" || data.status === "running") timer = setTimeout(load, 3000);
      } catch {
        if (!stopped) setError("Couldn't reach the backend.");
      }
    }

    load();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id]);

  if (error) {
    return (
      <div className="flex flex-col items-center gap-4">
        <p className="text-red-600">{error}</p>
        <Link href="/" className="text-sm text-zinc-500 hover:underline">
          ← Home
        </Link>
      </div>
    );
  }
  if (review === null) return <p className="text-zinc-500">Loading review…</p>;

  const prUrl = `https://github.com/${review.repo}/pull/${review.pr_number}`;

  return (
    <div className="flex w-full max-w-3xl flex-col gap-6">
      <Link href={`/repos/${review.repo}`} className="self-start text-sm text-zinc-500 hover:underline">
        ← {review.repo} pull requests
      </Link>

      <div>
        <h1 className="text-2xl font-bold">
          <a href={prUrl} target="_blank" rel="noreferrer" className="hover:underline">
            #{review.pr_number} {review.pr_title}
          </a>
        </h1>
        <p className="text-sm text-zinc-500">
          {review.repo} · commit {review.head_sha.slice(0, 7)}
        </p>
      </div>

      {(review.status === "pending" || review.status === "running") && (
        <p className="animate-pulse text-zinc-500">Reviewing the changes… this usually takes under a minute.</p>
      )}

      {review.status === "failed" && (
        <p className="text-red-600">
          {review.error ?? "Review failed."}{" "}
          <Link href={`/repos/${review.repo}`} className="underline">
            Go back and click Review to try again.
          </Link>
        </p>
      )}

      {review.status === "completed" && <Results review={review} />}
    </div>
  );
}

function Results({ review }: { review: Review }) {
  const seconds = review.completed_at
    ? Math.round((Date.parse(review.completed_at) - Date.parse(review.created_at)) / 1000)
    : null;

  return (
    <>
      <p className="text-sm text-zinc-500">
        {review.findings.length} {review.findings.length === 1 ? "problem" : "problems"} found
        {seconds !== null && ` · took ${seconds}s`}
        {review.tokens_used ? ` · ${review.tokens_used.toLocaleString()} tokens` : ""}
        {review.github_review_id && (
          <>
            {" · "}
            <a
              href={`https://github.com/${review.repo}/pull/${review.pr_number}#pullrequestreview-${review.github_review_id}`}
              target="_blank"
              rel="noreferrer"
              className="underline"
            >
              View on GitHub
            </a>
          </>
        )}
      </p>

      {review.findings.length === 0 && <p>No problems found in this pull request. 🎉</p>}

      {(["high", "medium", "low"] as const).map((severity) => {
        const findings = review.findings.filter((f) => f.severity === severity);
        if (findings.length === 0) return null;

        return (
          <section key={severity} className="flex flex-col gap-3">
            <h2 className="text-lg font-semibold capitalize">
              {severity} ({findings.length})
            </h2>
            {findings.map((finding, i) => (
              <FindingCard key={i} finding={finding} review={review} />
            ))}
          </section>
        );
      })}
    </>
  );
}

function FindingCard({ finding, review }: { finding: Finding; review: Review }) {
  // link to the exact line at the reviewed commit
  const fileUrl = `https://github.com/${review.repo}/blob/${review.head_sha}/${finding.file_path}#L${finding.line}`;

  return (
    <div className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className={`rounded px-2 py-0.5 text-xs font-medium ${SEVERITY_STYLES[finding.severity]}`}>
          {finding.severity}
        </span>
        <span className="font-medium">{finding.title}</span>
        <span className="ml-auto text-xs text-zinc-500 capitalize">{finding.agent} agent</span>
      </div>
      <a href={fileUrl} target="_blank" rel="noreferrer" className="font-mono text-sm text-zinc-500 hover:underline">
        {finding.file_path}:{finding.line}
      </a>
      <p className="mt-2">{finding.explanation}</p>
      {finding.suggested_fix && (
        <pre className="mt-3 whitespace-pre-wrap break-words rounded bg-zinc-100 p-3 text-sm dark:bg-zinc-900">
          <code>{finding.suggested_fix}</code>
        </pre>
      )}
    </div>
  );
}
