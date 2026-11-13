// Functional task list: add, edit, complete, delete, deadlines, priorities.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CalendarDays, Pencil, Trash2 } from "lucide-react";
import { apiDelete, apiGet, apiPatch, apiPost } from "@/lib/api";
import type { Priority, Task } from "@/types";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ConfirmDialog, EmptyState, SkeletonBlock } from "@/components/shared";
import Lumio from "@/components/Lumio";

const PRIORITY_STYLES: Record<Priority, string> = {
  high: "border-[#EF4444]/40 bg-[#FEECEC] text-[#B42318]",
  medium: "border-[#F59E0B]/40 bg-[#FEF3C7] text-[#92400E]",
  low: "border-[#E8E4DD] bg-[#F4F0EB] text-[#5C5862]",
};

function todayIsoLocal(): string {
  return new Date().toISOString().slice(0, 10);
}

export default function TaskList({ projectId }: { projectId: string }) {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<Priority>("medium");
  const [dueDate, setDueDate] = useState("");
  const [editing, setEditing] = useState<Task | null>(null);
  const [deleting, setDeleting] = useState<Task | null>(null);

  const tasksQuery = useQuery({
    queryKey: ["tasks", projectId],
    queryFn: () => apiGet<Task[]>(`/tasks?project_id=${projectId}`),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["tasks", projectId] });
    queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
  };

  const addTask = useMutation({
    mutationFn: () =>
      apiPost<Task>("/tasks", {
        project_id: projectId,
        title: title.trim(),
        priority,
        due_date: dueDate || null,
        module: "dashboard",
      }),
    onSuccess: () => {
      setTitle("");
      setDueDate("");
      setPriority("medium");
      invalidate();
      toast.success("Task added");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const toggle = useMutation({
    mutationFn: (task: Task) => apiPatch<Task>(`/tasks/${task.id}`, { completed: !task.completed }),
    onSuccess: invalidate,
    onError: (e: Error) => toast.error(e.message),
  });

  const updateTask = useMutation({
    mutationFn: (task: Task) =>
      apiPatch<Task>(`/tasks/${task.id}`, {
        title: task.title,
        notes: task.notes,
        priority: task.priority,
        due_date: task.due_date,
      }),
    onSuccess: () => {
      setEditing(null);
      invalidate();
      toast.success("Task updated");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const deleteTask = useMutation({
    mutationFn: (id: string) => apiDelete(`/tasks/${id}`),
    onSuccess: () => {
      setDeleting(null);
      invalidate();
      toast.success("Task deleted");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  if (tasksQuery.isLoading) {
    return (
      <div className="flex flex-col gap-2">
        <SkeletonBlock className="h-10 w-full" />
        <SkeletonBlock className="h-10 w-full" />
        <SkeletonBlock className="h-10 w-2/3" />
      </div>
    );
  }

  const tasks = tasksQuery.data ?? [];
  const open = tasks.filter((t) => !t.completed);
  const done = tasks.filter((t) => t.completed);

  return (
    <div className="flex flex-col gap-4" data-testid="task-list">
      {/* Add form */}
      <form
        className="flex flex-col gap-2 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault();
          if (title.trim()) addTask.mutate();
        }}
        data-testid="task-add-form"
      >
        <Input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Add a priority — e.g. Call 3 potential customers"
          className="flex-1"
          data-testid="task-add-title-input"
        />
        <div className="flex gap-2">
          <Select value={priority} onValueChange={(v) => setPriority(v as Priority)}>
            <SelectTrigger className="w-28" data-testid="task-add-priority-select">
              <SelectValue>{priority}</SelectValue>
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="high">High</SelectItem>
              <SelectItem value="medium">Medium</SelectItem>
              <SelectItem value="low">Low</SelectItem>
            </SelectContent>
          </Select>
          <Input
            type="date"
            value={dueDate}
            min="2000-01-01"
            onChange={(e) => setDueDate(e.target.value)}
            className="w-36"
            data-testid="task-add-due-input"
          />
          <Button type="submit" size="sm" disabled={!title.trim() || addTask.isPending} data-testid="task-add-button">
            Add
          </Button>
        </div>
      </form>

      {tasks.length === 0 ? (
        <EmptyState
          mood="focused"
          title="No daily priorities yet"
          message="Add the two or three things that would genuinely move your business forward today."
        />
      ) : (
        <ul className="flex flex-col gap-1.5" data-testid="task-open-list">
          {open.map((task) => {
            const overdue = task.due_date && task.due_date < todayIsoLocal();
            return (
              <li
                key={task.id}
                className="group flex items-center gap-3 rounded-lg border border-[#E8E4DD] bg-white px-3 py-2.5 transition-colors hover:border-[#D5CFC5]"
                data-testid={`task-item-${task.id}`}
              >
                <Checkbox
                  checked={task.completed}
                  onCheckedChange={() => toggle.mutate(task)}
                  data-testid={`task-complete-checkbox-${task.id}`}
                  aria-label={`Mark ${task.title} complete`}
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-[#121214]">{task.title}</p>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-[#8A8494]">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${PRIORITY_STYLES[task.priority]}`}>
                      {task.priority}
                    </span>
                    {task.due_date ? (
                      <span className={`inline-flex items-center gap-1 ${overdue ? "font-semibold text-[#B42318]" : ""}`}>
                        <CalendarDays className="h-3 w-3" /> {task.due_date}
                        {overdue ? " · overdue" : ""}
                      </span>
                    ) : null}
                    {task.module !== "dashboard" ? <span className="text-[11px]">· {task.module}</span> : null}
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Button variant="ghost" size="icon-sm" onClick={() => setEditing(task)} data-testid={`task-edit-button-${task.id}`}>
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  <Button variant="ghost" size="icon-sm" onClick={() => setDeleting(task)} data-testid={`task-delete-button-${task.id}`}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {done.length > 0 ? (
        <div>
          <p className="pb-2 text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">
            Completed ({done.length})
          </p>
          <ul className="flex flex-col gap-1.5 opacity-70" data-testid="task-done-list">
            {done.map((task) => (
              <li key={task.id} className="flex items-center gap-3 rounded-lg border border-[#E8E4DD] bg-[#FBF9F6] px-3 py-2">
                <Checkbox checked onCheckedChange={() => toggle.mutate(task)} data-testid={`task-uncomplete-checkbox-${task.id}`} />
                <span className="flex-1 truncate text-sm text-[#8A8494] line-through">{task.title}</span>
                <Button variant="ghost" size="icon-sm" onClick={() => setDeleting(task)} data-testid={`task-delete-done-button-${task.id}`}>
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {/* Edit dialog */}
      {editing ? (
        <Dialog open onOpenChange={(v) => !v && setEditing(null)}>
          <DialogContent className="max-w-md">
            <DialogHeader>
              <DialogTitle>Edit task</DialogTitle>
              <DialogDescription>Update the details of this priority.</DialogDescription>
            </DialogHeader>
            <TaskEditForm
              task={editing}
              busy={updateTask.isPending}
              onSave={(t) => updateTask.mutate(t)}
            />
          </DialogContent>
        </Dialog>
      ) : null}

      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete this task?"
        description={`"${deleting?.title ?? ""}" will be permanently removed.`}
        onConfirm={() => deleting && deleteTask.mutate(deleting.id)}
        busy={deleteTask.isPending}
      />

      {tasksQuery.isError ? (
        <div className="flex items-center gap-2 rounded-lg bg-[#FEECEC] px-3 py-2 text-xs text-[#B42318]">
          <Lumio mood="confused" size="xs" /> Couldn't load tasks. Is the backend running?
        </div>
      ) : null}
    </div>
  );
}

function TaskEditForm({ task, onSave, busy }: { task: Task; onSave: (t: Task) => void; busy: boolean }) {
  const [draft, setDraft] = useState<Task>(task);
  return (
    <div className="flex flex-col gap-3 py-2">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="task-edit-title">Title</Label>
        <Input
          id="task-edit-title"
          value={draft.title}
          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
          data-testid="task-edit-title-input"
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="task-edit-notes">Notes</Label>
        <Textarea
          id="task-edit-notes"
          value={draft.notes}
          onChange={(e) => setDraft({ ...draft, notes: e.target.value })}
          rows={3}
          data-testid="task-edit-notes-input"
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="flex flex-col gap-1.5">
          <Label>Priority</Label>
          <Select
            value={draft.priority}
            onValueChange={(v) => setDraft({ ...draft, priority: v as Priority })}
            data-testid="task-edit-priority-select"
          >
            <SelectTrigger>
              <SelectValue>{draft.priority}</SelectValue>
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="high">High</SelectItem>
              <SelectItem value="medium">Medium</SelectItem>
              <SelectItem value="low">Low</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="task-edit-due">Deadline</Label>
          <Input
            id="task-edit-due"
            type="date"
            value={draft.due_date ?? ""}
            onChange={(e) => setDraft({ ...draft, due_date: e.target.value || null })}
            data-testid="task-edit-due-input"
          />
        </div>
      </div>
      <DialogFooter>
        <Button
          size="sm"
          onClick={() => onSave(draft)}
          disabled={busy || !draft.title.trim()}
          data-testid="task-edit-save-button"
        >
          {busy ? "Saving…" : "Save changes"}
        </Button>
      </DialogFooter>
    </div>
  );
}
