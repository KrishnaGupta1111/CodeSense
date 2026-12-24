import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

// one look for every "nothing here" and "something broke" state
export function Message({
  icon: Icon,
  spin = false,
  title,
  children,
  action,
}: {
  icon: LucideIcon;
  spin?: boolean;
  title: string;
  children?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="mx-auto flex max-w-sm flex-col items-center px-6 py-16 text-center">
      <span className="mb-4 grid size-12 place-items-center rounded-2xl bg-accent-soft text-accent-strong">
        <Icon className={cn("size-6", spin && "animate-spin")} strokeWidth={1.75} />
      </span>
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      {children && <p className="mt-1 text-ink-muted">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
