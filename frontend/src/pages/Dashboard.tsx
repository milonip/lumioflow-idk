// Founder Dashboard: welcome, AI panel, project overview, priorities, goals, toolkit.
import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Check, Compass, FlaskConical, IndianRupee, Palette, Rocket, Target } from "lucide-react";
import { apiGet } from "@/lib/api";
import type { DashboardSummary } from "@/types";
import { STAGE_LABELS } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import CoFounderChat from "@/components/CoFounderChat";
import GoalsPanel from "@/components/GoalsPanel";
import TaskList from "@/components/TaskList";
import { NoProject, SectionCard, SkeletonBlock, StatCard, formatDate } from "@/components/shared";

const TOOLKIT = [
  { to: "/dashboard/discover", key: "discover", label: "Discover", copy: "Research markets & problems", icon: Compass },
  { to: "/dashboard/validate", key: "validate", label: "Validate", copy: "Test assumptions with evidence", icon: FlaskConical },
  { to: "/dashboard/strategy", key: "strategy", label: "Strategy", copy: "Canvas, pricing, GTM", icon: Target },
  { to: "/dashboard/financials", key: "financials", label: "Financials", copy: "Projections & break-even", icon: IndianRupee },
  { to: "/dashboard/brand", key: "brand", label: "Brand & Product", copy: "Positioning, MVP, PRD", icon: Palette },
  { to: "/dashboard/launch", key: "launch", label: "Launch", copy: "Plan, checklist, timeline", icon: Rocket },
];

function greeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  return "Good evening";
}

export default function Dashboard() {
  const { me, activeProject, aiStatus } = useDash();
  const [conversationId, setConversationId] = useState<string | null>(null);
  const projectId = activeProject?.id;

  const summary = useQuery({
    queryKey: ["summary", projectId],
    queryFn: () => apiGet<DashboardSummary>(`/dashboard/summary?project_id=${projectId}`),
    enabled: !!projectId,
  });

  if (!activeProject || !projectId) return <NoProject />;
  const s = summary.data;

  return (
    <div className="flex flex-col gap-6 sm:gap-8" data-testid="dashboard-page">
      {/* Welcome */}
      <div className="flex flex-col gap-1">
        <p className="text-sm text-[#8A8494]" data-testid="dashboard-greeting">
          {greeting()}, {me.name.split(" ")[0]}
        </p>
        <h1 className="text-2xl font-bold tracking-tight text-[#121214] sm:text-3xl" data-testid="dashboard-project-name">
          {activeProject.name}
        </h1>
      </div>

      {/* Metric ribbon */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="dashboard-metrics">
        {summary.isLoading || !s ? (
          [0, 1, 2, 3].map((i) => <SkeletonBlock key={i} className="h-[5.5rem]" />)
        ) : (
          <>
            <StatCard label="Progress" value={`${s.progress}%`} hint="Modules + tasks completed" tone="lime" />
            <StatCard label="Open priorities" value={s.tasks.open} hint={`${s.tasks.completed} completed`} />
            <StatCard
              label="Overdue"
              value={s.tasks.overdue}
              hint={s.tasks.overdue ? "Needs attention" : "All on track"}
              tone={s.tasks.overdue ? "danger" : "default"}
            />
            <StatCard label="Business Brain" value={s.brain_docs} hint="Saved knowledge records" tone="purple" />
          </>
        )}
      </div>

      {/* Main asymmetric grid */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="flex flex-col gap-6 lg:col-span-7">
          <SectionCard title="Daily priorities" testId="dashboard-priorities">
            <TaskList projectId={projectId} />
          </SectionCard>

          <SectionCard
            title="Project overview"
            testId="dashboard-overview"
            action={
              <Link
                to="/dashboard/settings"
                className="text-xs font-medium text-[#6B4CFF] hover:underline"
                data-testid="overview-edit-link"
              >
                Edit
              </Link>
            }
          >
            <div className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full border border-[#E5FF00]/60 bg-[#F5FCC2] px-2.5 py-0.5 text-xs font-semibold text-[#3D4400]" data-testid="overview-stage">
                  {STAGE_LABELS[activeProject.stage]}
                </span>
                <span className="text-xs text-[#8A8494]">Started {formatDate(activeProject.created_at)}</span>
              </div>
              <p className="text-sm leading-relaxed text-[#5C5862]" data-testid="overview-description">
                {activeProject.description || "No description yet — add one in Settings."}
              </p>
              <div>
                <div className="mb-1.5 flex items-center justify-between text-xs">
                  <span className="font-semibold text-[#121214]">Progress</span>
                  <span className="font-mono text-[#5C5862]">{s?.progress ?? 0}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#F4F0EB]">
                  <div className="h-full rounded-full bg-[#121214] transition-[width] duration-500" style={{ width: `${s?.progress ?? 0}%` }} />
                </div>
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">Milestones</p>
                <ol className="grid gap-1.5 sm:grid-cols-2" data-testid="overview-milestones">
                  {(s?.milestones ?? []).map((m) => (
                    <li key={m.label} className="flex items-center gap-2 text-sm">
                      <span
                        className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${
                          m.done ? "border-[#121214] bg-[#E5FF00]" : "border-[#D5CFC5]"
                        }`}
                      >
                        {m.done ? <Check className="h-2.5 w-2.5" /> : null}
                      </span>
                      <span className={m.done ? "text-[#121214]" : "text-[#8A8494]"}>{m.label}</span>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          </SectionCard>
        </div>

        <div className="flex flex-col gap-6 lg:col-span-5">
          <div data-testid="dashboard-ai-panel">
            <CoFounderChat
              projectId={projectId}
              conversationId={conversationId}
              onConversationChange={setConversationId}
              aiStatus={aiStatus}
              variant="compact"
            />
            <Link
              to="/dashboard/cofounder"
              className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-[#6B4CFF] hover:underline"
              data-testid="dashboard-open-cofounder-link"
            >
              Open full conversation history <ArrowUpRight className="h-3 w-3" />
            </Link>
          </div>

          <SectionCard title="Goals" testId="dashboard-goals">
            <GoalsPanel projectId={projectId} />
          </SectionCard>

          {s && s.recent_activity.length > 0 ? (
            <SectionCard title="Recent activity" testId="dashboard-activity">
              <ul className="flex flex-col gap-2">
                {s.recent_activity.map((a) => (
                  <li key={`${a.kind}-${a.at}-${a.title}`} className="flex items-baseline justify-between gap-3 text-sm">
                    <span className="min-w-0 truncate">
                      <span className="text-[#8A8494]">{a.kind} · </span>
                      <span className="text-[#121214]">{a.title}</span>
                    </span>
                    <span className="shrink-0 text-xs text-[#8A8494]">{formatDate(a.at)}</span>
                  </li>
                ))}
              </ul>
            </SectionCard>
          ) : null}
        </div>
      </div>

      {/* Toolkit */}
      <section data-testid="dashboard-toolkit">
        <h2 className="mb-3 text-base font-semibold tracking-tight text-[#121214]">Founder toolkit</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {TOOLKIT.map((t) => {
            const started = s?.modules[t.key];
            return (
              <Link
                key={t.to}
                to={t.to}
                className="group flex items-center gap-3 rounded-xl border border-[#E8E4DD] bg-white p-4 transition-colors duration-150 hover:border-[#121214]"
                data-testid={`toolkit-${t.key}`}
              >
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F4F0EB] text-[#121214] transition-colors duration-150 group-hover:bg-[#E5FF00]">
                  <t.icon className="h-4.5 w-4.5" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold text-[#121214]">{t.label}</span>
                  <span className="block truncate text-xs text-[#8A8494]">{t.copy}</span>
                </span>
                {started ? (
                  <span className="rounded-full bg-[#F5FCC2] px-2 py-0.5 text-[10px] font-semibold text-[#3D4400]">Started</span>
                ) : (
                  <ArrowUpRight className="h-4 w-4 text-[#8A8494] transition-transform duration-150 group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                )}
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}
