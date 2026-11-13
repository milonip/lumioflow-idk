// AI Co-Founder: full-page conversation with history per project.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { MessageSquarePlus, Trash2 } from "lucide-react";
import { apiDelete, apiGet } from "@/lib/api";
import type { Conversation } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import CoFounderChat from "@/components/CoFounderChat";
import { AiModeBadge, ConfirmDialog, NoProject, PageHeader, formatDate } from "@/components/shared";
import { Button } from "@/components/ui/button";

export default function CoFounder() {
  const { activeProject, aiStatus } = useDash();
  const projectId = activeProject?.id;
  const queryClient = useQueryClient();
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<Conversation | null>(null);

  const conversations = useQuery({
    queryKey: ["conversations", projectId],
    queryFn: () => apiGet<Conversation[]>(`/ai/conversations?project_id=${projectId}`),
    enabled: !!projectId,
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiDelete(`/ai/conversations/${id}`),
    onSuccess: (_d, id) => {
      queryClient.invalidateQueries({ queryKey: ["conversations", projectId] });
      if (conversationId === id) setConversationId(null);
      setDeleting(null);
      toast.success("Conversation deleted");
    },
  });

  if (!projectId) return <NoProject />;
  const list = conversations.data ?? [];

  return (
    <div className="flex flex-col gap-6" data-testid="cofounder-page">
      <PageHeader
        title="AI Co-Founder"
        description={`Lumio knows ${activeProject.name}: its stage, your onboarding answers and everything in the Business Brain. Ask it to challenge you.`}
      >
        {aiStatus ? <AiModeBadge mode={aiStatus.mode} provider={aiStatus.models.chat ?? undefined} /> : null}
      </PageHeader>
      {aiStatus && aiStatus.mode !== "connected" && aiStatus.mode !== "demo" ? (
        <p className="rounded-lg border border-[#E8E4DD] bg-white px-4 py-3 text-xs leading-relaxed text-[#5C5862]" data-testid="cofounder-not-connected-banner">
          <strong>AI not connected.</strong> {aiStatus.setup_instructions} Your conversations, Business Brain and every other module still work.
        </p>
      ) : null}
      {aiStatus?.mode === "demo" ? (
        <p className="rounded-lg border border-[#F59E0B]/40 bg-[#FEF3C7] px-4 py-3 text-xs leading-relaxed text-[#92400E]" data-testid="cofounder-demo-banner">
          <strong>Demo mode:</strong> no AI provider is configured, so replies are template-based (they still use your project name and Business Brain titles). Connect your own OpenAI-compatible endpoint — e.g. Qwen / DeepSeek on your servers — from{" "}
          <a href="/dashboard/settings" className="font-semibold underline">Settings → AI provider</a>.
        </p>
      ) : null}
      <div className="grid gap-6 lg:grid-cols-12">
        <aside className="flex flex-col gap-2 lg:col-span-3" data-testid="conversation-list">
          <Button variant="outline" onClick={() => setConversationId(null)} data-testid="conversation-new-button">
            <MessageSquarePlus className="h-4 w-4" /> New conversation
          </Button>
          {list.length === 0 ? (
            <p className="px-1 pt-2 text-xs text-[#8A8494]">Conversations are saved per project.</p>
          ) : (
            <ul className="flex flex-col gap-0.5">
              {list.map((c) => (
                <li key={c.id} className="group flex items-center gap-1">
                  <button
                    onClick={() => setConversationId(c.id)}
                    className={`min-w-0 flex-1 rounded-lg px-2.5 py-2 text-left text-sm transition-colors duration-150 ${conversationId === c.id ? "bg-[#121214] text-white" : "text-[#5C5862] hover:bg-[#F4F0EB]"}`}
                    data-testid={`conversation-item-${c.id}`}
                  >
                    <span className="block truncate">{c.title}</span>
                    <span className="block text-[11px] opacity-60">{formatDate(c.updated_at)}</span>
                  </button>
                  <Button variant="ghost" size="icon-xs" onClick={() => setDeleting(c)} data-testid={`conversation-delete-${c.id}`}>
                    <Trash2 className="h-3 w-3" />
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </aside>
        <div className="lg:col-span-9">
          <CoFounderChat
            key={conversationId ?? "new"}
            projectId={projectId}
            conversationId={conversationId}
            onConversationChange={setConversationId}
            aiStatus={aiStatus}
          />
        </div>
      </div>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete conversation?"
        description="All messages in this conversation will be permanently removed."
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        busy={remove.isPending}
      />
    </div>
  );
}
