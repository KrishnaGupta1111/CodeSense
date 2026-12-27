import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import {
  ApiError,
  getMe,
  getPulls,
  getRepos,
  getReview,
  getReviewFiles,
  getReviews,
  signOut,
  startReview,
  type ReviewStatus,
} from "@/lib/api";

export function isActive(status: ReviewStatus | undefined) {
  return status === "pending" || status === "running";
}

// null = not signed in
export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: () =>
      getMe().catch((error) => {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }),
    staleTime: 5 * 60 * 1000,
  });
}

export function useSignOut() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: signOut,
    onSuccess: () => {
      queryClient.setQueryData(["me"], null);
      // the next person to sign in must not see this user's data
      queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" });
    },
    onError: () => toast.error("Couldn't sign out, please try again"),
  });
}

export function useRepos() {
  return useQuery({ queryKey: ["repos"], queryFn: getRepos });
}

export function usePulls(repo: string) {
  return useQuery({
    queryKey: ["pulls", repo],
    queryFn: () => getPulls(repo),
    // keep the statuses fresh while something is being reviewed
    refetchInterval: (query) => (query.state.data?.some((pr) => isActive(pr.latest_review?.status)) ? 5000 : false),
  });
}

export function useReviews() {
  return useQuery({
    queryKey: ["reviews"],
    queryFn: getReviews,
    refetchInterval: (query) => (query.state.data?.some((review) => isActive(review.status)) ? 5000 : false),
  });
}

export function useReview(id: string) {
  return useQuery({
    queryKey: ["review", id],
    queryFn: () => getReview(id),
    // the review runs in the background, so keep asking until it's done
    refetchInterval: (query) => (isActive(query.state.data?.status) ? 3000 : false),
  });
}

export function useReviewFiles(id: string) {
  // the diff of a commit never changes, only the "outdated" flag can
  return useQuery({ queryKey: ["review-files", id], queryFn: () => getReviewFiles(id), staleTime: 60_000 });
}

export function useStartReview(repo: string) {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: (prNumber: number) => startReview(repo, prNumber),
    onSuccess: (review) => {
      queryClient.invalidateQueries({ queryKey: ["pulls", repo] });
      queryClient.invalidateQueries({ queryKey: ["reviews"] });
      // a retry keeps the same review id, so its old "failed" result has to go
      queryClient.invalidateQueries({ queryKey: ["review", String(review.id)] });
      router.push(`/reviews/${review.id}`);
    },
    onError: (error) =>
      toast.error("Couldn't start the review", {
        description: error instanceof ApiError ? error.message : "The backend didn't answer",
      }),
  });
}
