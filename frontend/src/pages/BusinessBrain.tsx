// Business Brain: the project's knowledge base — search, categories, recent
// activity, create/edit/delete, text-file upload. The AI Co-Founder reads from it.
import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Pencil, Plus, Search, Trash2, Upload } from "lucide-react";
import { apiDelete, apiGet, apiPatch, apiPost, apiUpload } from "@/lib/api";
import type { BrainDoc, BrainSummary } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import { ConfirmDialog, EmptyState, NoProject, PageHeader, SectionCard, SkeletonBlock, formatDate } from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { errorFrom } from "@/lib/errors";

export const CATEGORIES: Record<string, string> = {
  idea: "Business idea",
  market: "Market research",
  validation: "Validation",
  strategy: "Strategy",
  finance: "Financials",
  brand: "Brand",
  product: "Product",
  launch: "Launch",
  decision: "Decisions",
  note: "Notes",
  document: "Uploaded documents",
};

interface Draft {
  id?: string;
  title: string;
  category: string;
  content: string;
  tags: string;
}

export default function BusinessBrain() {
  const { activeProject } = useDash();
  const projectId = activeProject?.id;
  const queryClient = useQueryClient();
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [editing, setEditing] = useState<Draft | null>(null);
  const [viewing, setViewing] = useState<BrainDoc | null>(null);
  const [deleting, setDeleting] = useState<BrainDoc | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const params = new URLSearchParams({ project_id: projectId ?? "", q, category });
  const docs = useQuery({
    queryKey: ["brain", projectId, q, category],
    queryFn: () => apiGet<BrainDoc[]>(`/brain?${params.toString()}`),
    enabled: !!projectId,
  });
  const summary = useQuery({
    queryKey: ["brain", projectId, "summary"],
    queryFn: () => apiGet<BrainSummary>(`/brain/summary?project_id=${projectId}`),
    enabled: !!projectId,
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["brain", projectId] });
    queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
  };

  const save = useMutation({
    mutationFn: (d: Draft) => {
      const body = {
        title: d.title.trim(),
        category: d.category,
        content: d.content,
        tags: d.tags.split(",").map((t) => t.trim()).filter(Boolean).slice(0, 20),
      };
      return d.id ? apiPatch<BrainDoc>(`/brain/${d.id}`, body) : apiPost<BrainDoc>("/brain", { ...body, project_id: projectId });
    },
    onSuccess: (_r, d) => {
      setEditing(null);
      invalidate();
      toast.success(d.id ? "Record updated" : "Saved to Business Brain");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiDelete(`/brain/${id}`),
    onSuccess: () => {
      setDeleting(null);
      setViewing(null);
      invalidate();
      toast.success("Record deleted");
    },
  });

  const [uploadError, setUploadError] = useState<{ file: string; message: string; fix: string } | null>(null);
  const upload = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("project_id", projectId ?? "");
      form.append("file", file);
      return apiUpload<BrainDoc>("/brain/upload", form);
    },
    onSuccess: (d) => {
      invalidate();
      setUploadError(null);
      toast.success(`"${d.title}" added to your Business Brain`);
    },
    onError: (e, file) => {
      const detail = (e as { body?: { detail?: unknown } }).body?.detail;
      const d = detail && typeof detail === "object" ? (detail as { message?: string; fix?: string }) : null;
      setUploadError({ file: file.name, message: d?.message ?? errorFrom(e), fix: d?.fix ?? "Check the file and try again. If it keeps failing, email support@lumioflow.io." });
    },
  });
  const onFile = (file: File) => {
    if (file.size > 5 * 1024 * 1024) {
      return setUploadError({ file: file.name, message: `This file is ${(file.size / 1048576).toFixed(1)} MB — the limit is 5 MB.`, fix: "Compress the PDF, remove images, or split it into smaller parts and upload each one." });
    }
    setUploadError(null);
    upload.mutate(file);
  };

  if (!projectId) return <NoProject />;
  const list = docs.data ?? [];
  const uploadErrorBox = uploadError ? (
    <div role="alert" className="flex items-start justify-between gap-4 rounded-lg border border-[#B42318]/30 bg-[#FEF3F2] px-4 py-3 text-sm" data-testid="brain-upload-error">
      <div>
        <p className="font-semibold text-[#B42318]">Couldn't add “{uploadError.file}”</p>
        <p className="mt-0.5 text-[#7A271A]" data-testid="brain-upload-error-message">{uploadError.message}</p>
        <p className="mt-1 text-xs text-[#5C5862]" data-testid="brain-upload-error-fix"><strong>How to fix:</strong> {uploadError.fix}</p>
        <p className="mt-1 text-[11px] text-[#8A8494]">Supported: PDF with selectable text, Word (.docx), .txt, .md, .csv, .json — up to 5 MB.</p>
      </div>
      <button type="button" className="text-xs font-semibold text-[#5C5862] hover:text-[#121214]" onClick={() => setUploadError(null)} data-testid="brain-upload-error-dismiss">Dismiss</button>
    </div>
  ) : null;
  const s = summary.data;

  return (
    <div className="flex flex-col gap-6" data-testid="brain-page">
      {uploadErrorBox}
      <PageHeader
        title="Business Brain"
        description="Everything LumioFlow knows about this business. Your AI Co-Founder reads these records when it answers — keep them accurate and you'll never repeat yourself."
      >
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,.txt,.md,.csv,.json"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onFile(f);
            e.target.value = "";
          }}
          data-testid="brain-file-input"
        />
        <Button variant="outline" onClick={() => fileRef.current?.click()} data-testid="brain-upload-button">
          <Upload className="h-4 w-4" /> {upload.isPending ? "Uploading…" : "Upload PDF / Word / text"}
        </Button>
        <Button onClick={() => setEditing({ title: "", category: "note", content: "", tags: "" })} data-testid="brain-new-button">
          <Plus className="h-4 w-4" /> New record
        </Button>
      </PageHeader>

      <div className="grid gap-6 lg:grid-cols-12">
        <aside className="flex flex-col gap-6 lg:col-span-3">
          <SectionCard title="Categories" testId="brain-categories">
            <ul className="flex flex-col gap-0.5 text-sm">
              <li>
                <button
                  onClick={() => setCategory("")}
                  className={`flex w-full justify-between rounded-md px-2 py-1.5 transition-colors duration-150 ${category === "" ? "bg-[#121214] text-white" : "hover:bg-[#F4F0EB]"}`}
                  data-testid="brain-category-all"
                >
                  All <span className="font-mono text-xs opacity-70">{s?.total ?? 0}</span>
                </button>
              </li>
              {Object.entries(CATEGORIES).map(([k, label]) => (
                <li key={k}>
                  <button
                    onClick={() => setCategory(k)}
                    className={`flex w-full justify-between rounded-md px-2 py-1.5 transition-colors duration-150 ${category === k ? "bg-[#121214] text-white" : "text-[#5C5862] hover:bg-[#F4F0EB]"}`}
                    data-testid={`brain-category-${k}`}
                  >
                    {label} <span className="font-mono text-xs opacity-70">{s?.by_category[k] ?? 0}</span>
                  </button>
                </li>
              ))}
            </ul>
          </SectionCard>
          <SectionCard title="Recent activity" testId="brain-recent">
            {(s?.recent ?? []).length === 0 ? (
              <p className="text-xs text-[#8A8494]">Nothing yet.</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {s!.recent.map((d) => (
                  <li key={d.id}>
                    <button onClick={() => setViewing(d)} className="w-full text-left" data-testid={`brain-recent-${d.id}`}>
                      <span className="block truncate text-sm text-[#121214]">{d.title}</span>
                      <span className="text-[11px] text-[#8A8494]">{CATEGORIES[d.category] ?? d.category} · {formatDate(d.updated_at)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </SectionCard>
        </aside>

        <div className="flex flex-col gap-4 lg:col-span-9">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8A8494]" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search titles, content and tags…" className="h-11 bg-white pl-9" data-testid="brain-search-input" />
          </div>
          {docs.isLoading ? (
            <SkeletonBlock className="h-48" />
          ) : list.length === 0 ? (
            <EmptyState
              title={q || category ? "No matching records" : "Your Business Brain is empty"}
              message={q || category ? "Try a different search or category." : "Records appear automatically from onboarding and every module — or add notes and decisions yourself."}
            />
          ) : (
            <ul className="grid gap-3 md:grid-cols-2" data-testid="brain-list">
              {list.map((d) => (
                <li key={d.id} className="group flex flex-col gap-2 rounded-xl border border-[#E8E4DD] bg-white p-4 transition-colors duration-150 hover:border-[#D5CFC5]" data-testid={`brain-doc-${d.id}`}>
                  <div className="flex items-start justify-between gap-2">
                    <button onClick={() => setViewing(d)} className="min-w-0 text-left" data-testid={`brain-doc-open-${d.id}`}>
                      <p className="truncate text-sm font-semibold text-[#121214]">{d.title}</p>
                      <p className="text-[11px] text-[#8A8494]">{CATEGORIES[d.category] ?? d.category} · from {d.source} · {formatDate(d.updated_at)}</p>
                    </button>
                    <div className="flex shrink-0 gap-0.5">
                      <Button
                        variant="ghost"
                        size="icon-xs"
                        onClick={() => setEditing({ id: d.id, title: d.title, category: d.category, content: d.content, tags: d.tags.join(", ") })}
                        data-testid={`brain-doc-edit-${d.id}`}
                      >
                        <Pencil className="h-3 w-3" />
                      </Button>
                      <Button variant="ghost" size="icon-xs" onClick={() => setDeleting(d)} data-testid={`brain-doc-delete-${d.id}`}>
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                  <p className="line-clamp-3 text-xs leading-relaxed text-[#5C5862]">{d.content || "—"}</p>
                  {d.tags.length ? (
                    <div className="flex flex-wrap gap-1">
                      {d.tags.map((t) => (
                        <span key={t} className="rounded-full bg-[#F4F0EB] px-2 py-0.5 text-[10px] text-[#5C5862]">#{t}</span>
                      ))}
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* View */}
      {viewing ? (
        <Dialog open onOpenChange={(v) => !v && setViewing(null)}>
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle>{viewing.title}</DialogTitle>
              <DialogDescription>{CATEGORIES[viewing.category] ?? viewing.category} · {formatDate(viewing.updated_at)}</DialogDescription>
            </DialogHeader>
            <div className="max-h-[60vh] overflow-y-auto whitespace-pre-wrap text-sm leading-relaxed text-[#121214]" data-testid="brain-view-content">
              {viewing.content}
            </div>
            <DialogFooter>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setEditing({ id: viewing.id, title: viewing.title, category: viewing.category, content: viewing.content, tags: viewing.tags.join(", ") });
                  setViewing(null);
                }}
              >
                Edit
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      ) : null}

      {/* Create / edit */}
      {editing ? (
        <Dialog open onOpenChange={(v) => !v && setEditing(null)}>
          <DialogContent className="max-w-xl">
            <DialogHeader>
              <DialogTitle>{editing.id ? "Edit record" : "New record"}</DialogTitle>
              <DialogDescription>Write it the way you'd brief a new co-founder.</DialogDescription>
            </DialogHeader>
            <div className="flex flex-col gap-3 py-2">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="brain-title">Title</Label>
                <Input id="brain-title" value={editing.title} onChange={(e) => setEditing({ ...editing, title: e.target.value })} data-testid="brain-title-input" />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label>Category</Label>
                <Select value={editing.category} onValueChange={(v) => setEditing({ ...editing, category: v })}>
                  <SelectTrigger data-testid="brain-category-select">
                    <SelectValue>{(v) => CATEGORIES[v as string]}</SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {Object.entries(CATEGORIES).map(([k, label]) => (
                      <SelectItem key={k} value={k}>{label}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="brain-content">Content</Label>
                <Textarea id="brain-content" rows={8} value={editing.content} onChange={(e) => setEditing({ ...editing, content: e.target.value })} data-testid="brain-content-input" />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="brain-tags">Tags (comma separated)</Label>
                <Input id="brain-tags" value={editing.tags} onChange={(e) => setEditing({ ...editing, tags: e.target.value })} data-testid="brain-tags-input" />
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" size="sm" onClick={() => setEditing(null)}>Cancel</Button>
              <Button size="sm" disabled={!editing.title.trim() || save.isPending} onClick={() => save.mutate(editing)} data-testid="brain-save-button">
                {save.isPending ? "Saving…" : "Save"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      ) : null}

      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete this record?"
        description={`"${deleting?.title ?? ""}" will be removed and your AI Co-Founder will no longer use it.`}
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        busy={remove.isPending}
      />
    </div>
  );
}
