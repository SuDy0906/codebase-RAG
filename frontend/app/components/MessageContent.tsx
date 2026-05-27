"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";

export default function MessageContent({
  content,
  onCitationClick,
}: {
  content: string;
  onCitationClick?: (n: number) => void;
}) {
  return (
    <div className="prose prose-invert prose-sm max-w-none prose-p:my-1 prose-pre:my-2 prose-code:text-indigo-300">
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        p: ({ children }) => <p className="whitespace-pre-wrap">{renderCitations(children, onCitationClick)}</p>,
        li: ({ children }) => <li>{renderCitations(children, onCitationClick)}</li>,
        code({ className, children, ...props }) {
          const match = /language-(\w+)/.exec(className || "");
          const code = String(children).replace(/\n$/, "");
          if (match) {
            return (
              <SyntaxHighlighter style={oneDark} language={match[1]} PreTag="div" customStyle={{ margin: 0, borderRadius: 8, fontSize: 12 }}>
                {code}
              </SyntaxHighlighter>
            );
          }
          return (
            <code className="bg-zinc-950 px-1 rounded text-xs" {...props}>
              {children}
            </code>
          );
        },
      }}
    >
      {content}
    </ReactMarkdown>
    </div>
  );
}

function renderCitations(node: React.ReactNode, onCitationClick?: (n: number) => void): React.ReactNode {
  if (typeof node === "string") {
    const parts = node.split(/(\[\d+\])/g);
    return parts.map((part, i) => {
      const m = part.match(/^\[(\d+)\]$/);
      if (m && onCitationClick) {
        const n = parseInt(m[1], 10);
        return (
          <button
            key={i}
            type="button"
            onClick={() => onCitationClick(n)}
            className="text-indigo-400 hover:text-indigo-300 underline font-mono text-xs mx-0.5"
          >
            {part}
          </button>
        );
      }
      return part;
    });
  }
  if (Array.isArray(node)) {
    return node.map((child, i) => <span key={i}>{renderCitations(child, onCitationClick)}</span>);
  }
  return node;
}
