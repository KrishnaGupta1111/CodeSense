"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { API_URL, type PullRequest } from "@/lib/api";

export function PullList() {
  const { owner, repo } = useParams<{ owner: string; repo: string }>();
  const router = useRouter();
  const [pulls, setPulls] = useState<PullRequest[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState<number | null>(null); // pr number while its review is being started

  useEffect(() => {
    fetch(`${API_URL}/repos/${owner}/${repo}/pulls`, { credentials: "include" })
      .then(async (res) => {
        if (res.ok) setPulls(await res.json());
        else if (res.status === 401) setError("Please sign in first.");
        else if (res.status === 404) setError("Repo not found, or you don't have access to it.");
        else setError("Couldn't load pull requests.");
      })
      .catch(() => setError("Couldn't reach the backend."));
  }, [owner, repo]);

  async function startReview(number: number) {
    setStarting(number);
    try {
      const res = await fetch(`${API_URL}/repos/${owner}/${repo}/pulls/${number}/reviews`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) throw new Error();
      const review = await res.json();
      router.push(`/reviews/${review.id}`);
    } catch {
      setStarting(null);
      setError("Couldn't start the review, please try again.");
    }
  }

  return (
    <div className="w-full max-w-2xl">
      <h1 className="mb-4 text-2xl font-bold">
        {owner}/{repo}
      </h1>

      {error && <p className="mb-4 text-red-600">{error}</p>}
      {!error && pulls === null && <p className="text-zinc-500">Loading pull requests…</p>}
      {pulls?.length === 0 && <p className="text-zinc-500">No open pull requests.</p>}

      {pulls && pulls.length > 0 && (
        <ul className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {pulls.map((pr) => {
            const last = pr.latest_review;
            // this exact commit already has a review (finished or still running), so just open it
            const reviewed = last !== null && last.head_sha === pr.head_sha && last.status !== "failed";

            return (
              <li key={pr.number} className="flex items-center justify-between gap-4 px-4 py-3">
                <div>
                  <a href={pr.url} target="_blank" rel="noreferrer" className="font-medium hover:underline">
                    #{pr.number} {pr.title}
                  </a>
                  <p className="text-sm text-zinc-500">
                    by {pr.author} · updated {new Date(pr.updated_at).toLocaleDateString()}
                    {last && ` · last review ${last.status}`}
                  </p>
                </div>

                {reviewed ? (
                  <Link
                    href={`/reviews/${last.id}`}
                    className="shrink-0 rounded-full border border-zinc-300 px-4 py-1.5 text-sm hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
                  >
                    View review
                  </Link>
                ) : (
                  <button
                    onClick={() => startReview(pr.number)}
                    disabled={starting !== null}
                    className="shrink-0 rounded-full bg-foreground px-4 py-1.5 text-sm text-background hover:opacity-80 disabled:opacity-50"
                  >
                    {starting === pr.number ? "Starting…" : "Review"}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
