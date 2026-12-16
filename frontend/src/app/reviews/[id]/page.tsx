import { Suspense } from "react";

import { ReviewView } from "@/components/review-view";

export default function ReviewPage() {
  return (
    <main className="flex flex-1 flex-col items-center gap-6 p-8">
      {/* the review id comes from the url, which isn't known at build time */}
      <Suspense fallback={<p className="text-zinc-500">Loading…</p>}>
        <ReviewView />
      </Suspense>
    </main>
  );
}
