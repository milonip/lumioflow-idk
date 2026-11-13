// Goals: daily / monthly / quarterly, with add, complete and delete.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Check, Trash2 } from "lucide-react";
import { apiDelete, apiGet, apiPatch, apiPost } from "@/lib/api";
import type { Goal, Horizon } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ConfirmDialog, SkeletonBlock } from "@/components/shared";

const HORIZONS: { id: Horizon; label: string; hint: string }[] = [
  { id: "daily", label: "Daily", hint: "What must be true by tonight?" },
  { id: "monthly", label: "Monthly", hint: "The outcome this month is about." },
  { id: "quarterly", label: "Quarterly", hint: "The milestone that changes the business." },
];

export default function GoalsPanel({ projectId }: { projectId: string }) {
  const queryClient = useQueryClient();
  const [horizon, setHorizon] = useState<Horizon>("daily");
  const [title, setTitle] = useState("");
  const [deleting, setDeleting] = useState<Goal | null>(null);

  const goals = useQuery({
    queryKey: ["goals", projectId],
    queryFn: () => apiGet<Goal[]>(`/goals?project_id=${projectId}`),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["goals", projectId] });
    queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
  };

  const add = useMutation({
    mutationFn: () => apiPost<Goal>("/goals", { project_id: projectId, horizon, title: title.trim() }),
    onSuccess: () => {
      setTitle("");
      invalidate();
      toast.success("Goal added");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const toggle = useMutation({
    mutationFn: (g: Goal) => apiPatch<Goal>(`/goals/${g.id}`, { status: g.status === "done" ? "active" : "done" }),
    onSuccess: invalidate,
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiDelete(`/goals/${id}`),
    onSuccess: () => {
      setDeleting(null);
      invalidate();
      toast.success("Goal deleted");
    },
  });

  const list = (goals.data ?? []).filter((g) => g.horizon === horizon);
  const hint = HORIZONS.find((h) => h.id === horizon)?.hint ?? "";

  return (
    <div className="flex flex-col gap-3" data-testid="goals-panel">
      <Tabs value={horizon} onValueChange={(v) => setHorizon(v as Horizon)}>
        <TabsList>
          {HORIZONS.map((h) => (
            <TabsTrigger key={h.id} value={h.id} data-testid={`goals-tab-${h.id}`}>
              {h.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (title.trim()) add.mutate();
        }}
      >
        <Input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder={hint}
          data-testid="goal-add-input"
        />
        <Button type="submit" size="sm" variant="outline" disabled={!title.trim() || add.isPending} data-testid="goal-add-button">
          Add
        </Button>
      </form>
      {goals.isLoading ? (
        <SkeletonBlock className="h-16 w-full" />
      ) : list.length === 0 ? (
        <p className="rounded-lg border border-dashed border-[#E8E4DD] px-3 py-4 text-center text-xs text-[#8A8494]" data-testid="goals-empty">
          No {horizon} goals yet.
        </p>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {list.map((g) => (
            <li
              key={g.id}
              className="flex items-center gap-2 rounded-lg border border-[#E8E4DD] bg-white px-3 py-2"
              data-testid={`goal-item-${g.id}`}
            >
              <button
                onClick={() => toggle.mutate(g)}
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border transition-colors duration-150 ${
                  g.status === "done" ? "border-[#121214] bg-[#E5FF00]" : "border-[#D5CFC5] hover:border-[#121214]"
                }`}
                aria-label={g.status === "done" ? "Mark goal active" : "Mark goal done"}
                data-testid={`goal-toggle-${g.id}`}
              >
                {g.status === "done" ? <Check className="h-3 w-3 text-[#121214]" /> : null}
              </button>
              <span className={`flex-1 text-sm ${g.status === "done" ? "text-[#8A8494] line-through" : "text-[#121214]"}`}>
                {g.title}
              </span>
              <Button variant="ghost" size="icon-xs" onClick={() => setDeleting(g)} data-testid={`goal-delete-${g.id}`}>
                <Trash2 className="h-3 w-3" />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete this goal?"
        description={`"${deleting?.title ?? ""}" will be removed.`}
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        busy={remove.isPending}
      />
    </div>
  );
}
