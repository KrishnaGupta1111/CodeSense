export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type User = {
  id: number;
  login: string;
  avatar_url: string | null;
};

export type Repo = {
  github_repo_id: number;
  full_name: string;
  private: boolean;
  default_branch: string;
  installation_id: number;
};

export type ReviewStatus = "pending" | "running" | "completed" | "failed";

export type PullRequest = {
  number: number;
  title: string;
  author: string;
  head_sha: string;
  updated_at: string;
  url: string;
  latest_review: { id: number; status: ReviewStatus; head_sha: string } | null;
};

export type Severity = "high" | "medium" | "low";

export type Agent = "security" | "correctness" | "testing";

export type Finding = {
  agent: Agent;
  file_path: string;
  line: number;
  severity: Severity;
  title: string;
  explanation: string;
  suggested_fix: string;
};

export type Review = {
  id: number;
  repo: string;
  pr_number: number;
  pr_title: string;
  head_sha: string;
  trigger: string;
  status: ReviewStatus;
  error: string | null;
  tokens_used: number | null;
  github_review_id: number | null;
  created_at: string;
  completed_at: string | null;
  findings: Finding[];
};
