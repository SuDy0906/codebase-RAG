from __future__ import annotations

from dataclasses import dataclass, field

from app.analysis.inventory import RepoInventory


@dataclass
class FrameworkProfile:
    frameworks: set[str] = field(default_factory=set)

    def has(self, name: str) -> bool:
        return name in self.frameworks


def detect_frameworks(inventory: RepoInventory) -> FrameworkProfile:
    files = inventory.all_files
    low = [f.lower() for f in files]
    frameworks: set[str] = set()
    if any(f.startswith("app/") and f.endswith(("page.tsx", "layout.tsx", "route.ts", "route.js")) for f in low):
        frameworks.add("nextjs")
    if any("fastapi" in (c.content.lower()) or "@router." in c.content for c in inventory.all_chunks):
        frameworks.add("fastapi")
    if any("express(" in c.content or "express.router" in c.content.lower() for c in inventory.all_chunks):
        frameworks.add("express")
    if any(f.endswith("manifest.json") for f in low):
        frameworks.add("browser_extension")
    if any(f.endswith(("main.py", "cli.py", "index.ts", "index.js", "server.js")) for f in low):
        frameworks.add("cli_or_script")
    if not frameworks:
        frameworks.add("generic_library")
    return FrameworkProfile(frameworks=frameworks)
