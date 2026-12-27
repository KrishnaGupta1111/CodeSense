"use client";

import { Menu, ServerOff } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Dialog } from "radix-ui";
import { useState } from "react";

import { Logo } from "@/components/logo";
import { Sidebar } from "@/components/sidebar";
import { SignIn } from "@/components/sign-in";
import { Button } from "@/components/ui/button";
import { Message } from "@/components/ui/message";
import { API_URL } from "@/lib/api";
import { useMe } from "@/lib/queries";

// decides what the whole app shows: sign-in, an error, or the sidebar with the page
export function AppShell({ children }: { children: React.ReactNode }) {
  const me = useMe();

  if (me.isPending) return <ShellFallback />;

  if (me.isError) {
    return (
      <main className="flex flex-1 items-center">
        <Message
          icon={ServerOff}
          title="Can't reach the backend"
          action={
            <Button onClick={() => me.refetch()} disabled={me.isFetching}>
              {me.isFetching ? "Trying…" : "Try again"}
            </Button>
          }
        >
          {API_URL} didn&apos;t answer properly. Is it running?
        </Message>
      </main>
    );
  }

  if (me.data === null) return <SignIn />;

  return (
    <div className="flex min-h-dvh flex-1 flex-col lg:flex-row">
      <aside className="sticky top-4 my-4 ml-4 hidden h-[calc(100dvh-2rem)] w-64 shrink-0 overflow-hidden rounded-2xl bg-surface shadow-card lg:block">
        <Sidebar user={me.data} />
      </aside>
      <MobileBar>
        <Sidebar user={me.data} />
      </MobileBar>
      <main className="mx-auto w-full max-w-[1500px] min-w-0 flex-1 p-3 pb-10 sm:p-4">{children}</main>
    </div>
  );
}

export function ShellFallback() {
  return (
    <div role="status" aria-label="Loading" className="flex min-h-dvh flex-1 items-center justify-center">
      <Logo className="animate-pulse" />
    </div>
  );
}

function MobileBar({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  // remember which page it was opened on, so it closes by itself after a navigation
  const [openOn, setOpenOn] = useState<string | null>(null);

  return (
    <Dialog.Root open={openOn === pathname} onOpenChange={(open) => setOpenOn(open ? pathname : null)}>
      <header className="sticky top-0 z-20 flex h-16 items-center gap-2 bg-canvas/85 px-3 backdrop-blur-md lg:hidden">
        <Dialog.Trigger asChild>
          <Button variant="ghost" className="size-10 px-0 [&_svg]:size-5" aria-label="Open menu">
            <Menu />
          </Button>
        </Dialog.Trigger>
        <Link href="/">
          <Logo />
        </Link>
      </header>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-30 bg-[#061338]/50" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-y-0 left-0 z-40 w-72 overflow-hidden rounded-r-2xl bg-surface outline-none"
        >
          <Dialog.Title className="sr-only">Menu</Dialog.Title>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
