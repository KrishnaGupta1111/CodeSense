"use client";

import Image from "next/image";
import { useEffect, useState } from "react";

import { RepoList } from "@/components/repo-list";
import { API_URL, type User } from "@/lib/api";

type AuthState =
  | { status: "loading" }
  | { status: "signed-out" }
  | { status: "signed-in"; user: User }
  | { status: "error" };

export function AuthPanel() {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  useEffect(() => {
    // credentials: "include" sends the session cookie along with the request
    fetch(`${API_URL}/me`, { credentials: "include" })
      .then(async (res) => {
        if (res.ok) setState({ status: "signed-in", user: await res.json() });
        else if (res.status === 401) setState({ status: "signed-out" });
        else setState({ status: "error" });
      })
      .catch(() => setState({ status: "error" }));
  }, []);

  async function signOut() {
    try {
      const res = await fetch(`${API_URL}/auth/logout`, { method: "POST", credentials: "include" });
      // 401 means the session already expired, so we're signed out anyway
      setState(res.ok || res.status === 401 ? { status: "signed-out" } : { status: "error" });
    } catch {
      setState({ status: "error" });
    }
  }

  if (state.status === "loading") {
    return <p className="text-zinc-500">Loading…</p>;
  }

  if (state.status === "error") {
    return <p className="text-red-600">Can&apos;t reach the backend. Is it running on {API_URL}?</p>;
  }

  if (state.status === "signed-out") {
    return (
      <a
        href={`${API_URL}/auth/login`}
        className="rounded-full bg-foreground px-6 py-3 font-medium text-background transition-opacity hover:opacity-80"
      >
        Sign in with GitHub
      </a>
    );
  }

  const { user } = state;
  return (
    <div className="flex w-full flex-col items-center gap-8">
      <div className="flex flex-col items-center gap-4">
        {user.avatar_url && (
          <Image src={user.avatar_url} alt={user.login} width={80} height={80} className="rounded-full" />
        )}
        <p className="text-xl">
          Hi, <span className="font-semibold">{user.login}</span> 👋
        </p>
        <button
          onClick={signOut}
          className="rounded-full border border-zinc-300 px-5 py-2 text-sm transition-colors hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
        >
          Sign out
        </button>
      </div>
      <RepoList />
    </div>
  );
}
