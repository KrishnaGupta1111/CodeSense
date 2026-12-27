import { HowItWorks } from "@/components/how-it-works";
import { GitHubMark, Logo } from "@/components/logo";
import { FindingCard } from "@/components/review/finding-card";
import { buttonStyles } from "@/components/ui/button";
import { API_URL, type Finding } from "@/lib/api";
import { cn } from "@/lib/utils";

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
    <div className="bg-sky-page flex-1 overflow-hidden px-5">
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
            <div className="overflow-x-auto border-b border-line font-mono text-sm leading-7">
              <p className="border-b border-line px-5 py-2 font-medium">users.py</p>
              <ExampleLine number={29} />
              <ExampleLine number={30} code="def ban_user(current_user, user_id):" marked />
              <ExampleLine number={31} code="    db = get_db()" />
            </div>
            <div className="bg-raised p-4 sm:p-5">
              <FindingCard finding={EXAMPLE} />
            </div>
          </div>
          <figcaption className="sr-only">Example of a finding on a pull request</figcaption>
        </figure>

        <div className="mt-20">
          <HowItWorks />
        </div>
      </main>

      <BigName />
    </div>
  );
}

// the name across the whole page, only the outline, fading out at the bottom
function BigName() {
  const letters = { x: 500, y: 140, textAnchor: "middle", className: "text-[173px] font-bold tracking-normal" } as const;
  return (
    <svg viewBox="0 0 1000 150" aria-hidden className="mx-auto mt-16 block w-full max-w-6xl">
      <defs>
        <linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1f5eea" />
          <stop offset="1" stopColor="#1f5eea" stopOpacity="0.1" />
        </linearGradient>
        {/* hides everything inside the letters, the font draws some of them from overlapping shapes */}
        <mask id="outside" maskUnits="userSpaceOnUse" x="0" y="0" width="1000" height="150">
          <rect width="1000" height="150" fill="white" />
          <text {...letters}>CodeSense</text>
        </mask>
      </defs>
      <g mask="url(#outside)">
        <text {...letters} fill="none" stroke="url(#fade)" strokeWidth="3" vectorEffect="non-scaling-stroke">
          CodeSense
        </text>
      </g>
    </svg>
  );
}

function ExampleLine({ number, code = "", marked = false }: { number: number; code?: string; marked?: boolean }) {
  return (
    <div className={cn("flex min-w-max bg-[#eaf8f0] pr-5 whitespace-pre", marked && "shadow-[inset_4px_0_var(--color-high)]")}>
      <span className="w-12 shrink-0 pr-3 text-right text-ink-faint select-none">{number}</span>
      <span className="w-5 shrink-0 text-ink-faint select-none">+</span>
      <code>{code}</code>
    </div>
  );
}
