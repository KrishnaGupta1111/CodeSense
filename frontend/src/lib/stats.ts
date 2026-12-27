import type { Agent, Finding, ReviewSummary, Severity } from "@/lib/api";

export const SEVERITIES: Severity[] = ["high", "medium", "low"];
export const AGENTS: Agent[] = ["security", "correctness", "testing"];

export type SeverityCounts = Record<Severity, number>;
export type AgentCounts = Record<Agent, number>;

export function problemCount(counts: SeverityCounts): number {
  return counts.high + counts.medium + counts.low;
}

// reviews of the last `days` days, today included
export function inLastDays(reviews: ReviewSummary[], days: number): ReviewSummary[] {
  const start = daysAgo(days - 1);
  return reviews.filter((review) => new Date(review.created_at) >= start);
}

export function summarize(reviews: ReviewSummary[]) {
  const severities: SeverityCounts = { high: 0, medium: 0, low: 0 };
  const agents: AgentCounts = { security: 0, correctness: 0, testing: 0 };

  for (const review of reviews) {
    for (const severity of SEVERITIES) severities[severity] += review.severities[severity];
    for (const agent of AGENTS) agents[agent] += review.agents[agent];
  }
  return { severities, agents, problems: problemCount(severities) };
}

export function countFindings(findings: Finding[]) {
  const severities: SeverityCounts = { high: 0, medium: 0, low: 0 };
  const agents: AgentCounts = { security: 0, correctness: 0, testing: 0 };
  for (const finding of findings) {
    severities[finding.severity] += 1;
    agents[finding.agent] += 1;
  }
  return { severities, agents };
}

// problems found on each day, oldest first. days without reviews stay in as zeros
export function problemsPerDay(reviews: ReviewSummary[], days: number) {
  return Array.from({ length: days }, (_, i) => {
    const date = daysAgo(days - 1 - i);
    const reviewed = reviews.filter((review) => new Date(review.created_at).toDateString() === date.toDateString());
    return { date, reviews: reviewed.length, counts: summarize(reviewed).severities };
  });
}

// midnight, that many days ago. setDate handles months and clock changes
function daysAgo(days: number): Date {
  const date = new Date();
  date.setHours(0, 0, 0, 0);
  date.setDate(date.getDate() - days);
  return date;
}
