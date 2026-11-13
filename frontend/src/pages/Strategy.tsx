// Strategy: generate an editable strategy document — business model canvas,
// SWOT, roadmap (editable) plus revenue/pricing/GTM/positioning guidance.
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Trash2 } from "lucide-react";
import { apiDelete, apiGet, apiPatch, apiPost } from "@/lib/api";
import type { StrategyContent, StrategyDoc } from "@/types";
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
import { Textarea } from "@/components/ui/textarea";
import { errorFrom } from "@/lib/errors";

const CANVAS: { key: string; label: string; span: string }[] = [
  { key: "key_partners", label: "Key partners", span: "lg:row-span-2" },
  { key: "key_activities", label: "Key activities", span: "" },
  { key: "value_proposition", label: "Value proposition", span: "lg:row-span-2" },
  { key: "customer_relationships", label: "Customer relationships", span: "" },
  { key: "customer_segments", label: "Customer segments", span: "lg:row-span-2" },
  { key: "key_resources", label: "Key resources", span: "" },
  { key: "channels", label: "Channels", span: "" },
];

const toLines = (arr: string[] | undefined) => (arr ?? []).join("\n");
const fromLines = (s: string) => s.split("\n").map((l) => l.trim()).filter(Boolean);

export default function Strategy() {
  const { activeProject } = useDash();
  const projectId = activeProject?.id;
  const queryClient = useQueryClient();
  const [focus, setFocus] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<StrategyContent | null>(null);
  const [dirty, setDirty] = useState(false);
  const [deleting, setDeleting] = useState<StrategyDoc | null>(null);

  const docs = useQuery({
    queryKey: ["strategy", projectId],
    queryFn: () => apiGet<StrategyDoc[]>(`/strategy/docs?project_id=${projectId}`),
    enabled: !!projectId,
  });
  const list = docs.data ?? [];
  const selected = list.find((d) => d.id === selectedId) ?? list[0];

  useEffect(() => {
    if (selected) {
      setDraft(structuredClone(selected.content));
      setDirty(false);
    } else {
      setDraft(null);
    }
  }, [selected]);

  const generate = useMutation({
    mutationFn: () => apiPost<StrategyDoc>("/strategy/docs", { project_id: projectId, focus }),
    onSuccess: (d) => {
      queryClient.invalidateQueries({ queryKey: ["strategy", projectId] });
      queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
      setSelectedId(d.id);
      setFocus("");
      toast.success("Strategy document created");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const save = useMutation({
    mutationFn: () => apiPatch<StrategyDoc>(`/strategy/docs/${selected!.id}`, { content: draft }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["strategy", projectId] });
      setDirty(false);
      toast.success("Strategy saved");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiDelete(`/strategy/docs/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["strategy", projectId] });
      setSelectedId(null);
      setDeleting(null);
      toast.success("Strategy document deleted");
    },
  });

  if (!projectId) return <NoProject />;

  const update = (fn: (d: StrategyContent) => void) => {
    setDraft((d) => {
      if (!d) return d;
      const next = structuredClone(d);
      fn(next);
      return next;
    });
    setDirty(true);
  };

  return (
    <div className="flex flex-col gap-6" data-testid="strategy-page">
      <PageHeader
        title="Strategy"
        description="Turn the idea into an actionable plan. Every block is editable — replace the guidance with your decisions and save."
      >
        {selected && draft ? (
          <Button onClick={() => save.mutate()} disabled={!dirty || save.isPending} data-testid="strategy-save-button">
            {save.isPending ? "Saving…" : dirty ? "Save changes" : "Saved"}
          </Button>
        ) : null}
      </PageHeader>

      <div className="flex flex-col gap-3 rounded-xl border border-[#E8E4DD] bg-white p-4 sm:flex-row sm:items-center">
        <Input
          value={focus}
          onChange={(e) => setFocus(e.target.value)}
          placeholder="Optional focus — e.g. B2B pricing for small clinics"
          className="flex-1"
          data-testid="strategy-focus-input"
        />
        <Button onClick={() => generate.mutate()} disabled={generate.isPending} data-testid="strategy-generate-button">
          {generate.isPending ? "Drafting…" : "Generate strategy"}
        </Button>
        {list.length > 0 ? (
          <div className="flex flex-wrap gap-1">
            {list.map((d) => (
              <button
                key={d.id}
                onClick={() => setSelectedId(d.id)}
                className={`rounded-full border px-2.5 py-1 text-xs transition-colors duration-150 ${
                  selected?.id === d.id ? "border-[#121214] bg-[#121214] text-white" : "border-[#E8E4DD] text-[#5C5862] hover:border-[#D5CFC5]"
                }`}
                data-testid={`strategy-doc-tab-${d.id}`}
              >
                {formatDate(d.created_at)}
                {d.focus ? ` · ${d.focus.slice(0, 18)}` : ""}
              </button>
            ))}
          </div>
        ) : null}
      </div>

      {generate.isPending ? (
        <SectionCard>
          <div className="flex flex-col items-center gap-3 py-16">
            <Lumio mood="building" size="lg" className="motion-safe:animate-pulse" />
            <p className="text-sm text-[#5C5862]">Lumio is drafting your strategy…</p>
          </div>
        </SectionCard>
      ) : docs.isLoading ? (
        <SkeletonBlock className="h-80" />
      ) : !selected || !draft ? (
        <EmptyState
          mood="building"
          title="No strategy document yet"
          message="Generate a working strategy from your project context — then edit the canvas, SWOT and roadmap into your own decisions."
        />
      ) : (
        <div className="flex flex-col gap-6" data-testid="strategy-doc">
          <ProviderNote provider={selected.provider} />
          <SectionCard title="Summary">
            <Textarea
              rows={3}
              value={draft.summary}
              onChange={(e) => update((d) => (d.summary = e.target.value))}
              data-testid="strategy-summary-input"
            />
          </SectionCard>

          <SectionCard title="Business model canvas" testId="strategy-canvas">
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5 lg:grid-rows-2">
              {CANVAS.map((b) => (
                <label key={b.key} className={`flex flex-col gap-1 rounded-lg border border-[#E8E4DD] bg-[#FBF9F6] p-3 ${b.span}`}>
                  <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#8A8494]">{b.label}</span>
                  <textarea
                    value={draft.canvas[b.key] ?? ""}
                    onChange={(e) => update((d) => (d.canvas[b.key] = e.target.value))}
                    className="min-h-20 flex-1 resize-none bg-transparent text-sm leading-relaxed text-[#121214] outline-none"
                    data-testid={`canvas-${b.key}`}
                  />
                </label>
              ))}
            </div>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {[
                ["cost_structure", "Cost structure"],
                ["revenue_streams", "Revenue streams"],
              ].map(([k, label]) => (
                <label key={k} className="flex flex-col gap-1 rounded-lg border border-[#E8E4DD] bg-[#FBF9F6] p-3">
                  <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#8A8494]">{label}</span>
                  <textarea
                    value={draft.canvas[k] ?? ""}
                    onChange={(e) => update((d) => (d.canvas[k] = e.target.value))}
                    className="min-h-16 resize-none bg-transparent text-sm text-[#121214] outline-none"
                    data-testid={`canvas-${k}`}
                  />
                </label>
              ))}
            </div>
          </SectionCard>

          <div className="grid gap-6 lg:grid-cols-2">
            <SectionCard title="SWOT" testId="strategy-swot">
              <div className="grid grid-cols-2 gap-2">
                {(["strengths", "weaknesses", "opportunities", "threats"] as const).map((k) => (
                  <label key={k} className="flex flex-col gap-1 rounded-lg border border-[#E8E4DD] p-3">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#8A8494]">{k}</span>
                    <textarea
                      value={toLines(draft.swot?.[k])}
                      onChange={(e) => update((d) => (d.swot[k] = fromLines(e.target.value)))}
                      className="min-h-24 resize-none bg-transparent text-xs leading-relaxed text-[#121214] outline-none"
                      data-testid={`swot-${k}`}
                    />
                  </label>
                ))}
              </div>
              <p className="mt-2 text-[11px] text-[#8A8494]">One point per line.</p>
            </SectionCard>

            <SectionCard title="Roadmap" testId="strategy-roadmap">
              <div className="grid gap-2 sm:grid-cols-3">
                {(["now", "next", "later"] as const).map((k) => (
                  <label key={k} className="flex flex-col gap-1 rounded-lg border border-[#E8E4DD] p-3">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#6B4CFF]">{k}</span>
                    <textarea
                      value={toLines(draft.roadmap?.[k])}
                      onChange={(e) => update((d) => (d.roadmap[k] = fromLines(e.target.value)))}
                      className="min-h-28 resize-none bg-transparent text-xs leading-relaxed text-[#121214] outline-none"
                      data-testid={`roadmap-${k}`}
                    />
                  </label>
                ))}
              </div>
            </SectionCard>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <SectionCard title="Revenue models">
              <ul className="flex flex-col gap-2 text-sm">
                {draft.revenue_models?.map((m) => (
                  <li key={`${m.model}-${m.when}`}>
                    <span className="font-semibold text-[#121214]">{m.model}</span>
                    <span className="text-[#5C5862]"> — when {m.when}. </span>
                    <span className="text-xs text-[#92400E]">Watch out: {m.watch_out}</span>
                  </li>
                ))}
              </ul>
            </SectionCard>
            <SectionCard title="Pricing strategy">
              <ul className="list-disc space-y-1 pl-5 text-sm">
                {draft.pricing_strategy?.principles?.map((p) => <li key={p}>{p}</li>)}
              </ul>
              <p className="mt-2 text-xs text-[#6B4CFF]">Next: {draft.pricing_strategy?.next_step}</p>
            </SectionCard>
            <SectionCard title="Go-to-market">
              <ol className="flex flex-col gap-2 text-sm">
                {draft.go_to_market?.map((g) => (
                  <li key={`${g.phase}-${g.play}`}>
                    <span className="font-mono text-xs text-[#6B4CFF]">{g.phase}</span>
                    <p className="text-[#121214]">{g.play}</p>
                  </li>
                ))}
              </ol>
            </SectionCard>
            <SectionCard title="Positioning & acquisition">
              <p className="rounded-lg bg-[#F4F0EB] p-3 text-sm leading-relaxed text-[#121214]">
                For <em>{draft.positioning?.for}</em> who <em>{draft.positioning?.who}</em>,{" "}
                <strong>{draft.positioning?.product_name}</strong> is a <em>{draft.positioning?.is_a}</em> that{" "}
                <em>{draft.positioning?.that}</em>. Unlike <em>{draft.positioning?.unlike}</em>, we{" "}
                <em>{draft.positioning?.we}</em>.
              </p>
              <ul className="mt-3 flex flex-col gap-1 text-xs">
                {draft.acquisition_channels?.map((c) => (
                  <li key={c.channel} className="flex justify-between gap-2">
                    <span className="text-[#121214]">{c.channel} — {c.best_for}</span>
                    <span className="shrink-0 text-[#8A8494]">effort: {c.effort}</span>
                  </li>
                ))}
              </ul>
            </SectionCard>
          </div>

          <div className="flex justify-end">
            <Button variant="ghost" size="sm" onClick={() => setDeleting(selected)} data-testid="strategy-delete-button">
              <Trash2 className="h-3.5 w-3.5" /> Delete this document
            </Button>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete strategy document?"
        description="All edits in this document will be lost."
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        busy={remove.isPending}
      />
    </div>
  );
}
