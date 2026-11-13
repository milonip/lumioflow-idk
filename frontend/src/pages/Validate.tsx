// Validate: validation reports + an experiment tracker with results.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus, Trash2 } from "lucide-react";
import { apiDelete, apiGet, apiPatch, apiPost } from "@/lib/api";
import type { Experiment, ExperimentStatus, ValidationReport } from "@/types";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { errorFrom } from "@/lib/errors";

const STATUS_STYLES: Record<ExperimentStatus, string> = {
  planned: "border-[#E8E4DD] bg-[#F4F0EB] text-[#5C5862]",
  running: "border-[#6B4CFF]/30 bg-[#EDE8FF] text-[#3B22B8]",
  validated: "border-[#10B981]/30 bg-[#D1FAE5] text-[#065F46]",
  invalidated: "border-[#EF4444]/30 bg-[#FEECEC] text-[#B42318]",
};
const STATUS_LABELS: Record<ExperimentStatus, string> = {
  planned: "Planned",
  running: "Running",
  validated: "Validated",
  invalidated: "Invalidated",
};

function ReportBody({ report }: { report: ValidationReport }) {
  const c = report.content;
  return (
    <div className="flex flex-col gap-4 text-sm" data-testid="validation-report-view">
      <ProviderNote provider={report.provider} />
      {[
        ["Core hypothesis", c.core_hypothesis],
        ["Customer problem", c.customer_problem],
        ["Proposed solution", c.proposed_solution],
      ].map(([t, v]) => (
        <div key={t}>
          <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">{t}</p>
          <p className="mt-1 leading-relaxed text-[#121214]">{v}</p>
        </div>
      ))}
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#10B981]">Evidence available</p>
        <ul className="mt-1 list-disc space-y-1 pl-5">{c.evidence_available?.map((e) => <li key={e}>{e}</li>)}</ul>
      </div>
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#92400E]">Unverified assumptions</p>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E8E4DD] text-[#8A8494]">
                <th className="py-2 pr-3 font-semibold">Assumption</th>
                <th className="py-2 pr-3 font-semibold">Risk if wrong</th>
                <th className="py-2 font-semibold">How to test</th>
              </tr>
            </thead>
            <tbody>
              {c.unverified_assumptions?.map((a) => (
                <tr key={a.assumption} className="border-b border-[#E8E4DD]/60 align-top">
                  <td className="py-2 pr-3 text-[#121214]">{a.assumption}</td>
                  <td className="py-2 pr-3 text-[#5C5862]">{a.risk_if_wrong}</td>
                  <td className="py-2 text-[#5C5862]">{a.test}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#B42318]">Risks</p>
        <ul className="mt-1 list-disc space-y-1 pl-5">{c.risks?.map((r) => <li key={r}>{r}</li>)}</ul>
      </div>
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">Validation checklist</p>
        <ul className="mt-1 space-y-1">
          {c.validation_checklist?.map((v, i) => (
            <li key={v} className="flex gap-2">
              <span className="font-mono text-[#6B4CFF]">{String(i + 1).padStart(2, "0")}</span> {v}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default function Validate() {
  const { activeProject } = useDash();
  const projectId = activeProject?.id;
  const queryClient = useQueryClient();
  const [idea, setIdea] = useState(activeProject?.description ?? "");
  const [customer, setCustomer] = useState("");
  const [solution, setSolution] = useState("");
  const [newExp, setNewExp] = useState(false);
  const [recording, setRecording] = useState<Experiment | null>(null);
  const [deleting, setDeleting] = useState<Experiment | null>(null);

  const reports = useQuery({
    queryKey: ["validation", projectId],
    queryFn: () => apiGet<ValidationReport[]>(`/validate/reports?project_id=${projectId}`),
    enabled: !!projectId,
  });
  const experiments = useQuery({
    queryKey: ["experiments", projectId],
    queryFn: () => apiGet<Experiment[]>(`/validate/experiments?project_id=${projectId}`),
    enabled: !!projectId,
  });

  const generate = useMutation({
    mutationFn: () => apiPost<ValidationReport>("/validate/reports", { project_id: projectId, idea, customer, solution }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["validation", projectId] });
      queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
      toast.success("Validation report saved");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const addExperiment = useMutation({
    mutationFn: (body: { title: string; hypothesis: string; method: string; success_criteria: string }) =>
      apiPost<Experiment>("/validate/experiments", { project_id: projectId, ...body }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["experiments", projectId] });
      setNewExp(false);
      toast.success("Experiment added");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const updateExperiment = useMutation({
    mutationFn: ({ id, ...body }: { id: string; status?: ExperimentStatus; result?: string }) =>
      apiPatch<Experiment>(`/validate/experiments/${id}`, body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["experiments", projectId] });
      setRecording(null);
      toast.success("Experiment updated");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const deleteExperiment = useMutation({
    mutationFn: (id: string) => apiDelete(`/validate/experiments/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["experiments", projectId] });
      setDeleting(null);
      toast.success("Experiment deleted");
    },
  });

  if (!projectId) return <NoProject />;
  const latest = reports.data?.[0];
  const exps = experiments.data ?? [];

  return (
    <div className="flex flex-col gap-6" data-testid="validate-page">
      <PageHeader
        title="Validate"
        description="Decide whether this idea deserves your next month. Separate evidence from assumptions, then run cheap experiments that could prove you wrong."
      />
      <Tabs defaultValue="report">
        <TabsList>
          <TabsTrigger value="report" data-testid="validate-tab-report">Validation report</TabsTrigger>
          <TabsTrigger value="experiments" data-testid="validate-tab-experiments">
            Experiments ({exps.length})
          </TabsTrigger>
        </TabsList>

        <TabsContent value="report" className="mt-4">
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <SectionCard title="Describe the idea">
                <form
                  className="flex flex-col gap-3"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (idea.trim().length >= 3) generate.mutate();
                  }}
                  data-testid="validate-form"
                >
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="v-idea">Idea / problem</Label>
                    <Textarea id="v-idea" rows={3} value={idea} onChange={(e) => setIdea(e.target.value)} data-testid="validate-idea-input" />
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="v-customer">Target customer</Label>
                    <Input id="v-customer" value={customer} onChange={(e) => setCustomer(e.target.value)} placeholder="e.g. Independent café owners" data-testid="validate-customer-input" />
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="v-solution">Proposed solution</Label>
                    <Textarea id="v-solution" rows={2} value={solution} onChange={(e) => setSolution(e.target.value)} data-testid="validate-solution-input" />
                  </div>
                  <Button type="submit" disabled={idea.trim().length < 3 || generate.isPending} data-testid="validate-generate-button">
                    {generate.isPending ? "Analysing…" : "Generate validation report"}
                  </Button>
                </form>
              </SectionCard>
              {(reports.data?.length ?? 0) > 1 ? (
                <p className="mt-3 text-xs text-[#8A8494]">{reports.data!.length} reports saved — showing the latest.</p>
              ) : null}
            </div>
            <div className="lg:col-span-8">
              <SectionCard>
                {generate.isPending ? (
                  <div className="flex flex-col items-center gap-3 py-16">
                    <Lumio mood="thinking" size="lg" className="motion-safe:animate-pulse" />
                    <p className="text-sm text-[#5C5862]">Lumio is stress-testing your idea…</p>
                  </div>
                ) : reports.isLoading ? (
                  <SkeletonBlock className="h-64" />
                ) : latest ? (
                  <>
                    <div className="mb-4 flex items-start justify-between gap-3">
                      <div>
                        <h2 className="text-lg font-semibold tracking-tight">{latest.topic}</h2>
                        <p className="text-xs text-[#8A8494]">{formatDate(latest.created_at)}</p>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        data-testid="validate-import-experiments-button"
                        disabled={addExperiment.isPending}
                        onClick={async () => {
                          for (const e of latest.content.suggested_experiments ?? []) {
                            await apiPost("/validate/experiments", {
                              project_id: projectId,
                              title: e.name,
                              method: e.method,
                              success_criteria: e.success_criteria,
                              hypothesis: latest.content.core_hypothesis?.slice(0, 1900) ?? "",
                            });
                          }
                          queryClient.invalidateQueries({ queryKey: ["experiments", projectId] });
                          toast.success("Suggested experiments added to your tracker");
                        }}
                      >
                        Track suggested experiments
                      </Button>
                    </div>
                    <ReportBody report={latest} />
                    <div className="mt-4">
                      <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">Suggested experiments</p>
                      <div className="mt-2 grid gap-2 sm:grid-cols-2">
                        {latest.content.suggested_experiments?.map((e) => (
                          <div key={e.name} className="rounded-lg border border-[#E8E4DD] bg-[#FBF9F6] p-3 text-xs">
                            <p className="text-sm font-semibold text-[#121214]">{e.name}</p>
                            <p className="mt-1 text-[#5C5862]">{e.method}</p>
                            <p className="mt-1 text-[#6B4CFF]">Success: {e.success_criteria}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                ) : (
                  <EmptyState
                    title="No validation report yet"
                    message="Describe the idea, who it's for and what you'd build. Lumio will turn it into a falsifiable hypothesis, list your riskiest assumptions and suggest experiments."
                  />
                )}
              </SectionCard>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="experiments" className="mt-4">
          <SectionCard
            title="Experiment tracker"
            action={
              <Button size="sm" onClick={() => setNewExp(true)} data-testid="experiment-new-button">
                <Plus className="h-4 w-4" /> New experiment
              </Button>
            }
          >
            {experiments.isLoading ? (
              <SkeletonBlock className="h-24" />
            ) : exps.length === 0 ? (
              <EmptyState
                title="No experiments recorded yet"
                message="Add an experiment manually, or generate a validation report and track its suggested experiments."
              />
            ) : (
              <div className="grid gap-3 md:grid-cols-2" data-testid="experiment-list">
                {exps.map((e) => (
                  <div key={e.id} className="flex flex-col gap-2 rounded-lg border border-[#E8E4DD] p-4" data-testid={`experiment-card-${e.id}`}>
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-semibold text-[#121214]">{e.title}</p>
                      <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${STATUS_STYLES[e.status]}`} data-testid={`experiment-status-${e.id}`}>
                        {STATUS_LABELS[e.status]}
                      </span>
                    </div>
                    {e.method ? <p className="text-xs text-[#5C5862]">{e.method}</p> : null}
                    {e.success_criteria ? <p className="text-xs text-[#6B4CFF]">Success: {e.success_criteria}</p> : null}
                    {e.result ? (
                      <p className="rounded-md bg-[#F4F0EB] px-2 py-1.5 text-xs text-[#121214]" data-testid={`experiment-result-${e.id}`}>
                        <strong>Result:</strong> {e.result}
                      </p>
                    ) : null}
                    <div className="mt-1 flex items-center gap-2">
                      <Select
                        value={e.status}
                        onValueChange={(v) => updateExperiment.mutate({ id: e.id, status: v as ExperimentStatus })}
                      >
                        <SelectTrigger size="sm" className="w-32" data-testid={`experiment-status-select-${e.id}`}>
                          <SelectValue>{(v) => STATUS_LABELS[v as ExperimentStatus]}</SelectValue>
                        </SelectTrigger>
                        <SelectContent>
                          {(Object.keys(STATUS_LABELS) as ExperimentStatus[]).map((s) => (
                            <SelectItem key={s} value={s}>
                              {STATUS_LABELS[s]}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Button variant="outline" size="sm" onClick={() => setRecording(e)} data-testid={`experiment-record-button-${e.id}`}>
                        Record result
                      </Button>
                      <Button variant="ghost" size="icon-sm" className="ml-auto" onClick={() => setDeleting(e)} data-testid={`experiment-delete-${e.id}`}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SectionCard>
        </TabsContent>
      </Tabs>

      {newExp ? (
        <ExperimentDialog busy={addExperiment.isPending} onClose={() => setNewExp(false)} onSave={(b) => addExperiment.mutate(b)} />
      ) : null}
      {recording ? (
        <RecordDialog
          experiment={recording}
          busy={updateExperiment.isPending}
          onClose={() => setRecording(null)}
          onSave={(result, status) => updateExperiment.mutate({ id: recording.id, result, status })}
        />
      ) : null}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete experiment?"
        description={`"${deleting?.title ?? ""}" and its recorded result will be removed.`}
        onConfirm={() => deleting && deleteExperiment.mutate(deleting.id)}
        busy={deleteExperiment.isPending}
      />
    </div>
  );
}

function ExperimentDialog({
  onClose,
  onSave,
  busy,
}: {
  onClose: () => void;
  onSave: (b: { title: string; hypothesis: string; method: string; success_criteria: string }) => void;
  busy: boolean;
}) {
  const [f, setF] = useState({ title: "", hypothesis: "", method: "", success_criteria: "" });
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>New experiment</DialogTitle>
          <DialogDescription>Define it before you run it — especially what success looks like.</DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-3 py-2">
          {(
            [
              ["title", "Name", "e.g. Landing page smoke test"],
              ["hypothesis", "Hypothesis", "We believe… will… because…"],
              ["method", "Method", "How you'll run it"],
              ["success_criteria", "Success criteria", "The bar, decided in advance"],
            ] as const
          ).map(([k, label, ph]) => (
            <div key={k} className="flex flex-col gap-1.5">
              <Label htmlFor={`exp-${k}`}>{label}</Label>
              {k === "title" ? (
                <Input id={`exp-${k}`} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} placeholder={ph} data-testid={`experiment-${k}-input`} />
              ) : (
                <Textarea id={`exp-${k}`} rows={2} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} placeholder={ph} data-testid={`experiment-${k}-input`} />
              )}
            </div>
          ))}
        </div>
        <DialogFooter>
          <Button variant="outline" size="sm" onClick={onClose}>Cancel</Button>
          <Button size="sm" disabled={!f.title.trim() || busy} onClick={() => onSave(f)} data-testid="experiment-save-button">
            {busy ? "Saving…" : "Add experiment"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function RecordDialog({
  experiment,
  onClose,
  onSave,
  busy,
}: {
  experiment: Experiment;
  onClose: () => void;
  onSave: (result: string, status: ExperimentStatus) => void;
  busy: boolean;
}) {
  const [result, setResult] = useState(experiment.result);
  const [status, setStatus] = useState<ExperimentStatus>(experiment.status === "planned" ? "running" : experiment.status);
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Record result</DialogTitle>
          <DialogDescription>{experiment.title}</DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-3 py-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="exp-result">What happened?</Label>
            <Textarea id="exp-result" rows={4} value={result} onChange={(e) => setResult(e.target.value)} placeholder="Numbers, quotes, surprises." data-testid="experiment-result-input" />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label>Outcome</Label>
            <Select value={status} onValueChange={(v) => setStatus(v as ExperimentStatus)}>
              <SelectTrigger data-testid="experiment-outcome-select">
                <SelectValue>{(v) => STATUS_LABELS[v as ExperimentStatus]}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {(Object.keys(STATUS_LABELS) as ExperimentStatus[]).map((s) => (
                  <SelectItem key={s} value={s}>{STATUS_LABELS[s]}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" size="sm" onClick={onClose}>Cancel</Button>
          <Button size="sm" disabled={!result.trim() || busy} onClick={() => onSave(result, status)} data-testid="experiment-result-save-button">
            {busy ? "Saving…" : "Save result"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
