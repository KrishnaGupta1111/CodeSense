import { Bug, FlaskConical, Shield, type LucideIcon } from "lucide-react";

import type { Agent, Severity } from "@/lib/api";
import { cn } from "@/lib/utils";

export const SEVERITY_COLORS: Record<Severity, string> = {
  high: "bg-high",
  medium: "bg-medium",
  low: "bg-low",
};

const SEVERITY_PILLS: Record<Severity, string> = {
  high: "bg-high-soft text-high-ink",
  medium: "bg-medium-soft text-medium-ink",
  low: "bg-low-soft text-low-ink",
};

// agents get an icon and no color, so color always means severity
export const AGENT_ICONS: Record<Agent, LucideIcon> = {
  security: Shield,
  correctness: Bug,
  testing: FlaskConical,
};

export function Pill({ className, ...props }: React.ComponentProps<"span">) {
  return (
    <span
      className={cn(
        "inline-flex h-6.5 items-center gap-1.5 rounded-full px-2.5 text-xs font-medium whitespace-nowrap [&_svg]:size-3.5",
        className,
      )}
      {...props}
    />
  );
}

export function SeverityPill({ severity, count }: { severity: Severity; count?: number }) {
  return (
    <Pill className={cn("capitalize", SEVERITY_PILLS[severity])}>
      <span className={cn("size-2 rounded-full", SEVERITY_COLORS[severity])} />
      {count} {severity}
    </Pill>
  );
}

export function AgentLabel({ agent, iconClass }: { agent: Agent; iconClass?: string }) {
  const Icon = AGENT_ICONS[agent];
  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-ink-muted">
      <Icon className={cn("size-4", iconClass)} strokeWidth={1.75} />
      <span>
        <span className="capitalize">{agent}</span> agent
      </span>
    </span>
  );
}
