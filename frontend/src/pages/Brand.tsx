// Brand & Product: editable brand kit + product documents (MVP, PRD, roadmap…).
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { FileText, Plus, Trash2 } from "lucide-react";
import { apiDelete, apiGet, apiPatch, apiPost, apiPut } from "@/lib/api";
import type { BrandData, BrandProfile, ProductDoc } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import Lumio from "@/components/Lumio";
import { ConfirmDialog, EmptyState, NoProject, PageHeader, ProviderNote, SectionCard, SkeletonBlock, formatDate } from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { errorFrom } from "@/pages/Login";

const DOC_TYPES: Record<string, { label: string; template: string }> = {
  mvp_scope: {
    label: "MVP scope",
    template:
      "## Core problem\n\n## The one workflow the MVP must nail\n\n## In scope\n- \n\n## Explicitly out of scope\n- \n\n## Success metric for the MVP\n\n## Ship date\n",
  },
  prd: {
    label: "PRD",
    template:
      "## Overview\n\n## Problem & evidence\n\n## Goals / non-goals\n\n## Users & personas\n\n## Requirements\n- Must have:\n- Should have:\n- Could have:\n\n## User flows\n\n## Open questions\n\n## Release plan\n",
  },
  roadmap: {
    label: "Product roadmap",
    template: "## Now (this month)\n- \n\n## Next (next quarter)\n- \n\n## Later\n- \n\n## Not doing\n- \n",
  },
  features: {
    label: "Feature prioritization",
    template:
      "| Feature | Customer impact (1-5) | Effort (1-5) | Confidence (%) | Priority |\n|---|---|---|---|---|\n|  |  |  |  |  |\n\nScoring: Priority = Impact × Confidence ÷ Effort.\n",
  },
  user_stories: {
    label: "User stories",
    template:
      "As a [type of user], I want [goal] so that [benefit].\nAcceptance criteria:\n- \n\nAs a [type of user], I want [goal] so that [benefit].\nAcceptance criteria:\n- \n",
  },
};

const lines = (a?: string[]) => (a ?? []).join("\n");
const unlines = (s: string) => s.split("\n").map((l) => l.trim()).filter(Boolean);

function BrandTab({ projectId }: { projectId: string }) {
  const queryClient = useQueryClient();
  const [notes, setNotes] = useState("");
  const [draft, setDraft] = useState<BrandData | null>(null);
  const [dirty, setDirty] = useState(false);

  const profile = useQuery({
    queryKey: ["brand", projectId],
    queryFn: () => apiGet<BrandProfile | null>(`/brand/${projectId}/profile`),
  });
  useEffect(() => {
    if (profile.data) {
      setDraft(structuredClone(profile.data.data));
      setDirty(false);
    }
  }, [profile.data]);

  const generate = useMutation({
    mutationFn: () => apiPost<BrandProfile>("/brand/generate", { project_id: projectId, notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["brand", projectId] });
      queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
      toast.success("Brand kit generated");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const save = useMutation({
    mutationFn: () => apiPut<BrandProfile>(`/brand/${projectId}/profile`, { data: draft }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["brand", projectId] });
      setDirty(false);
      toast.success("Brand saved");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const set = (patch: Partial<BrandData>) => {
    setDraft((d) => ({ ...(d ?? {}), ...patch }));
    setDirty(true);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="lg:col-span-4">
        <SectionCard title="Generate a brand kit">
          <div className="flex flex-col gap-3">
            <Textarea
              rows={4}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="What should the brand feel like? Who is it for? Any words you love or hate?"
              data-testid="brand-notes-input"
            />
            <Button onClick={() => generate.mutate()} disabled={generate.isPending} data-testid="brand-generate-button">
              {generate.isPending ? "Generating…" : draft ? "Regenerate brand kit" : "Generate brand kit"}
            </Button>
            {draft ? <p className="text-[11px] text-[#92400E]">Regenerating replaces your current kit — save edits first if you want to keep them in history (Business Brain keeps a summary).</p> : null}
            {!draft ? (
              <Button variant="outline" onClick={() => { setDraft({}); setDirty(true); }} data-testid="brand-start-blank-button">
                Start from blank
              </Button>
            ) : null}
          </div>
        </SectionCard>
      </div>
      <div className="lg:col-span-8">
        {generate.isPending ? (
          <SectionCard>
            <div className="flex flex-col items-center gap-3 py-16">
              <Lumio mood="excited" size="lg" className="motion-safe:animate-pulse" />
              <p className="text-sm text-[#5C5862]">Lumio is shaping your brand…</p>
            </div>
          </SectionCard>
        ) : profile.isLoading ? (
          <SkeletonBlock className="h-80" />
        ) : !draft ? (
          <EmptyState
            title="No brand kit yet"
            message="Generate a starting kit — name ideas, positioning, voice, mission, taglines — then edit it into your own."
          />
        ) : (
          <SectionCard
            title="Brand kit"
            testId="brand-kit"
            action={
              <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || save.isPending} data-testid="brand-save-button">
                {save.isPending ? "Saving…" : dirty ? "Save changes" : "Saved"}
              </Button>
            }
          >
            <div className="flex flex-col gap-4">
              {profile.data && profile.data.provider !== "manual" ? <ProviderNote provider={profile.data.provider} /> : null}
              {draft.name_candidates?.length ? (
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">Name brainstorm</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {draft.name_candidates.map((n) => (
                      <span key={n.name} title={n.rationale} className="rounded-full border border-[#E8E4DD] bg-[#FBF9F6] px-3 py-1 text-sm">
                        {n.name}
                      </span>
                    ))}
                  </div>
                  <p className="mt-1 text-[11px] text-[#8A8494]">Check trademark and domain availability before committing.</p>
                </div>
              ) : null}
              {(
                [
                  ["positioning", "Positioning statement", 3],
                  ["mission", "Mission", 2],
                  ["vision", "Vision", 2],
                  ["target_audience", "Target audience", 2],
                ] as const
              ).map(([k, label, rows]) => (
                <div key={k} className="flex flex-col gap-1.5">
                  <Label className="text-xs">{label}</Label>
                  <Textarea rows={rows} value={(draft[k] as string) ?? ""} onChange={(e) => set({ [k]: e.target.value })} data-testid={`brand-${k}-input`} />
                </div>
              ))}
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs">Personality (one per line)</Label>
                  <Textarea rows={4} value={lines(draft.personality)} onChange={(e) => set({ personality: unlines(e.target.value) })} data-testid="brand-personality-input" />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs">Tagline options (one per line)</Label>
                  <Textarea rows={4} value={lines(draft.tagline_options)} onChange={(e) => set({ tagline_options: unlines(e.target.value) })} data-testid="brand-taglines-input" />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs">Voice — we sound like</Label>
                  <Textarea rows={3} value={lines(draft.voice?.we_sound_like)} onChange={(e) => set({ voice: { ...draft.voice, we_sound_like: unlines(e.target.value) } })} data-testid="brand-voice-like-input" />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label className="text-xs">Voice — we never</Label>
                  <Textarea rows={3} value={lines(draft.voice?.we_never)} onChange={(e) => set({ voice: { ...draft.voice, we_never: unlines(e.target.value) } })} data-testid="brand-voice-never-input" />
                </div>
              </div>
              {draft.messaging?.length ? (
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">Messaging pillars</p>
                  <ul className="mt-2 grid gap-2 sm:grid-cols-3">
                    {draft.messaging.map((m) => (
                      <li key={m.pillar} className="rounded-lg border border-[#E8E4DD] p-3 text-xs">
                        <p className="text-sm font-semibold">{m.pillar}</p>
                        <p className="mt-1 text-[#5C5862]">{m.message}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          </SectionCard>
        )}
      </div>
    </div>
  );
}

function ProductTab({ projectId }: { projectId: string }) {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [newType, setNewType] = useState("mvp_scope");
  const [draft, setDraft] = useState<{ title: string; content: string } | null>(null);
  const [deleting, setDeleting] = useState<ProductDoc | null>(null);

  const docs = useQuery({
    queryKey: ["product-docs", projectId],
    queryFn: () => apiGet<ProductDoc[]>(`/brand/${projectId}/product-docs`),
  });
  const list = docs.data ?? [];
  const selected = list.find((d) => d.id === selectedId) ?? list[0];

  useEffect(() => {
    setDraft(selected ? { title: selected.title, content: selected.content } : null);
  }, [selected?.id, selected?.updated_at]);

  const create = useMutation({
    mutationFn: () =>
      apiPost<ProductDoc>(`/brand/${projectId}/product-docs`, {
        project_id: projectId,
        doc_type: newType,
        title: DOC_TYPES[newType].label,
        content: DOC_TYPES[newType].template,
      }),
    onSuccess: (d) => {
      queryClient.invalidateQueries({ queryKey: ["product-docs", projectId] });
      setSelectedId(d.id);
      toast.success(`${DOC_TYPES[newType].label} created from template`);
    },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const save = useMutation({
    mutationFn: () => apiPatch<ProductDoc>(`/brand/product-docs/${selected!.id}`, draft),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["product-docs", projectId] });
      toast.success("Document saved");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => apiDelete(`/brand/product-docs/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["product-docs", projectId] });
      setSelectedId(null);
      setDeleting(null);
      toast.success("Document deleted");
    },
  });

  const dirty = !!selected && !!draft && (draft.title !== selected.title || draft.content !== selected.content);

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="flex flex-col gap-4 lg:col-span-4">
        <SectionCard title="New product document">
          <div className="flex gap-2">
            <Select value={newType} onValueChange={setNewType}>
              <SelectTrigger className="flex-1" data-testid="product-doc-type-select">
                <SelectValue>{(v) => DOC_TYPES[v as string]?.label}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {Object.entries(DOC_TYPES).map(([k, v]) => (
                  <SelectItem key={k} value={k}>{v.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button onClick={() => create.mutate()} disabled={create.isPending} data-testid="product-doc-create-button">
              <Plus className="h-4 w-4" /> Create
            </Button>
          </div>
          <p className="mt-2 text-[11px] text-[#8A8494]">Starts from a structured template you fill in. Ask the AI Co-Founder to help draft any section.</p>
        </SectionCard>
        <SectionCard title={`Documents (${list.length})`}>
          {list.length === 0 ? (
            <p className="text-xs text-[#8A8494]">No product documents yet.</p>
          ) : (
            <ul className="flex flex-col gap-1">
              {list.map((d) => (
                <li key={d.id}>
                  <button
                    onClick={() => setSelectedId(d.id)}
                    className={`flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-sm transition-colors duration-150 ${
                      selected?.id === d.id ? "bg-[#F4F0EB] font-medium" : "text-[#5C5862] hover:bg-[#F8F5F0]"
                    }`}
                    data-testid={`product-doc-item-${d.id}`}
                  >
                    <FileText className="h-3.5 w-3.5 shrink-0" />
                    <span className="min-w-0 flex-1 truncate">{d.title}</span>
                    <span className="text-[11px] text-[#8A8494]">{formatDate(d.updated_at)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      </div>
      <div className="lg:col-span-8">
        {selected && draft ? (
          <SectionCard testId="product-doc-editor">
            <div className="flex flex-col gap-3">
              <div className="flex items-center gap-2">
                <Input value={draft.title} onChange={(e) => setDraft({ ...draft, title: e.target.value })} className="flex-1 font-semibold" data-testid="product-doc-title-input" />
                <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || save.isPending || !draft.title.trim()} data-testid="product-doc-save-button">
                  {save.isPending ? "Saving…" : dirty ? "Save" : "Saved"}
                </Button>
                <Button variant="ghost" size="icon-sm" onClick={() => setDeleting(selected)} data-testid="product-doc-delete-button">
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
              <span className="w-fit rounded-full bg-[#EDE8FF] px-2 py-0.5 text-[11px] font-semibold text-[#3B22B8]">
                {DOC_TYPES[selected.doc_type]?.label ?? selected.doc_type}
              </span>
              <Textarea
                rows={20}
                value={draft.content}
                onChange={(e) => setDraft({ ...draft, content: e.target.value })}
                className="font-mono text-xs leading-relaxed"
                data-testid="product-doc-content-input"
              />
            </div>
          </SectionCard>
        ) : docs.isLoading ? (
          <SkeletonBlock className="h-80" />
        ) : (
          <EmptyState mood="building" title="Nothing to edit yet" message="Create an MVP scope, PRD, roadmap, feature prioritization or user stories document." />
        )}
      </div>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete document?"
        description={`"${deleting?.title ?? ""}" will be permanently removed.`}
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        busy={remove.isPending}
      />
    </div>
  );
}

export default function Brand() {
  const { activeProject } = useDash();
  if (!activeProject) return <NoProject />;
  return (
    <div className="flex flex-col gap-6" data-testid="brand-page">
      <PageHeader title="Brand & Product" description="Define how the business shows up — and what exactly you're building first." />
      <Tabs defaultValue="brand">
        <TabsList>
          <TabsTrigger value="brand" data-testid="brand-tab-brand">Brand</TabsTrigger>
          <TabsTrigger value="product" data-testid="brand-tab-product">Product</TabsTrigger>
        </TabsList>
        <TabsContent value="brand" className="mt-4">
          <BrandTab projectId={activeProject.id} />
        </TabsContent>
        <TabsContent value="product" className="mt-4">
          <ProductTab projectId={activeProject.id} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
