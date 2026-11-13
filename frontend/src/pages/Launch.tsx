// Launch: generate a stage-aware launch plan; checklist persists; push items to tasks.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ListPlus } from "lucide-react";
import { apiGet, apiPatch, apiPost } from "@/lib/api";
import type { LaunchPlan } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import Lumio from "@/components/Lumio";
import TaskList from "@/components/TaskList";
import { EmptyState, NoProject, PageHeader, ProviderNote, SectionCard, SkeletonBlock } from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { errorFrom } from "@/pages/Login";

export default function Launch() {
  const { activeProject } = useDash();
  const projectId = activeProject?.id;
  const queryClient = useQueryClient();
  const [goal, setGoal] = useState("");
  const [weeks, setWeeks] = useState(6);

  const plan = useQuery({
    queryKey: ["launch", projectId],
    queryFn: () => apiGet<LaunchPlan | null>(`/launch/plans/${projectId}`),
    enabled: !!projectId,
  });

  const generate = useMutation({
    mutationFn: () => apiPost<LaunchPlan>("/launch/plans", { project_id: projectId, goal, window_weeks: weeks }),
    onSuccess: (p) => {
      queryClient.setQueryData(["launch", projectId], p);
      queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
      toast.success("Launch plan ready");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const toggle = useMutation({
    mutationFn: ({ item_id, done }: { item_id: string; done: boolean }) =>
      apiPatch<LaunchPlan>(`/launch/plans/${projectId}/checklist`, { item_id, done }),
    onSuccess: (p) => queryClient.setQueryData(["launch", projectId], p),
    onError: (e) => toast.error(errorFrom(e)),
  });

  const push = useMutation({
    mutationFn: () => apiPost<{ created: number }>(`/launch/plans/${projectId}/push-tasks`),
    onSuccess: (r) => {
      queryClient.invalidateQueries({ queryKey: ["tasks", projectId] });
      queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
      toast.success(r.created ? `${r.created} checklist items added to your tasks` : "All open items are already tasks");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  if (!projectId) return <NoProject />;
  const p = plan.data;
  const c = p?.content;
  const checklist = c?.checklist ?? [];
  const doneCount = checklist.filter((i) => i.done).length;
  const groups = Array.from(new Set(checklist.map((i) => i.group)));

  return (
    <div className="flex flex-col gap-6" data-testid="launch-page">
      <PageHeader title="Launch" description="Take it to market with a dated plan, a real checklist and tasks you can track to done." />

      <SectionCard title={p ? "Regenerate launch plan" : "Create your launch plan"}>
        <form
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault();
            generate.mutate();
          }}
          data-testid="launch-form"
        >
          <div className="flex flex-1 flex-col gap-1.5">
            <Label htmlFor="launch-goal">Launch goal</Label>
            <Input id="launch-goal" value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="e.g. 50 paying customers in the first month" data-testid="launch-goal-input" />
          </div>
          <div className="flex w-32 flex-col gap-1.5">
            <Label htmlFor="launch-weeks">Weeks</Label>
            <Input id="launch-weeks" type="number" min={1} max={26} value={weeks} onChange={(e) => setWeeks(Math.min(26, Math.max(1, Number(e.target.value) || 1)))} data-testid="launch-weeks-input" />
          </div>
          <Button type="submit" disabled={generate.isPending} data-testid="launch-generate-button">
            {generate.isPending ? "Planning…" : p ? "Regenerate" : "Generate plan"}
          </Button>
        </form>
        {p ? <p className="mt-2 text-[11px] text-[#92400E]">Regenerating resets the checklist. Tasks already pushed stay on your dashboard.</p> : null}
      </SectionCard>

      {generate.isPending ? (
        <SectionCard>
          <div className="flex flex-col items-center gap-3 py-16">
            <Lumio mood="shipping" size="lg" className="motion-safe:animate-pulse" />
            <p className="text-sm text-[#5C5862]">Lumio is mapping your launch…</p>
          </div>
        </SectionCard>
      ) : plan.isLoading ? (
        <SkeletonBlock className="h-80" />
      ) : !p || !c ? (
        <EmptyState mood="shipping" title="No launch plan yet" message="Set a goal and a time window — Lumio builds a phased plan, checklist, channel ideas, emails and landing copy." />
      ) : (
        <div className="grid gap-6 lg:grid-cols-12" data-testid="launch-plan">
          <div className="flex flex-col gap-6 lg:col-span-7">
            <ProviderNote provider={p.provider} />
            <SectionCard title="Strategy">
              <p className="text-sm leading-relaxed text-[#121214]">{c.strategy}</p>
            </SectionCard>
            <SectionCard title="Timeline" testId="launch-timeline">
              <ol className="relative flex flex-col gap-5 border-l border-[#E8E4DD] pl-5">
                {c.phases.map((ph) => (
                  <li key={ph.phase} className="relative">
                    <span className="absolute -left-[1.6rem] top-1 h-3 w-3 rounded-full border-2 border-[#121214] bg-[#E5FF00]" />
                    <p className="text-sm font-semibold text-[#121214]">
                      {ph.phase} <span className="font-mono text-xs font-normal text-[#6B4CFF]">{ph.window}</span>
                    </p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-[#5C5862]">
                      {ph.items.map((it) => <li key={it}>{it}</li>)}
                    </ul>
                  </li>
                ))}
              </ol>
            </SectionCard>
            <div className="grid gap-6 md:grid-cols-2">
              <SectionCard title="Marketing channels">
                <ul className="flex flex-col gap-2 text-sm">
                  {c.marketing_channels.map((m) => (
                    <li key={m.channel}><span className="font-semibold">{m.channel}:</span> <span className="text-[#5C5862]">{m.tactic}</span></li>
                  ))}
                </ul>
              </SectionCard>
              <SectionCard title="Social content ideas">
                <ul className="list-disc space-y-1 pl-5 text-sm">{c.social_content_ideas.map((s) => <li key={s}>{s}</li>)}</ul>
              </SectionCard>
              <SectionCard title="Email campaigns">
                <ul className="flex flex-col gap-2 text-sm">
                  {c.email_campaigns.map((e) => (
                    <li key={e.campaign}><span className="font-semibold">{e.campaign}:</span> <span className="text-[#5C5862]">{e.angle}</span></li>
                  ))}
                </ul>
              </SectionCard>
              <SectionCard title="Landing page copy">
                <p className="text-sm font-semibold">{c.landing_copy.headline}</p>
                <p className="mt-1 text-xs text-[#5C5862]">{c.landing_copy.subhead}</p>
                <p className="mt-2 text-xs"><span className="font-semibold">CTA:</span> {c.landing_copy.cta}</p>
                <p className="mt-1 text-xs text-[#8A8494]">Sections: {c.landing_copy.sections.join(" → ")}</p>
              </SectionCard>
            </div>
            <SectionCard title="Customer acquisition plan">
              <ol className="flex flex-col gap-2 text-sm">
                {c.acquisition_plan.map((a, i) => (
                  <li key={a.step} className="flex gap-3">
                    <span className="font-mono text-xs text-[#6B4CFF]">{String(i + 1).padStart(2, "0")}</span>
                    <span><span className="font-semibold">{a.step}</span> — <span className="text-[#5C5862]">{a.detail}</span></span>
                  </li>
                ))}
              </ol>
            </SectionCard>
          </div>

          <div className="flex flex-col gap-6 lg:col-span-5">
            <SectionCard
              title={`Pre-launch checklist · ${doneCount}/${checklist.length}`}
              testId="launch-checklist"
              action={
                <Button variant="outline" size="sm" onClick={() => push.mutate()} disabled={push.isPending} data-testid="launch-push-tasks-button">
                  <ListPlus className="h-4 w-4" /> Push to tasks
                </Button>
              }
            >
              <div className="mb-3 h-1.5 w-full overflow-hidden rounded-full bg-[#F4F0EB]">
                <div className="h-full rounded-full bg-[#121214] transition-[width] duration-300" style={{ width: `${checklist.length ? (doneCount / checklist.length) * 100 : 0}%` }} />
              </div>
              {doneCount === checklist.length && checklist.length > 0 ? (
                <div className="mb-3 flex items-center gap-2 rounded-lg bg-[#F5FCC2] p-2 text-xs font-semibold text-[#3D4400]">
                  <Lumio mood="celebrating" size="sm" /> Milestone unlocked — every launch item is done!
                </div>
              ) : null}
              <div className="flex flex-col gap-4">
                {groups.map((g) => (
                  <div key={g}>
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-[#8A8494]">{g}</p>
                    <ul className="flex flex-col gap-1.5">
                      {checklist.filter((i) => i.group === g).map((i) => (
                        <li key={i.id} className="flex items-start gap-2.5 text-sm">
                          <Checkbox
                            checked={!!i.done}
                            onCheckedChange={(v) => toggle.mutate({ item_id: i.id, done: !!v })}
                            className="mt-0.5"
                            data-testid={`launch-checklist-${i.id}`}
                          />
                          <span className={i.done ? "text-[#8A8494] line-through" : "text-[#121214]"}>{i.label}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </SectionCard>
            <SectionCard title="Launch tasks & deadlines" testId="launch-tasks">
              <TaskList projectId={projectId} />
            </SectionCard>
          </div>
        </div>
      )}
    </div>
  );
}
