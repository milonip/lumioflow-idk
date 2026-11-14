// Settings: profile, password, project details/delete, AI provider status.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiDelete, apiPatch, apiPost } from "@/lib/api";
import { endSession } from "@/lib/session";
import type { Project, Stage, User } from "@/types";
import { STAGE_LABELS } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import { AiModeBadge, ConfirmDialog, PageHeader, SectionCard } from "@/components/shared";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { errorFrom } from "@/lib/errors";
import { NotificationSettings } from "@/components/NotificationSettings";
import { AiUsageCard, LoginActivity } from "@/components/AccountActivity";
import { SettingsBillingCard } from "@/components/BillingPanels";

export default function Settings() {
  const { me, activeProject, aiStatus, projects, selectProject } = useDash();
  const queryClient = useQueryClient();
  const [name, setName] = useState(me.name);
  const [pw, setPw] = useState({ current: "", next: "" });
  const [proj, setProj] = useState({ name: "", description: "", stage: "exploring_idea" as Stage });
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (activeProject) setProj({ name: activeProject.name, description: activeProject.description, stage: activeProject.stage });
  }, [activeProject]);

  const saveProfile = useMutation({
    mutationFn: () => apiPatch<User>("/auth/profile", { name: name.trim() }),
    onSuccess: (u) => {
      queryClient.setQueryData(["me"], u);
      toast.success("Profile updated");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const changePw = useMutation({
    mutationFn: () => apiPost("/auth/password", { current_password: pw.current, new_password: pw.next }),
    onSuccess: () => {
      setPw({ current: "", next: "" });
      toast.success("Password changed");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const saveProject = useMutation({
    mutationFn: () => apiPatch<Project>(`/projects/${activeProject!.id}`, proj),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["summary", activeProject!.id] });
      toast.success("Project updated");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const deleteProject = useMutation({
    mutationFn: () => apiDelete(`/projects/${activeProject!.id}`),
    onSuccess: () => {
      const remaining = projects.filter((p) => p.id !== activeProject!.id);
      if (remaining[0]) selectProject(remaining[0].id);
      queryClient.invalidateQueries();
      setConfirmDelete(false);
      toast.success("Project and all its data deleted");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  return (
    <div className="flex flex-col gap-6" data-testid="settings-page">
      <PageHeader title="Settings" description="Your account, project, billing, email notifications and login activity." />
      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard title="Profile" testId="settings-profile">
          <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); saveProfile.mutate(); }}>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="s-name">Name</Label>
              <Input id="s-name" value={name} onChange={(e) => setName(e.target.value)} data-testid="settings-name-input" />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label>Email</Label>
              <Input value={me.email} disabled data-testid="settings-email" />
            </div>
            <Button type="submit" size="sm" className="w-fit" disabled={!name.trim() || name === me.name || saveProfile.isPending} data-testid="settings-profile-save">
              Save profile
            </Button>
          </form>
        </SectionCard>

        <SectionCard title="Password" testId="settings-password">
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (pw.next.length < 8) return toast.error("New password must be at least 8 characters.");
              changePw.mutate();
            }}
          >
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="s-cur">Current password</Label>
              <Input id="s-cur" type="password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} data-testid="settings-current-password-input" />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="s-new">New password</Label>
              <Input id="s-new" type="password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} placeholder="At least 8 characters" data-testid="settings-new-password-input" />
            </div>
            <div className="flex items-center gap-2">
              <Button type="submit" size="sm" disabled={!pw.current || !pw.next || changePw.isPending} data-testid="settings-password-save">
                Change password
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={() => void endSession()} data-testid="settings-logout-button">
                Log out
              </Button>
            </div>
          </form>
        </SectionCard>

        {activeProject ? (
          <SectionCard title="Project" testId="settings-project">
            <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); saveProject.mutate(); }}>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="s-pname">Project name</Label>
                <Input id="s-pname" value={proj.name} onChange={(e) => setProj({ ...proj, name: e.target.value })} data-testid="settings-project-name-input" />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="s-pdesc">Description</Label>
                <Textarea id="s-pdesc" rows={3} value={proj.description} onChange={(e) => setProj({ ...proj, description: e.target.value })} data-testid="settings-project-description-input" />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label>Stage</Label>
                <Select value={proj.stage} onValueChange={(v) => setProj({ ...proj, stage: v as Stage })}>
                  <SelectTrigger data-testid="settings-project-stage-select">
                    <SelectValue>{(v) => STAGE_LABELS[v as Stage]}</SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {(Object.keys(STAGE_LABELS) as Stage[]).map((s) => (
                      <SelectItem key={s} value={s}>{STAGE_LABELS[s]}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button type="submit" size="sm" disabled={!proj.name.trim() || saveProject.isPending} data-testid="settings-project-save">
                  Save project
                </Button>
                <Link to={`/onboarding?project=${activeProject.id}`} className={buttonVariants({ variant: "outline", size: "sm" })} data-testid="settings-edit-onboarding-link">
                  Edit onboarding answers
                </Link>
                <Link to="/onboarding?new=1" className={buttonVariants({ variant: "outline", size: "sm" })} data-testid="settings-new-project-onboarding-link">
                  Start another project (guided)
                </Link>
              </div>
              <div className="mt-3 border-t border-[#E8E4DD] pt-3">
                <Button type="button" variant="destructive" size="sm" onClick={() => setConfirmDelete(true)} data-testid="settings-project-delete-button">
                  Delete this project
                </Button>
              </div>
            </form>
          </SectionCard>
        ) : null}

        <SettingsBillingCard />

        <NotificationSettings />

        <LoginActivity />

        <AiUsageCard />

      </div>

      <ConfirmDialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title={`Delete "${activeProject?.name ?? ""}"?`}
        description="This permanently deletes the project and everything in it: tasks, goals, research, validation, strategy, financials, brand, launch plans, conversations and Business Brain records."
        confirmLabel="Delete project"
        onConfirm={() => deleteProject.mutate()}
        busy={deleteProject.isPending}
      />
    </div>
  );
}
