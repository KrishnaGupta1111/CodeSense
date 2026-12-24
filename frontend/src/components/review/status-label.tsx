import { Check, CircleDashed, GitCommitHorizontal, LoaderCircle, X } from "lucide-react";

import { Pill } from "@/components/review/labels";
import type { ReviewStatus } from "@/lib/api";
import { isActive } from "@/lib/queries";

export function ReviewStatusLabel({
  status,
  outdated = false,
}: {
  status: ReviewStatus | undefined;
  outdated?: boolean;
}) {
  if (isActive(status)) {
    return (
      <Pill className="bg-accent-soft text-accent-strong">
        <LoaderCircle className="animate-spin" />
        Reviewing
      </Pill>
    );
  }
  if (outdated) {
    return (
      <Pill className="bg-medium-soft text-medium-ink">
        <GitCommitHorizontal />
        New commits
      </Pill>
    );
  }
  if (status === "failed") {
    return (
      <Pill className="bg-high-soft text-high-ink">
        <X />
        Failed
      </Pill>
    );
  }
  if (status === "completed") {
    return (
      <Pill className="bg-ok-soft text-ok-ink">
        <Check />
        Reviewed
      </Pill>
    );
  }
  return (
    <Pill className="bg-hover text-ink-muted">
      <CircleDashed />
      Not reviewed
    </Pill>
  );
}
