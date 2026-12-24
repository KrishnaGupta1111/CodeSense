"use client";

import { ArrowRight, CloudOff, FolderGit2, GitBranch, Lock, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Hero } from "@/components/hero";
import { Button, buttonStyles } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Message } from "@/components/ui/message";
import { SearchInput } from "@/components/ui/search-input";
import { Skeleton } from "@/components/ui/skeleton";
import type { Repo } from "@/lib/api";
import { plural } from "@/lib/format";
import { useRepos, useReviews } from "@/lib/queries";

export function RepoList() {
  const { data: repos, isPending, refetch } = useRepos();
  const { data: reviews } = useReviews();
  const [search, setSearch] = useState("");
  const shown = repos?.filter((repo) => repo.full_name.toLowerCase().includes(search.trim().toLowerCase()));

  return (
    <>
      <Hero title="Repositories">New pull requests in these repos are reviewed automatically.</Hero>

      {repos && repos.length > 0 && (
        <div className="mt-4 flex justify-end">
          <SearchInput label="Search repositories" value={search} onChange={setSearch} />
        </div>
      )}

      {isPending && (
        <div role="status" aria-label="Loading" className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-44 rounded-2xl" />
          ))}
        </div>
      )}

      {!isPending && !repos && (
        <Card className="mt-4">
          <Message icon={CloudOff} title="Couldn't load your repos" action={<Button onClick={() => refetch()}>Try again</Button>}>
            GitHub or the backend didn&apos;t answer.
          </Message>
        </Card>
      )}

      {repos?.length === 0 && (
        <Card className="mt-4">
          <Message
            icon={FolderGit2}
            title="No repos yet"
            action={
              <a
                href="https://github.com/settings/installations"
                target="_blank"
                rel="noreferrer"
                className={buttonStyles("primary")}
              >
                Open GitHub settings
              </a>
            }
          >
            CodeSense only sees repos where its GitHub App is installed.
          </Message>
        </Card>
      )}

      {repos && repos.length > 0 && shown?.length === 0 && (
        <Card className="mt-4">
          <Message icon={Search} title="Nothing matches">
            No repo has “{search}” in its name.
          </Message>
        </Card>
      )}

      <ul className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {shown?.map((repo) => (
          <RepoCard
            key={repo.github_repo_id}
            repo={repo}
            reviewCount={reviews?.filter((review) => review.repo === repo.full_name).length}
          />
        ))}
      </ul>
    </>
  );
}

function RepoCard({ repo, reviewCount }: { repo: Repo; reviewCount: number | undefined }) {
  const [owner, name] = repo.full_name.split("/");
  return (
    <li className="min-w-0 animate-rise">
      <Link
        href={`/repos/${repo.full_name}`}
        className="group flex h-full flex-col rounded-2xl bg-surface p-5 shadow-card transition-shadow hover:shadow-float sm:p-6"
      >
        <span className="flex items-center justify-between">
          <span className="grid size-11 place-items-center rounded-xl bg-accent-soft text-accent-strong">
            <FolderGit2 className="size-5" strokeWidth={1.75} />
          </span>
          <ArrowRight className="size-5 text-ink-faint transition-transform group-hover:translate-x-0.5 group-hover:text-accent" />
        </span>
        <span className="mt-4 flex items-center gap-2 text-lg font-semibold tracking-tight">
          <span className="truncate">{name}</span>
          {repo.private && <Lock className="size-4 shrink-0 text-ink-faint" aria-label="Private" />}
        </span>
        <span className="text-sm text-ink-muted">{owner}</span>
        <span className="mt-4 flex items-center justify-between text-sm text-ink-muted">
          <span className="flex items-center gap-1.5">
            <GitBranch className="size-4" />
            {repo.default_branch}
          </span>
          {reviewCount !== undefined && plural(reviewCount, "review")}
        </span>
      </Link>
    </li>
  );
}
