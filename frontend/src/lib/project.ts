// Active project: the pick is stored server-side on the user (PUT /auth/active-project),
// so nothing about the workspace lives in browser storage.
import { useQuery } from "@tanstack/react-query";
import { apiGet, apiPut } from "@/lib/api";
import type { AiStatus, BillingStatus, Project, User } from "@/types";

export function useProjects() {
  return useQuery({ queryKey: ["projects"], queryFn: () => apiGet<Project[]>("/projects") });
}

export function useAiStatus() {
  return useQuery({ queryKey: ["aiStatus"], queryFn: () => apiGet<AiStatus>("/ai/status"), staleTime: 5 * 60_000 });
}

export function useBilling(enabled = true) {
  return useQuery({
    queryKey: ["billing"],
    queryFn: () => apiGet<BillingStatus>("/billing/status"),
    enabled,
    staleTime: 60_000,
  });
}

export function saveActiveProject(id: string) {
  return apiPut<User>("/auth/active-project", { project_id: id });
}

/** Resolves the active project: the user's saved pick if it still exists, else the most recent. */
export function pickActiveProject(projects: Project[] | undefined, preferredId: string | null | undefined) {
  if (!projects || projects.length === 0) return undefined;
  return projects.find((p) => p.id === preferredId) ?? projects[0];
}
