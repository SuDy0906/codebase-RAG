"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { API, ChatRequestBody, streamSSE } from "../lib/api";
import { clearChatHistory, loadChatHistory, saveChatHistory, StoredMessage } from "../lib/chatHistory";
import CitationChip, { Source } from "./CitationChip";
import FileFocusInput from "./FileFocusInput";
import MessageContent from "./MessageContent";
import SnippetDrawer from "./SnippetDrawer";
import SourcesPanel from "./SourcesPanel";
import {
  TurnUsage,
  TurnUsageLine,
  SessionUsage,
  SessionUsageBar,
  loadSessionUsage,
  saveSessionUsage,
  mergeTurnIntoSession,
} from "./ChatTokenStats";

export type Message = StoredMessage & { sources?: Source[]; usage?: TurnUsage };

const LOW_SCORE_THRESHOLD = 0.3;
const SUGGESTED = [
  "What are the main entry points?",
  "How does authentication work?",
  "Summarize the extension folder structure",
];

type StreamPhase = "idle" | "retrieving" | "generating";
type ChatMode = "rag" | "agentic";

type ChatPanelProps = {
  repoId: string | null;
  focusFile?: string;
  onFocusFileChange?: (path: string) => void;
  onHighlightPathsChange?: (paths: Set<string>) => void;
  filesOpen?: boolean;
  onToggleFiles?: () => void;
};

export default function ChatPanel({
  repoId,
  focusFile: focusFileProp = "",
  onFocusFileChange,
  onHighlightPathsChange,
  filesOpen = false,
  onToggleFiles,
}: ChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [internalFocus, setInternalFocus] = useState("");
  const focusFile = onFocusFileChange ? focusFileProp : internalFocus;
  const setFocusFile = onFocusFileChange ?? setInternalFocus;
  const [streaming, setStreaming] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [loading, setLoading] = useState(false);
  const [phase, setPhase] = useState<StreamPhase>("idle");
  const [hideLowConfidence, setHideLowConfidence] = useState(false);
  const [sourcesPanelOpen, setSourcesPanelOpen] = useState(false);
  const [showOptions, setShowOptions] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [chatMode, setChatMode] = useState<ChatMode>("rag");
  const [agentTrace, setAgentTrace] = useState<string[]>([]);
  const [drawer, setDrawer] = useState<{
    title: string;
    content: string;
    start?: number;
    end?: number;
  } | null>(null);
  const [sessionUsage, setSessionUsage] = useState<SessionUsage>({
    prompt_tokens: 0,
    completion_tokens: 0,
    total_tokens: 0,
    estimated_usd: 0,
    turns: 0,
  });
  const abortRef = useRef<AbortController | null>(null);
  const citationRefs = useRef<Record<number, HTMLSpanElement | null>>({});

  useEffect(() => {
    if (repoId) {
      setMessages(loadChatHistory(repoId) as Message[]);
      setSessionUsage(loadSessionUsage(repoId));
    } else {
      setMessages([]);
      setSessionUsage({ prompt_tokens: 0, completion_tokens: 0, total_tokens: 0, estimated_usd: 0, turns: 0 });
    }
  }, [repoId]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDrawer(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!onHighlightPathsChange) return;
    const latest = [...messages].reverse().find((m) => m.role === "assistant" && m.sources?.length);
    const paths = new Set(latest?.sources?.map((s) => s.file_path) ?? []);
    if (sources.length > 0) {
      for (const s of sources) paths.add(s.file_path);
    }
    onHighlightPathsChange(paths);
  }, [messages, sources, onHighlightPathsChange]);

  const openSnippet = useCallback(
    async (s: Source) => {
      if (!repoId) return;
      const { fetchSnippet } = await import("../lib/api");
      const content = await fetchSnippet(repoId, s.file_path, s.start_line, s.end_line);
      setDrawer({
        title: `${s.file_path}:${s.start_line}-${s.end_line}`,
        content,
        start: s.start_line,
        end: s.end_line,
      });
    },
    [repoId]
  );

  const scrollToCitation = (n: number) => {
    citationRefs.current[n]?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };

  const runChat = async (
    question: string,
    opts?: { expandContext?: boolean; focusOverride?: string; modeOverride?: ChatMode }
  ) => {
    if (!repoId || !question.trim()) return;

    const focus = (opts?.focusOverride ?? focusFile).trim();
    const focus_files = focus ? [focus] : undefined;
    const history = messages.slice(-6).map((m) => ({ role: m.role, content: m.content }));

    setLoading(true);
    setStreaming("");
    setSources([]);
    setAgentTrace([]);
    setPhase("retrieving");
    abortRef.current = new AbortController();

    let answer = "";
    let finalSources: Source[] = [];
    let turnUsage: TurnUsage | undefined;

    const body: ChatRequestBody = {
      repo_id: repoId,
      question,
      mode: opts?.modeOverride ?? chatMode,
      focus_files,
      expand_context: opts?.expandContext,
      history,
      tool_debug: (opts?.modeOverride ?? chatMode) === "agentic",
    };

    try {
      for await (const ev of streamSSE(`${API}/chat`, body, abortRef.current.signal)) {
        if (ev.type === "phase") {
          setPhase(ev.phase === "generating" ? "generating" : "retrieving");
          if (chatMode === "agentic" || opts?.modeOverride === "agentic") {
            setAgentTrace((t) => [...t.slice(-8), `Phase: ${String(ev.phase)}`]);
          }
        }
        if (ev.type === "tool_start") {
          setAgentTrace((t) => [...t.slice(-8), `Calling ${String(ev.tool)}`]);
        }
        if (ev.type === "tool_result") {
          setAgentTrace((t) => [
            ...t.slice(-8),
            `${String(ev.tool)} returned ${String(ev.count ?? 0)} result(s)`,
          ]);
        }
        if (ev.type === "sources" && Array.isArray(ev.sources)) {
          finalSources = ev.sources as Source[];
          setSources(finalSources);
          setPhase("generating");
        }
        if (ev.type === "token" && ev.content) {
          answer += String(ev.content);
          setStreaming(answer);
          setPhase("generating");
        }
        if (ev.type === "usage" && ev.usage) {
          turnUsage = ev.usage as TurnUsage;
        }
        if (ev.type === "error") throw new Error(String(ev.message));
      }

      const assistant: Message = {
        role: "assistant",
        content: answer,
        sources: finalSources,
        usage: turnUsage,
      };
      setMessages((m) => {
        const next = [...m, assistant];
        saveChatHistory(repoId, next);
        return next;
      });
      if (turnUsage) {
        const next = mergeTurnIntoSession(sessionUsage, turnUsage);
        setSessionUsage(next);
        saveSessionUsage(repoId, next, turnUsage);
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        setMessages((m) => [...m, { role: "assistant", content: `Error: ${e}` }]);
      }
    } finally {
      setStreaming("");
      setSources([]);
      setPhase("idle");
      setLoading(false);
      abortRef.current = null;
    }
  };

  const send = () => {
    const question = input.trim();
    if (!question) return;
    setInput("");
    setMessages((m) => {
      const next: Message[] = [...m, { role: "user", content: question }];
      if (repoId) saveChatHistory(repoId, next);
      return next;
    });
    runChat(question);
  };

  const stop = () => abortRef.current?.abort();

  const regenerate = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (lastUser) runChat(lastUser.content);
  };

  const getMoreContext = (msg: Message) => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    const q = lastUser?.content || "";
    const topFile = msg.sources?.[0]?.file_path;
    runChat(q, { expandContext: true, focusOverride: topFile || focusFile });
  };

  const agenticRetry = (msg: Message) => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    const q = lastUser?.content || "";
    const topFile = msg.sources?.[0]?.file_path;
    runChat(q, { expandContext: true, focusOverride: topFile || focusFile, modeOverride: "agentic" });
  };

  const exportMarkdown = () => {
    const md = messages
      .map((m) => {
        const head = m.role === "user" ? "## User\n" : "## Assistant\n";
        const cites =
          m.sources?.map((s) => `- [${s.id}] ${s.file_path}:${s.start_line}-${s.end_line}`).join("\n") || "";
        return `${head}${m.content}\n${cites ? `\n### Sources\n${cites}\n` : ""}`;
      })
      .join("\n");
    const blob = new Blob([md], { type: "text/markdown" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `chat-${repoId?.slice(0, 8) || "export"}.md`;
    a.click();
  };

  const filteredSources = (list: Source[]) =>
    hideLowConfidence
      ? list.filter((s) => s.score === undefined || s.score >= LOW_SCORE_THRESHOLD)
      : list;

  if (!repoId) {
    return (
      <section className="panel panel-body text-center text-zinc-500 py-16">
        Index a repository to start chatting.
      </section>
    );
  }

  return (
    <>
      <section className="panel flex flex-col overflow-hidden h-full min-h-[28rem]">
        <div className="flex flex-col flex-1 min-h-0 min-w-0">
          <div className="flex items-center justify-between gap-3 px-5 py-4 shrink-0">
            <h2 className="text-lg font-semibold">Chat</h2>
            <div className="flex items-center gap-2">
              <div className="flex rounded-lg border border-zinc-700/70 p-0.5 text-[10px]">
                {(["rag", "agentic"] as ChatMode[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setChatMode(m)}
                    className={`px-2 py-1 rounded-md capitalize ${
                      chatMode === m
                        ? "bg-indigo-900/60 text-indigo-200"
                        : "text-zinc-500 hover:text-zinc-300"
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
              {repoId && onToggleFiles && (
                <button
                  type="button"
                  onClick={onToggleFiles}
                  className={`lg:hidden text-xs px-2.5 py-1 rounded-lg transition-colors ${
                    filesOpen ? "bg-violet-900/40 text-violet-200" : "text-zinc-500 hover:text-zinc-300"
                  }`}
                >
                  {filesOpen ? "Hide files" : "Files & flows"}
                </button>
              )}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setMenuOpen((o) => !o)}
                  className="text-xs px-2 py-1 rounded-lg text-zinc-500 hover:text-zinc-300"
                  aria-label="More actions"
                >
                  ⋯
                </button>
                {menuOpen && (
                  <>
                    <div className="fixed inset-0 z-10" onClick={() => setMenuOpen(false)} />
                    <div className="absolute right-0 top-full mt-1 z-20 py-1 rounded-lg border border-zinc-700/80 bg-zinc-900 shadow-lg min-w-[10rem]">
                      <button
                        type="button"
                        className="w-full text-left px-3 py-1.5 text-xs text-zinc-400 hover:bg-zinc-800"
                        onClick={() => {
                          setHideLowConfidence((h) => !h);
                          setMenuOpen(false);
                        }}
                      >
                        {hideLowConfidence ? "Show" : "Hide"} low-score sources
                      </button>
                      <button
                        type="button"
                        className="w-full text-left px-3 py-1.5 text-xs text-zinc-400 hover:bg-zinc-800"
                        onClick={() => {
                          exportMarkdown();
                          setMenuOpen(false);
                        }}
                      >
                        Export chat
                      </button>
                      <button
                        type="button"
                        className="w-full text-left px-3 py-1.5 text-xs text-zinc-400 hover:bg-zinc-800"
                        onClick={() => {
                          if (repoId) clearChatHistory(repoId);
                          setMessages([]);
                          setMenuOpen(false);
                        }}
                      >
                        Clear chat
                      </button>
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto space-y-6 px-5 py-5 min-h-0">
            {messages.length === 0 && !loading && (
              <div className="space-y-4">
                <p className="text-sm text-zinc-500">Suggested questions</p>
                <div className="flex flex-wrap gap-3">
                  {SUGGESTED.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setInput(s)}
                      className="text-sm px-4 py-2.5 rounded-xl border border-zinc-700/80 text-zinc-400 hover:border-indigo-500/50 hover:text-zinc-200 transition-colors"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m, i) => (
              <div key={i} className={`space-y-3 ${m.role === "user" ? "text-right" : ""}`}>
                <div
                  className={`inline-block max-w-[85%] rounded-2xl px-5 py-4 text-sm leading-relaxed ${
                    m.role === "user" ? "bg-indigo-600/90" : "bg-zinc-800/70"
                  }`}
                >
                  {m.role === "assistant" ? (
                    <MessageContent content={m.content} onCitationClick={scrollToCitation} />
                  ) : (
                    <p className="whitespace-pre-wrap">{m.content}</p>
                  )}
                </div>
                {m.role === "assistant" && (
                  <div className="flex gap-4 mt-2 flex-wrap">
                    <button
                      type="button"
                      onClick={() => navigator.clipboard.writeText(m.content)}
                      className="text-sm text-zinc-500 hover:text-zinc-300"
                    >
                      Copy
                    </button>
                    <button
                      type="button"
                      onClick={regenerate}
                      className="text-sm text-zinc-500 hover:text-zinc-300"
                    >
                      Regenerate
                    </button>
                    <button
                      type="button"
                      onClick={() => getMoreContext(m)}
                      className="text-sm text-indigo-400 hover:text-indigo-300"
                    >
                      Get more context
                    </button>
                    <button
                      type="button"
                      onClick={() => agenticRetry(m)}
                      className="text-sm text-violet-400 hover:text-violet-300"
                    >
                      Agentic retry
                    </button>
                  </div>
                )}
                {m.usage && <TurnUsageLine usage={m.usage} />}
                {m.sources && m.sources.length > 0 && (
                  <div className="flex flex-wrap gap-2 mt-3 justify-start">
                    {filteredSources(m.sources).map((s) => (
                      <span
                        key={s.id}
                        ref={(el) => {
                          citationRefs.current[s.id] = el;
                        }}
                      >
                        <CitationChip
                          source={s}
                          repoId={repoId}
                          onClick={() => openSnippet(s)}
                          lowScoreThreshold={LOW_SCORE_THRESHOLD}
                        />
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="space-y-4">
                <p className="text-sm text-zinc-500 animate-pulse">
                  {phase === "retrieving" ? "Retrieving code…" : phase === "generating" ? "Generating answer…" : "…"}
                </p>
                {agentTrace.length > 0 && (
                  <details className="text-xs text-zinc-500 rounded-lg border border-zinc-800/60 bg-zinc-950/30 p-3" open>
                    <summary className="cursor-pointer text-zinc-400">Agent activity</summary>
                    <ul className="mt-2 space-y-1 font-mono">
                      {agentTrace.map((line, idx) => (
                        <li key={`${line}-${idx}`}>{line}</li>
                      ))}
                    </ul>
                  </details>
                )}
                {streaming && (
                  <div className="inline-block max-w-[85%] rounded-2xl px-5 py-4 text-sm bg-zinc-800/70 leading-relaxed">
                    <MessageContent content={streaming} onCitationClick={scrollToCitation} />
                  </div>
                )}
                {sources.length > 0 && (
                  <div className="flex flex-wrap gap-2 mt-3">
                    {filteredSources(sources).map((s) => (
                      <CitationChip
                        key={s.id}
                        source={s}
                        repoId={repoId}
                        onClick={() => openSnippet(s)}
                        lowScoreThreshold={LOW_SCORE_THRESHOLD}
                      />
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <SourcesPanel
            sources={sources.length > 0 ? sources : messages.flatMap((m) => m.sources || []).slice(-8)}
            open={sourcesPanelOpen}
            onToggle={() => setSourcesPanelOpen((o) => !o)}
            onOpenSnippet={openSnippet}
            hideLowConfidence={hideLowConfidence}
          />

          <div className="px-5 py-4 space-y-3 shrink-0">
            {repoId && (
              <details
                className="text-xs"
                open={showOptions}
                onToggle={(e) => setShowOptions((e.target as HTMLDetailsElement).open)}
              >
                <summary className="text-zinc-500 cursor-pointer hover:text-zinc-300 list-none">
                  Options {focusFile ? `· focus: ${focusFile.split("/").pop()}` : ""}
                </summary>
                <div className="pt-2">
                  <FileFocusInput repoId={repoId} value={focusFile} onChange={setFocusFile} compact />
                </div>
              </details>
            )}
            <div className="flex gap-3 items-end">
              <textarea
                className="input-field textarea-resize flex-1 min-h-[2.75rem] max-h-40 py-2.5"
                placeholder="Ask about the codebase…"
                value={input}
                rows={3}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    if (!loading) send();
                  }
                }}
              />
              {loading ? (
                <button type="button" onClick={stop} className="btn-secondary bg-red-950/50 hover:bg-red-900/60 shrink-0">
                  Stop
                </button>
              ) : (
                <button type="button" disabled={!input.trim()} onClick={send} className="btn-primary shrink-0">
                  Send
                </button>
              )}
            </div>
          </div>
          <SessionUsageBar session={sessionUsage} />
        </div>
      </section>

      <SnippetDrawer
        open={!!drawer}
        onClose={() => setDrawer(null)}
        title={drawer?.title || ""}
        content={drawer?.content || ""}
        highlightStart={drawer?.start}
        highlightEnd={drawer?.end}
      />
    </>
  );
}
