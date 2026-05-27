"use client";

import { useEffect, useState } from "react";
import { fetchIndexFiles } from "../lib/api";

export default function FileFocusInput({
  repoId,
  value,
  onChange,
  compact = false,
}: {
  repoId: string;
  value: string;
  onChange: (path: string) => void;
  compact?: boolean;
}) {
  const [files, setFiles] = useState<string[]>([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    fetchIndexFiles(repoId).then(setFiles);
  }, [repoId]);

  const filtered = value
    ? files.filter((f) => f.toLowerCase().includes(value.toLowerCase())).slice(0, 12)
    : files.slice(0, 12);

  return (
    <div className="relative space-y-1.5">
      {!compact && <label className="text-sm text-zinc-500">Focus file (optional)</label>}
      <input
        className={`input-field font-mono text-sm ${compact ? "py-2" : ""}`}
        placeholder="e.g. extension/inject.js"
        value={value}
        onChange={(e) => {
          onChange(e.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
      />
      {open && filtered.length > 0 && (
        <ul className="absolute z-20 mt-1 w-full max-h-40 overflow-auto rounded-lg border border-zinc-700 bg-zinc-900 shadow-lg">
          {filtered.map((f) => (
            <li key={f}>
              <button
                type="button"
                className="w-full text-left px-2 py-1 text-xs font-mono hover:bg-zinc-800 truncate"
                onMouseDown={() => {
                  onChange(f);
                  setOpen(false);
                }}
              >
                {f}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
