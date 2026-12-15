"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { API_URL, type Repo } from "@/lib/api";

export function RepoList() {
  const [repos, setRepos] = useState<Repo[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    fetch(`${API_URL}/repos`, { credentials: "include" })
      .then(async (res) => {
        if (res.ok) setRepos(await res.json());
        else setError(true);
      })
      .catch(() => setError(true));
  }, []);

  if (error) return <p className="text-red-600">Couldn&apos;t load your repos.</p>;
  if (repos === null) return <p className="text-zinc-500">Loading repos…</p>;

  if (repos.length === 0) {
    return <p className="text-zinc-500">No repos yet. Install the CodeSense GitHub App on a repo first.</p>;
  }

  return (
    <div className="w-full max-w-md">
      <h2 className="mb-3 text-lg font-semibold">Your repos</h2>
      <ul className="divide-y divide-zinc-200 rounded-lg border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
        {repos.map((repo) => (
          <li key={repo.github_repo_id}>
            <Link
              href={`/repos/${repo.full_name}`}
              className="flex items-center justify-between px-4 py-3 hover:bg-zinc-100 dark:hover:bg-zinc-900"
            >
              <span className="font-medium">{repo.full_name}</span>
              {repo.private && <span className="text-xs text-zinc-500">private</span>}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
