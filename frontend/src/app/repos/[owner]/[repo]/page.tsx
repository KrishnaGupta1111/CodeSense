import Link from "next/link";
import { Suspense } from "react";

import { PullList } from "@/components/pull-list";

export default function RepoPage() {
  return (
    <main className="flex flex-1 flex-col items-center gap-6 p-8">
      <Link href="/" className="self-start text-sm text-zinc-500 hover:underline">
        ← All repos
      </Link>
      {/* owner/repo come from the url, which isn't known at build time */}
      <Suspense fallback={<p className="text-zinc-500">Loading…</p>}>
        <PullList />
      </Suspense>
    </main>
  );
}
