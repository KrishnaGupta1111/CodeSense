import { FlaskConical, GitPullRequest, MessageSquareCode, SearchCode } from "lucide-react";

import { GitHubMark, Logo } from "@/components/logo";
import { FindingCard } from "@/components/review/finding-card";
import { buttonStyles } from "@/components/ui/button";
import { API_URL, type Finding } from "@/lib/api";
import { cn } from "@/lib/utils";

const STEPS = [
  { icon: GitPullRequest, title: "You open a pull request", text: "GitHub tells CodeSense, and the review starts by itself." },
  { icon: SearchCode, title: "It reads the code around it", text: "Definitions, callers and similar functions from the whole repo." },
  { icon: FlaskConical, title: "Three agents review it", text: "Security, correctness and testing, at the same time." },
  { icon: MessageSquareCode, title: "You get comments", text: "On the exact line, with a suggested fix. It never approves or merges." },
];

const EXAMPLE: Finding = {
  agent: "security",
  file_path: "users.py",
  line: 30,
  severity: "high",
  title: "Missing admin check in ban_user",
  explanation:
    "Any signed-in user can ban another user. delete_user, which does something similar, calls require_admin first.",
  suggested_fix: "def ban_user(current_user, user_id):\n    require_admin(current_user)\n    …",
};

export function SignIn() {
  return (
    <div className="bg-sky-page flex-1 px-5 pb-16">
      <header className="mx-auto flex h-20 max-w-6xl items-center justify-between text-white">
        <Logo />
        <a href={`${API_URL}/auth/login`} className={buttonStyles("glass")}>
          Sign in
        </a>
      </header>

      <main className="mx-auto max-w-6xl">
        <div className="mx-auto max-w-3xl pt-12 text-center text-white sm:pt-20">
          <h1 className="animate-rise text-4xl leading-[1.08] font-semibold tracking-tight text-balance sm:text-6xl">
            Code review that has read the rest of your repo
          </h1>
          <p className="mx-auto mt-6 max-w-xl animate-rise text-lg leading-7 text-[#dbe8ff]">
            Three AI agents check every pull request for security holes, bugs and missing tests, then comment on the exact
            line.
          </p>
          <a
            href={`${API_URL}/auth/login`}
            className={cn(buttonStyles("light"), "mt-8 h-12 animate-rise px-6 text-base shadow-float [&_svg]:size-5")}
          >
            <GitHubMark />
            Sign in with GitHub
          </a>
          <p className="mt-4 text-sm text-[#dbe8ff]">For Python, JavaScript and TypeScript</p>
        </div>

        <figure className="mx-auto mt-14 max-w-3xl animate-rise rounded-3xl border border-white/40 bg-white/30 p-2 shadow-float backdrop-blur-md sm:p-3">
          <div className="overflow-hidden rounded-2xl bg-surface">
            <div className="overflow-x-auto bg-code py-3 font-mono text-sm leading-7 text-code-ink">
              <p className="px-5 pb-2 text-code-faint">users.py</p>
              <ExampleLine number={29} />
              <ExampleLine number={30} code="def ban_user(current_user, user_id):" marked />
              <ExampleLine number={31} code="    db = get_db()" />
            </div>
            <FindingCard finding={EXAMPLE} />
          </div>
          <figcaption className="sr-only">Example of a finding on a pull request</figcaption>
        </figure>

        <ol className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="rounded-2xl bg-surface p-6 shadow-card">
              <span className="grid size-11 place-items-center rounded-xl bg-accent-soft text-accent-strong">
                <Icon className="size-5" strokeWidth={1.75} />
              </span>
              <h2 className="mt-4 text-lg leading-6 font-semibold tracking-tight">{title}</h2>
              <p className="mt-1.5 text-ink-muted">{text}</p>
            </li>
          ))}
        </ol>
      </main>
    </div>
  );
}

function ExampleLine({ number, code = "", marked = false }: { number: number; code?: string; marked?: boolean }) {
  return (
    <div className={cn("flex min-w-max bg-ok/15 pr-5 whitespace-pre", marked && "bg-high/30")}>
      <span className="w-12 shrink-0 pr-3 text-right text-code-faint select-none">{number}</span>
      <span className="w-5 shrink-0 text-[#6fd6a8] select-none">+</span>
      <code>{code}</code>
    </div>
  );
}
