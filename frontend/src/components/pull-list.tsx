"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { API_URL, type PullRequest } from "@/lib/api";

export function PullList() {
  const { owner, repo } = useParams<{ owner: string; repo: string }>();
  const [pulls, setPulls] = useState<PullRequest[] | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <div className="w-full max-w-2xl">
      <h1 className="mb-4 text-2xl font-bold">
        {owner}/{repo}
      </h1>

      {error && <p className="text-red-600">{error}</p>}
      {!error && pulls === null && <p className="text-zinc-500">Loading pull requests…</p>}
      {pulls?.length === 0 && <p className="text-zinc-500">No open pull requests.</p>}

      {pulls && pulls.length > 0 && (
        <ul className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {pulls.map((pr) => (
            <li key={pr.number} className="px-4 py-3">
              <a href={pr.url} target="_blank" rel="noreferrer" className="font-medium hover:underline">
                #{pr.number} {pr.title}
              </a>
              <p className="text-sm text-zinc-500">
                by {pr.author} · updated {new Date(pr.updated_at).toLocaleDateString()}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
