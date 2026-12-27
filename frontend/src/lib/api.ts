export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// the github page where you choose which repos our app can see
const GITHUB_APP = process.env.NEXT_PUBLIC_GITHUB_APP ?? "codesense-krishna-dev";
export const CHOOSE_REPOS_URL = `https://github.com/apps/${GITHUB_APP}/installations/new`;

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

// what one agent did during a review
export type AgentRun = {
  agent: Agent;
  status: "pending" | "running" | "completed" | "failed" | "skipped" | "stopped";
  searches: { query: string; found: string[] }[];
  findings_count: number | null; // before problems found by two agents are merged
};

// one row of the review history, with counts instead of the findings
export type ReviewSummary = {
  id: number;
  repo: string;
  pr_number: number;
  pr_title: string;
  trigger: string;
  status: ReviewStatus;
  created_at: string;
  completed_at: string | null;
  severities: Record<Severity, number>;
  agents: Record<Agent, number>;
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
  agents: AgentRun[];
};

export type ReviewFile = {
  path: string;
  status: string;
  additions: number;
  deletions: number;
  patch: string | null; // null when the file was skipped
  skipped: string | null; // why the agents didn't review it
};

// outdated = the pull request has newer commits than the reviewed one
export type ReviewFiles = { outdated: boolean; files: ReviewFile[] };

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, method: "GET" | "POST" = "GET"): Promise<T> {
  // credentials: "include" sends the session cookie along with the request
  const res = await fetch(`${API_URL}${path}`, { method, credentials: "include" });
  if (!res.ok) {
    // fastapi puts the message in "detail"
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, typeof body?.detail === "string" ? body.detail : "Something went wrong");
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const getMe = () => request<User>("/me");
export const signOut = () => request<void>("/auth/logout", "POST");
export const getRepos = () => request<Repo[]>("/repos");
export const getPulls = (repo: string) => request<PullRequest[]>(`/repos/${repo}/pulls`);
export const getReviews = () => request<ReviewSummary[]>("/reviews");
export const getReview = (id: string) => request<Review>(`/reviews/${id}`);
export const getReviewFiles = (id: string) => request<ReviewFiles>(`/reviews/${id}/files`);
export const startReview = (repo: string, prNumber: number) =>
  request<{ id: number; status: ReviewStatus; head_sha: string }>(`/repos/${repo}/pulls/${prNumber}/reviews`, "POST");
