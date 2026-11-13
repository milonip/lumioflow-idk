// AI Co-Founder conversation surface — used compact on the dashboard and full
// on /dashboard/cofounder. Persisted server-side per project.
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowUp, BookmarkPlus } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import type { AiStatus, ChatMessage, ChatResult } from "@/types";
import Lumio from "@/components/Lumio";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { errorFrom } from "@/lib/errors";

export const PROMPT_STARTERS = [
  "What should I focus on this week?",
  "Challenge my riskiest assumption",
  "How should I price this?",
  "Draft a plan for my first 10 customers",
];

/** Minimal, safe markdown-ish rendering: paragraphs, bullets, bold, italics, rules. */
function renderText(text: string) {
  const blocks = text.split(/\n{2,}/);
  // Parsed text is static per message, so position-derived keys are stable here.
  return blocks.map((block, i) => {
    const lines = block.split("\n");
    if (block.trim() === "---") return <hr key={i} className="my-2 border-current opacity-15" />;
    if (lines.every((l) => /^\s*[-*•]\s+/.test(l))) {
      return (
        <ul key={i} className="my-1 list-disc space-y-1 pl-5">
          {lines.map((l, j) => (
            <li key={`${i}-${j}-${l.length}`}>{inline(l.replace(/^\s*[-*•]\s+/, ""))}</li>
          ))}
        </ul>
      );
    }
    return (
      <p key={i} className="my-1 whitespace-pre-wrap">
        {lines.map((l, j) => (
          <span key={j}>
            {inline(l.replace(/^\s*[-*•]\s+/, "• "))}
            {j < lines.length - 1 ? "\n" : null}
          </span>
        ))}
      </p>
    );
  });
}

function inline(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
  return parts.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) return <strong key={i}>{p.slice(2, -2)}</strong>;
    if (p.startsWith("*") && p.endsWith("*") && p.length > 2) return <em key={i} className="opacity-80">{p.slice(1, -1)}</em>;
    return <span key={i}>{p}</span>;
  });
}

export default function CoFounderChat({
  projectId,
  conversationId,
  onConversationChange,
  aiStatus,
  variant = "full",
}: {
  projectId: string;
  conversationId: string | null;
  onConversationChange: (id: string) => void;
  aiStatus: AiStatus | undefined;
  variant?: "full" | "compact";
}) {
  const queryClient = useQueryClient();
  const [input, setInput] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const messagesQuery = useQuery({
    queryKey: ["messages", conversationId],
    queryFn: () => apiGet<ChatMessage[]>(`/ai/conversations/${conversationId}/messages`),
    enabled: !!conversationId,
  });

  const send = useMutation({
    mutationFn: (message: string) =>
      apiPost<ChatResult>("/ai/chat", { project_id: projectId, conversation_id: conversationId, message }),
    onMutate: (message) => setPending(message),
    onSuccess: (result) => {
      setPending(null);
      queryClient.setQueryData<ChatMessage[]>(["messages", result.conversation.id], (old) => [
        ...(old ?? []),
        result.user_message,
        result.assistant_message,
      ]);
      queryClient.invalidateQueries({ queryKey: ["conversations", projectId] });
      if (result.conversation.id !== conversationId) onConversationChange(result.conversation.id);
    },
    onError: (e) => {
      setPending(null);
      toast.error(`Lumio couldn't reply: ${errorFrom(e)}`);
    },
  });

  const saveToBrain = useMutation({
    mutationFn: (m: ChatMessage) =>
      apiPost("/brain", {
        project_id: projectId,
        title: `Co-founder insight · ${new Date(m.created_at).toLocaleDateString()}`,
        category: "decision",
        content: m.content.replace(/\n+---\n+\*Demo mode[\s\S]*$/, "").trim(),
        tags: ["ai-cofounder"],
        source: "ai",
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["brain", projectId] });
      toast.success("Saved to Business Brain");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const messages = conversationId ? messagesQuery.data ?? [] : [];

  const messageCount = messages.length;
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messageCount, pending]);

  const submit = (text: string) => {
    const message = text.trim();
    if (!message || send.isPending) return;
    setInput("");
    send.mutate(message);
  };

  const compact = variant === "compact";

  return (
    <div
      className={`flex flex-col overflow-hidden rounded-xl bg-[#121214] text-[#F5F3EF] ${compact ? "h-[30rem]" : "h-[calc(100svh-12rem)] min-h-[28rem]"}`}
      data-testid="cofounder-chat"
    >
      <div className="flex items-center gap-3 border-b border-[#2E2B38] px-5 py-4">
        <Lumio mood={send.isPending ? "thinking" : "focused"} size="sm" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold">What would you like to move forward today?</p>
          <p className="truncate text-xs text-[#A8A4B2]">
            {aiStatus?.mode === "connected"
              ? `Lumio · ${aiStatus.models.chat ?? "connected model"} · reads your Business Brain`
              : aiStatus?.mode === "demo" ? "Lumio · development demo provider (template replies)" : "AI not connected — messages can't be answered yet"}
          </p>
        </div>
      </div>

      <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto px-5 py-4" data-testid="chat-messages">
        {messages.length === 0 && !pending ? (
          <div className="flex h-full flex-col justify-center gap-3">
            <p className="text-sm text-[#A8A4B2]">
              Ask about a decision, a risk, a plan — Lumio uses your project's saved context.
            </p>
            <div className="flex flex-wrap gap-2">
              {PROMPT_STARTERS.map((p, i) => (
                <button
                  key={p}
                  onClick={() => submit(p)}
                  className="rounded-full border border-[#2E2B38] bg-[#1A1920] px-3 py-1.5 text-xs text-[#EAE7E1] transition-colors duration-150 hover:border-[#E5FF00]/60 hover:text-white"
                  data-testid={`chat-starter-${i}`}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
            data-testid={`chat-message-${m.role}`}
          >
            <div
              className={`group relative max-w-[85%] rounded-xl px-4 py-3 text-sm leading-relaxed ${
                m.role === "user" ? "bg-[#E5FF00] text-[#121214]" : "border border-[#2E2B38] bg-[#1A1920] text-[#EAE7E1]"
              }`}
            >
              {renderText(m.content)}
              {m.role === "assistant" ? (
                <button
                  onClick={() => saveToBrain.mutate(m)}
                  className="mt-2 inline-flex items-center gap-1 text-[11px] text-[#A8A4B2] transition-colors duration-150 hover:text-[#E5FF00]"
                  data-testid={`chat-save-to-brain-${m.id}`}
                >
                  <BookmarkPlus className="h-3 w-3" /> Save to Business Brain
                </button>
              ) : null}
            </div>
          </div>
        ))}

        {pending ? (
          <>
            <div className="flex justify-end">
              <div className="max-w-[85%] rounded-xl bg-[#E5FF00] px-4 py-3 text-sm text-[#121214]">{pending}</div>
            </div>
            <div className="flex items-center gap-2 text-xs text-[#A8A4B2]" data-testid="chat-thinking">
              <span className="h-2 w-2 rounded-full bg-[#6B4CFF] motion-safe:animate-pulse" />
              Lumio is thinking about your project…
            </div>
          </>
        ) : null}
      </div>

      <form
        className="border-t border-[#2E2B38] p-3"
        onSubmit={(e) => {
          e.preventDefault();
          submit(input);
        }}
      >
        <div className="flex items-end gap-2 rounded-xl border border-[#2E2B38] bg-[#1A1920] p-2 focus-within:border-[#E5FF00]/60">
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(input);
              }
            }}
            rows={compact ? 1 : 2}
            placeholder="Ask your co-founder…"
            className="min-h-0 flex-1 resize-none border-0 bg-transparent text-sm text-[#F5F3EF] shadow-none placeholder:text-[#8E8A98] focus-visible:ring-0 dark:bg-transparent"
            data-testid="chat-input"
          />
          <Button
            type="submit"
            size="icon"
            disabled={!input.trim() || send.isPending}
            className="shrink-0 bg-[#E5FF00] text-[#121214] hover:bg-[#D4EC00]"
            data-testid="chat-send-button"
            aria-label="Send message"
          >
            <ArrowUp className="h-4 w-4" />
          </Button>
        </div>
      </form>
    </div>
  );
}
