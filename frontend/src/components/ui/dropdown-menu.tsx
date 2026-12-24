"use client";

import { DropdownMenu as Radix } from "radix-ui";

import { cn } from "@/lib/utils";

export const DropdownMenu = Radix.Root;
export const DropdownMenuTrigger = Radix.Trigger;

export function DropdownMenuContent({ className, ...props }: React.ComponentProps<typeof Radix.Content>) {
  return (
    <Radix.Portal>
      <Radix.Content
        sideOffset={6}
        className={cn(
          "z-50 min-w-48 rounded-2xl border border-line bg-surface p-1.5 shadow-float",
          className,
        )}
        {...props}
      />
    </Radix.Portal>
  );
}

export function DropdownMenuItem({ className, ...props }: React.ComponentProps<typeof Radix.Item>) {
  return (
    <Radix.Item
      className={cn(
        "flex h-10 items-center gap-2.5 rounded-xl px-3 text-base text-ink-muted outline-none",
        "data-highlighted:bg-hover data-highlighted:text-ink [&_svg]:size-4",
        className,
      )}
      {...props}
    />
  );
}
