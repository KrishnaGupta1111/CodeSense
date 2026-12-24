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
  const seconds: number[] = [];

  for (const review of reviews) {
    for (const severity of SEVERITIES) severities[severity] += review.severities[severity];
    for (const agent of AGENTS) agents[agent] += review.agents[agent];
    if (review.status === "completed" && review.completed_at) {
      seconds.push((Date.parse(review.completed_at) - Date.parse(review.created_at)) / 1000);
    }
  }
  return { severities, agents, problems: problemCount(severities), medianSeconds: median(seconds) };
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

// the median, because one stuck review would ruin an average
function median(values: number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

// midnight, that many days ago. setDate handles months and clock changes
function daysAgo(days: number): Date {
  const date = new Date();
  date.setHours(0, 0, 0, 0);
  date.setDate(date.getDate() - days);
  return date;
}
