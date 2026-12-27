"use client";

import { ChevronsUpDown, FolderGit2, LayoutGrid, LogOut, ScanSearch } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { GitHubMark, Logo } from "@/components/logo";
import { buttonStyles } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { CHOOSE_REPOS_URL, type User } from "@/lib/api";
import { useRepos, useSignOut } from "@/lib/queries";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Overview", icon: LayoutGrid },
  { href: "/reviews", label: "Reviews", icon: ScanSearch },
  { href: "/repos", label: "Repositories", icon: FolderGit2 },
];

export function Sidebar({ user }: { user: User }) {
  const pathname = usePathname();
  const repos = useRepos();
  // these have their own link further down
  const onRepo = repos.data?.some((repo) => pathname === `/repos/${repo.full_name}`);

  return (
    <div className="flex h-full flex-col">
      <Link href="/" className="shrink-0 px-6 pt-6 pb-4">
        <Logo />
      </Link>

      <nav className="flex min-h-0 flex-1 flex-col gap-7 overflow-y-auto px-3 py-2">
        <div className="space-y-1">
          {NAV.map(({ href, label, icon: Icon }) => (
            <NavLink key={href} href={href} active={href === "/" ? pathname === href : pathname.startsWith(href) && !onRepo}>
              <Icon className="size-5" strokeWidth={1.75} />
              {label}
            </NavLink>
          ))}
        </div>

        <div>
          <h2 className="px-3 pb-1.5 text-sm text-ink-faint">Your repos</h2>
          {repos.isPending && (
            <div className="space-y-3 px-3 py-2">
              <Skeleton className="h-3 w-32" />
              <Skeleton className="h-3 w-24" />
            </div>
          )}
          {repos.data?.map((repo) => {
            const href = `/repos/${repo.full_name}`;
            return (
              <NavLink key={repo.github_repo_id} href={href} active={pathname === href} title={repo.full_name}>
                <span className="truncate">{repo.full_name.split("/")[1]}</span>
              </NavLink>
            );
          })}
        </div>
      </nav>

      {/* the empty space on top is where the color fades in */}
      <div className="bg-sky-fade space-y-2 px-3 pt-44 pb-3 text-white [@media(max-height:36rem)]:pt-16">
        <a href={CHOOSE_REPOS_URL} target="_blank" rel="noreferrer" className={buttonStyles("light", "w-full")}>
          <GitHubMark />
          Add another repo
        </a>
        <AccountMenu user={user} />
      </div>
    </div>
  );
}

function NavLink({ active, className, ...props }: React.ComponentProps<typeof Link> & { active: boolean }) {
  return (
    <Link
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex h-10 items-center gap-3 rounded-xl px-3 font-medium text-ink-muted transition-colors hover:bg-raised hover:text-ink",
        active && "bg-accent-soft text-accent-strong hover:bg-accent-soft hover:text-accent-strong",
        className,
      )}
      {...props}
    />
  );
}

function AccountMenu({ user }: { user: User }) {
  const signOut = useSignOut();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="flex h-12 w-full items-center gap-3 rounded-xl px-3 text-left hover:bg-white/10 focus-visible:outline-white data-[state=open]:bg-white/10">
        {user.avatar_url && (
          <Image src={user.avatar_url} alt="" width={32} height={32} className="rounded-full" />
        )}
        <span className="truncate font-medium">{user.login}</span>
        <ChevronsUpDown className="ml-auto size-4 shrink-0 text-[#cfe0ff]" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top">
        <DropdownMenuItem asChild>
          <a href={CHOOSE_REPOS_URL} target="_blank" rel="noreferrer">
            <GitHubMark />
            Manage GitHub access
          </a>
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={() => signOut.mutate()}>
          <LogOut />
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
