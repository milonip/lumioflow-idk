// Active project selection: react-query owns the list; localStorage owns the pick.
import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { apiGet } from "@/lib/api";
import type { AiStatus, Project } from "@/types";

const ACTIVE_KEY = "lumioflow.activeProjectId";

export function useProjects() {
  return useQuery({ queryKey: ["projects"], queryFn: () => apiGet<Project[]>("/projects") });
}

export function useAiStatus() {
  return useQuery({
    queryKey: ["aiStatus"],
    queryFn: () => apiGet<AiStatus>("/ai/status"),
    staleTime: 5 * 60_000,
  });
}

export function getStoredProjectId(): string | null {
  return localStorage.getItem(ACTIVE_KEY);
}

export function setActiveProjectId(id: string) {
  localStorage.setItem(ACTIVE_KEY, id);
}

/** Resolves the active project from a list, respecting the stored pick. */
export function pickActiveProject(projects: Project[] | undefined): Project | undefined {
  if (!projects || projects.length === 0) return undefined;
  const stored = getStoredProjectId();
  if (stored) {
    const found = projects.find((p) => p.id === stored);
    if (found) return found;
  }
  return projects[0];
}

/** Keeps the stored id pointing at a real project after deletions. */
export function useSyncActiveProject(projects: Project[] | undefined, activeId: string | undefined) {
  useEffect(() => {
    if (!projects || projects.length === 0) return;
    if (!activeId || !projects.some((p) => p.id === activeId)) {
      setActiveProjectId(projects[0].id);
    }
  }, [projects, activeId]);
}
