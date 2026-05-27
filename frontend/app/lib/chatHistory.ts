export type StoredMessage = {
  role: "user" | "assistant";
  content: string;
  sources?: {
    id: number;
    file_path: string;
    start_line: number;
    end_line: number;
  }[];
  usage?: unknown;
};

const PREFIX = "codebase-rag-chat-history:";

export function chatHistoryKey(repoId: string): string {
  return `${PREFIX}${repoId}`;
}

export function loadChatHistory(repoId: string): StoredMessage[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(chatHistoryKey(repoId));
    if (!raw) return [];
    return JSON.parse(raw) as StoredMessage[];
  } catch {
    return [];
  }
}

export function saveChatHistory(repoId: string, messages: StoredMessage[]): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(chatHistoryKey(repoId), JSON.stringify(messages.slice(-100)));
}

export function clearChatHistory(repoId: string): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(chatHistoryKey(repoId));
}
