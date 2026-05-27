"use client";

type Props = {
  open: boolean;
  onClose: () => void;
  title: string;
  content: string;
  highlightStart?: number;
  highlightEnd?: number;
};

export default function SnippetDrawer({
  open,
  onClose,
  title,
  content,
  highlightStart,
  highlightEnd,
}: Props) {
  if (!open) return null;

  const lines = content.split("\n");
  const start = highlightStart ?? 1;
  const end = highlightEnd ?? lines.length;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-black/60" onClick={onClose} />
      <aside className="relative w-full max-w-xl bg-zinc-900 border-l border-zinc-700 p-4 overflow-auto">
        <div className="flex justify-between items-center mb-3">
          <h3 className="font-mono text-sm text-indigo-300">{title}</h3>
          <button type="button" onClick={onClose} className="text-zinc-400 hover:text-white">
            Close
          </button>
        </div>
        <pre className="text-xs font-mono whitespace-pre">
          {lines.map((line, i) => {
            const lineNo = start + i;
            const inRange = lineNo >= start && lineNo <= end;
            return (
              <div
                key={i}
                className={inRange ? "bg-indigo-950/80 -mx-2 px-2" : ""}
              >
                <span className="inline-block w-10 text-zinc-600 select-none text-right mr-2">
                  {lineNo}
                </span>
                <span className="text-zinc-200">{line || " "}</span>
              </div>
            );
          })}
        </pre>
      </aside>
    </div>
  );
}
