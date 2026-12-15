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

export type PullRequest = {
  number: number;
  title: string;
  author: string;
  head_sha: string;
  updated_at: string;
  url: string;
};
