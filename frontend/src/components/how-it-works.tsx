import { Bug, Check, FlaskConical, GitPullRequest, Shield, type LucideIcon } from "lucide-react";

import icon from "@/app/icon.svg";
import { cn } from "@/lib/utils";

const STEPS = [
  {
    art: <OpenArt />,
    title: "You open a pull request",
    text: "The review starts by itself. New commits get a new review.",
  },
  {
    art: <ContextArt />,
    title: "It reads the code around it",
    text: "What your change uses, who calls it, and similar code from the rest of the repo.",
  },
  {
    art: <AgentsArt />,
    title: "Three agents review it",
    text: "Security, correctness and testing at the same time, without repeating each other.",
  },
  {
    art: <CommentArt />,
    title: "You get comments",
    text: "On the exact line, with a suggested fix. It never approves or merges.",
  },
];

export function HowItWorks() {
  return (
    <section className="overflow-hidden rounded-3xl bg-surface shadow-float">
      <h2 className="px-5 pt-7 pb-6 text-2xl font-semibold tracking-tight sm:text-3xl">How a review works</h2>
      <ol className="grid border-t border-line sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map(({ art, title, text }) => (
          // lines between the steps, for one, two and four columns
          <li
            key={title}
            className="border-line p-5 not-first:border-t sm:nth-2:border-t-0 sm:even:border-l lg:border-t-0! lg:not-first:border-l"
          >
            <svg
              viewBox="0 0 280 180"
              aria-hidden
              className="w-full rounded-xl bg-raised bg-[radial-gradient(var(--color-line-strong)_1px,transparent_1px)] bg-size-[14px_14px]"
            >
              {art}
            </svg>
            <h3 className="mt-5 text-lg leading-6 font-semibold tracking-tight">{title}</h3>
            <p className="mt-1.5 text-ink-muted">{text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

// a branch leaves main, and its last commit goes to codesense
function OpenArt() {
  return (
    <>
      <path d="M0 48H280" className="stroke-line-strong" strokeWidth="2.5" />
      <path d="M52 48c26 0 20 68 48 68h48" fill="none" className="stroke-accent" strokeWidth="2.5" />
      <Flow d="M148 116h52" />
      {[52, 150, 236].map((x) => (
        <circle key={x} cx={x} cy="48" r="6" className="fill-surface stroke-line-strong" strokeWidth="2.5" />
      ))}
      {[108, 148].map((x) => (
        <circle key={x} cx={x} cy="116" r="6" className="fill-surface stroke-accent" strokeWidth="2.5" />
      ))}
      <text x="14" y="32" className="fill-ink-muted font-mono text-[13px]">
        main
      </text>
      <text x="82" y="146" className="fill-accent-strong font-mono text-[13px]">
        your changes
      </text>
      <image href={icon.src} x="202" y="94" width="44" height="44" />
    </>
  );
}

// the changed function, and the code related to it
function ContextArt() {
  return (
    <>
      <Flow d="M72 54C72 78 116 62 124 90" />
      <Flow d="M208 54C208 78 164 62 156 90" />
      <Flow d="M72 126C72 102 116 118 124 90" />
      <Flow d="M208 126C208 102 164 118 156 90" />
      <Chip x={14} y={22} width={116} label="delete_user" />
      <Chip x={150} y={22} width={116} label="require_admin" />
      <Chip x={14} y={126} width={116} label="admin_page" />
      <Chip x={150} y={126} width={116} label="get_db" />
      <Chip x={90} y={74} width={100} label="ban_user" main />
    </>
  );
}

// one pull request, three agents side by side, one review
function AgentsArt() {
  const agents: [LucideIcon, string, number][] = [
    [Shield, "Security", 38],
    [Bug, "Correctness", 90],
    [FlaskConical, "Testing", 142],
  ];
  return (
    <>
      {agents.map(([Icon, name, y]) => (
        <g key={name}>
          <Flow d={`M44 90C60 90 54 ${y} 72 ${y}`} />
          <Flow d={`M200 ${y}c18 0 12 ${90 - y} 32 ${90 - y}`} />
          <rect x="72" y={y - 18} width="128" height="36" rx="10" className="fill-surface stroke-line-strong" />
          <Icon x="84" y={y - 8} width="16" height="16" strokeWidth={1.75} className="text-accent" />
          <text x="109" y={y + 4.5} className="fill-ink text-[13.5px] font-medium">
            {name}
          </text>
        </g>
      ))}
      <circle cx="30" cy="90" r="17" className="fill-surface stroke-line-strong" />
      <GitPullRequest x="22" y="82" width="16" height="16" className="text-ink-muted" />
      <circle cx="249" cy="90" r="17" className="fill-accent" />
      <Check x="240" y="81" width="18" height="18" strokeWidth={2.5} className="text-white" />
    </>
  );
}

// a comment under one line of code
function CommentArt() {
  return (
    <>
      <rect x="20" y="18" width="240" height="144" rx="12" className="fill-surface stroke-line-strong" />
      <Lines y={36} widths={[70, 46]} />
      <rect x="20.5" y="50" width="239" height="24" className="fill-high-soft" />
      <rect x="20" y="50" width="4" height="24" className="fill-high" />
      <Lines y={62} widths={[44, 92]} />
      <rect x="38" y="84" width="204" height="66" rx="10" className="fill-raised stroke-line-strong" />
      <circle cx="58" cy="104" r="11" className="fill-surface stroke-line-strong" />
      <Shield x="51.5" y="97.5" width="13" height="13" className="text-ink-muted" />
      <rect x="77" y="94" width="52" height="20" rx="10" className="fill-high-soft" />
      <circle cx="87" cy="104" r="3" className="fill-high" />
      <text x="95" y="108.5" className="fill-high-ink text-[13px] font-medium">
        High
      </text>
      <rect x="48" y="122" width="184" height="20" rx="6" className="fill-ok-soft" />
      <text x="56" y="136.5" className="fill-ok-ink font-mono text-[13px]">
        + require_admin(user)
      </text>
    </>
  );
}

// a dashed line that slowly moves forward
function Flow({ d }: { d: string }) {
  return <path d={d} fill="none" strokeWidth="1.75" strokeDasharray="4 5" className="animate-flow stroke-accent" />;
}

function Chip({ x, y, width, label, main = false }: { x: number; y: number; width: number; label: string; main?: boolean }) {
  return (
    <g>
      <rect
        x={x}
        y={y}
        width={width}
        height="32"
        rx="9"
        className={main ? "fill-accent" : "fill-surface stroke-line-strong"}
      />
      <text
        x={x + width / 2}
        y={y + 20.5}
        textAnchor="middle"
        className={cn("font-mono text-[13px]", main ? "fill-white font-medium" : "fill-ink")}
      >
        {label}
      </text>
    </g>
  );
}

// gray bars that stand for a line of code
function Lines({ y, widths }: { y: number; widths: number[] }) {
  return widths.map((width, i) => (
    <rect
      key={i}
      x={38 + widths.slice(0, i).reduce((sum, w) => sum + w + 8, 0)}
      y={y - 3}
      width={width}
      height="6"
      rx="3"
      className="fill-line-strong"
    />
  ));
}
