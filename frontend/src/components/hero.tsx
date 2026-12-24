import Link from "next/link";
import { Fragment } from "react";

import { cn } from "@/lib/utils";

type Crumb = { label: string; href: string };

// the blue header on top of every page
export function Hero({
  crumbs = [],
  title,
  children,
  actions,
  aside,
  className,
}: {
  crumbs?: Crumb[];
  title: React.ReactNode;
  children?: React.ReactNode;
  actions?: React.ReactNode;
  aside?: React.ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "bg-sky flex flex-col justify-between gap-6 rounded-3xl p-6 text-white sm:p-8 lg:flex-row lg:items-center",
        className,
      )}
    >
      <div className="min-w-0">
        {crumbs.length > 0 && (
          <nav aria-label="Breadcrumb" className="mb-2 flex flex-wrap items-center gap-2 text-sm text-[#cfe0ff]">
            {crumbs.map(({ label, href }, i) => (
              <Fragment key={href}>
                {i > 0 && <span aria-hidden>/</span>}
                <Link href={href} className="hover:text-white hover:underline">
                  {label}
                </Link>
              </Fragment>
            ))}
          </nav>
        )}
        <h1 className="text-3xl leading-tight font-semibold tracking-tight text-balance break-words">{title}</h1>
        {children && <div className="mt-2 max-w-2xl text-base text-[#dbe8ff]">{children}</div>}
        {actions && <div className="mt-6 flex flex-wrap gap-2.5">{actions}</div>}
      </div>
      {aside}
    </header>
  );
}
