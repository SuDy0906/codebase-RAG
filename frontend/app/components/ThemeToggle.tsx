"use client";

import { useEffect, useState } from "react";
import { Theme, applyTheme, loadTheme, saveTheme } from "../lib/theme";

export default function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("dark");

  useEffect(() => {
    const t = loadTheme();
    setTheme(t);
    applyTheme(t);
  }, []);

  const toggle = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    setTheme(next);
    saveTheme(next);
  };

  return (
    <button
      type="button"
      onClick={toggle}
      className="text-sm px-4 py-2.5 rounded-xl border border-zinc-700/80 text-zinc-400 hover:text-zinc-200 hover:border-zinc-600 transition-colors"
      title="Toggle theme"
    >
      {theme === "dark" ? "Light" : "Dark"}
    </button>
  );
}
