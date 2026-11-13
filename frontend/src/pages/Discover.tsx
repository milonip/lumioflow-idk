// Discover: research a market / problem / idea; reports are saved to the project
// and summarised into the Business Brain.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Trash2 } from "lucide-react";
import { apiDelete, apiGet, apiPost } from "@/lib/api";
import type { DiscoverReport } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import Lumio from "@/components/Lumio";
import {
  ConfirmDialog,
  EmptyState,
  NoProject,
  PageHeader,
  ProviderNote,
  SectionCard,
  SkeletonBlock,
  formatDate,
} from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorFrom } from "@/lib/errors";

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="border-t border-[#E8E4DD] pt-4">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">{title}</h3>
      {children}
    </div>
  );
}

export function ReportView({ report }: { report: DiscoverReport }) {
  const c = report.content;
  return (
    <div className="flex flex-col gap-4" data-testid="discover-report-view">
      <div>
        <h2 className="text-lg font-semibold tracking-tight text-[#121214]">{report.topic}</h2>
        <p className="text-xs text-[#8A8494]">Saved to project · {formatDate(report.created_at)}</p>
      </div>
      <ProviderNote provider={report.provider} />
      <Block title="Market overview">
        <p className="text-sm leading-relaxed text-[#121214]">{c.market_overview}</p>
      </Block>
      <Block title="Customer problems — assumptions to verify">
        <ul className="flex flex-col gap-2">
          {c.customer_problems?.map((p) => (
            <li key={p.problem} className="text-sm">
              <p className="text-[#121214]">Assumption: {p.problem}</p>
              <p className="text-xs text-[#6B4CFF]">Verify by: {p.verify_by}</p>
            </li>
          ))}
        </ul>
      </Block>
      <Block title="Potential opportunities">
        <ul className="flex flex-col gap-2">
          {c.opportunities?.map((o) => (
            <li key={o.opportunity} className="text-sm">
              <p className="font-medium text-[#121214]">{o.opportunity}</p>
              <p className="text-xs text-[#5C5862]">{o.why}</p>
            </li>
          ))}
        </ul>
      </Block>
      <Block title="Target customers (draft personas)">
        <div className="grid gap-3 sm:grid-cols-2">
          {c.target_customers?.map((p) => (
            <div key={p.persona} className="rounded-lg border border-[#E8E4DD] bg-[#FBF9F6] p-3 text-sm">
              <p className="font-semibold text-[#121214]">{p.persona}</p>
              <p className="mt-1 text-xs text-[#5C5862]">{p.profile}</p>
              <p className="mt-1 text-xs text-[#8A8494]">Find them: {p.where_to_find}</p>
            </div>
          ))}
        </div>
      </Block>
      <Block title="Competitor landscape">
        <p className="mb-2 text-xs italic text-[#92400E]">{c.competitor_landscape?.note}</p>
        <ul className="list-disc space-y-1 pl-5 text-sm text-[#121214]">
          {c.competitor_landscape?.research_targets?.map((t) => <li key={t}>{t}</li>)}
        </ul>
        {c.competitor_landscape?.compare_on?.length ? (
          <p className="mt-2 text-xs text-[#5C5862]">Compare on: {c.competitor_landscape.compare_on.join(" · ")}</p>
        ) : null}
      </Block>
      <Block title="Potential business models">
        <ul className="flex flex-col gap-1.5 text-sm">
          {c.business_models?.map((m) => (
            <li key={m.model}>
              <span className="font-medium text-[#121214]">{m.model}</span>
              <span className="text-[#5C5862]"> — {m.consider}</span>
            </li>
          ))}
        </ul>
      </Block>
      <Block title="Risks and limitations">
        <ul className="list-disc space-y-1 pl-5 text-sm text-[#121214]">
          {c.risks_and_limitations?.map((r) => <li key={r}>{r}</li>)}
        </ul>
      </Block>
      {c.open_questions?.length ? (
        <Block title="Open research questions">
          <ul className="list-disc space-y-1 pl-5 text-sm text-[#121214]">
            {c.open_questions.map((q) => <li key={q}>{q}</li>)}
          </ul>
        </Block>
      ) : null}
    </div>
  );
}

export default function Discover() {
  const { activeProject } = useDash();
  const projectId = activeProject?.id;
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("");
  const [industry, setIndustry] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<DiscoverReport | null>(null);

  const reports = useQuery({
    queryKey: ["discover", projectId],
    queryFn: () => apiGet<DiscoverReport[]>(`/discover/reports?project_id=${projectId}`),
    enabled: !!projectId,
  });

  const generate = useMutation({
    mutationFn: () => apiPost<DiscoverReport>("/discover/reports", { project_id: projectId, query, industry }),
    onSuccess: (r) => {
      queryClient.invalidateQueries({ queryKey: ["discover", projectId] });
      queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
      queryClient.invalidateQueries({ queryKey: ["brain", projectId] });
      setSelectedId(r.id);
      setQuery("");
      toast.success("Research brief saved to your project");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiDelete(`/discover/reports/${id}`),
    onSuccess: (_d, id) => {
      queryClient.invalidateQueries({ queryKey: ["discover", projectId] });
      if (selectedId === id) setSelectedId(null);
      setDeleting(null);
      toast.success("Report deleted");
    },
  });

  if (!projectId) return <NoProject />;
  const list = reports.data ?? [];
  const selected = list.find((r) => r.id === selectedId) ?? list[0];

  return (
    <div className="flex flex-col gap-6" data-testid="discover-page">
      <PageHeader
        title="Discover"
        description="Explore a market, problem or idea. You'll get a structured research brief that separates what's known from what you still need to verify."
      />
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="flex flex-col gap-6 lg:col-span-4">
          <SectionCard title="New research">
            <form
              className="flex flex-col gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                if (query.trim().length >= 3) generate.mutate();
              }}
              data-testid="discover-form"
            >
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="discover-query">Industry, problem or idea</Label>
                <Textarea
                  id="discover-query"
                  rows={3}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="e.g. Small restaurants waste food because they can't forecast demand"
                  data-testid="discover-query-input"
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="discover-industry">Industry (optional)</Label>
                <Input
                  id="discover-industry"
                  value={industry}
                  onChange={(e) => setIndustry(e.target.value)}
                  placeholder="e.g. Food service, India"
                  data-testid="discover-industry-input"
                />
              </div>
              <Button type="submit" disabled={query.trim().length < 3 || generate.isPending} data-testid="discover-generate-button">
                {generate.isPending ? "Researching…" : "Generate research brief"}
              </Button>
              {query.length > 0 && query.trim().length < 3 ? (
                <p className="text-xs text-[#B42318]">Describe it in at least a few characters.</p>
              ) : null}
            </form>
          </SectionCard>

          <SectionCard title={`Saved reports (${list.length})`} testId="discover-saved-list">
            {reports.isLoading ? (
              <SkeletonBlock className="h-20" />
            ) : list.length === 0 ? (
              <p className="text-xs text-[#8A8494]">Reports you generate are saved here automatically.</p>
            ) : (
              <ul className="flex flex-col gap-1">
                {list.map((r) => (
                  <li key={r.id} className="flex items-center gap-1">
                    <button
                      onClick={() => setSelectedId(r.id)}
                      className={`min-w-0 flex-1 rounded-lg px-2.5 py-2 text-left text-sm transition-colors duration-150 ${
                        selected?.id === r.id ? "bg-[#F4F0EB] font-medium text-[#121214]" : "text-[#5C5862] hover:bg-[#F8F5F0]"
                      }`}
                      data-testid={`discover-report-item-${r.id}`}
                    >
                      <span className="block truncate">{r.topic}</span>
                      <span className="block text-[11px] text-[#8A8494]">{formatDate(r.created_at)}</span>
                    </button>
                    <Button variant="ghost" size="icon-sm" onClick={() => setDeleting(r)} data-testid={`discover-report-delete-${r.id}`}>
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </SectionCard>
        </div>

        <div className="lg:col-span-8">
          <SectionCard>
            {generate.isPending ? (
              <div className="flex flex-col items-center gap-3 py-16" data-testid="discover-loading">
                <Lumio mood="thinking" size="lg" className="motion-safe:animate-pulse" />
                <p className="text-sm text-[#5C5862]">Lumio is structuring your research brief…</p>
              </div>
            ) : selected ? (
              <ReportView report={selected} />
            ) : (
              <EmptyState
                title="No research yet"
                message="Describe a market, a problem you've noticed or an idea you're weighing. Lumio will produce a brief with opportunities, personas, competitors to investigate and risks."
              />
            )}
          </SectionCard>
        </div>
      </div>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete this report?"
        description="The report will be permanently removed from this project."
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        busy={remove.isPending}
      />
    </div>
  );
}
