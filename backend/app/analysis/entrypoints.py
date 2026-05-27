from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.analysis.frameworks import FrameworkProfile
from app.analysis.inventory import RepoInventory


@dataclass
class EntryPoint:
    kind: str
    file_path: str
    symbol_name: str | None = None
    method: str | None = None
    route: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    trigger_label: str = ""


ROUTER_RE = re.compile(
    r"@(?:\w+\.)?(?:router|app)\.(get|post|put|patch|delete|websocket)\(\s*['\"]([^'\"]+)['\"]",
    re.IGNORECASE,
)
EXPRESS_RE = re.compile(
    r"\b(?:app|router)\.(get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]",
    re.IGNORECASE,
)
FN_RE = re.compile(r"^\s*(?:async\s+def|def|export\s+async\s+function|export\s+function|function)\s+([A-Za-z_][\w]*)", re.MULTILINE)


def _symbol_near(content: str, line: int) -> str | None:
    lines = content.splitlines()
    window = "\n".join(lines[line - 1 : min(len(lines), line + 8)])
    m = FN_RE.search(window)
    if m:
        return m.group(1)
    return None


def _next_route_from_path(path: str) -> tuple[str | None, str | None]:
    parts = path.replace("\\", "/").split("/")
    if "app" not in parts:
        return None, None
    idx = parts.index("app")
    rel = parts[idx + 1 :]
    if not rel:
        return None, None
    filename = rel[-1]
    route_parts = [p for p in rel[:-1] if not p.startswith("(")]
    route = "/" + "/".join(p for p in route_parts if not (p.startswith("[") and p.endswith("]")))
    route = route.rstrip("/") or "/"
    if filename.startswith("page."):
        return "page", route
    if filename.startswith("layout."):
        return "layout", route
    if filename.startswith("route."):
        return "api_route", route
    if filename.startswith("middleware."):
        return "middleware", "/"
    return None, None


def extract_entrypoints(inventory: RepoInventory, profile: FrameworkProfile) -> list[EntryPoint]:
    entries: list[EntryPoint] = []
    for file_path, inv in inventory.files.items():
        content = "\n".join(c.content for c in inv.chunks)
        low = file_path.lower().replace("\\", "/")

        if profile.has("fastapi"):
            for m in ROUTER_RE.finditer(content):
                line = content[: m.start()].count("\n") + 1
                entries.append(
                    EntryPoint(
                        kind="api_route",
                        file_path=file_path,
                        method=m.group(1).upper(),
                        route=m.group(2),
                        symbol_name=_symbol_near(content, line),
                        start_line=line,
                        end_line=line,
                        trigger_label=f"{m.group(1).upper()} {m.group(2)}",
                    )
                )

        if profile.has("express"):
            for m in EXPRESS_RE.finditer(content):
                line = content[: m.start()].count("\n") + 1
                entries.append(
                    EntryPoint(
                        kind="api_route",
                        file_path=file_path,
                        method=m.group(1).upper(),
                        route=m.group(2),
                        symbol_name=_symbol_near(content, line),
                        start_line=line,
                        end_line=line,
                        trigger_label=f"{m.group(1).upper()} {m.group(2)}",
                    )
                )

        next_kind, route = _next_route_from_path(low)
        if next_kind:
            entries.append(
                EntryPoint(
                    kind=next_kind,
                    file_path=file_path,
                    method="GET" if next_kind in {"page", "layout"} else None,
                    route=route,
                    symbol_name=inv.chunks[0].symbol_name if inv.chunks else None,
                    start_line=inv.chunks[0].start_line if inv.chunks else None,
                    end_line=inv.chunks[0].end_line if inv.chunks else None,
                    trigger_label=f"{next_kind} {route}",
                )
            )

        if low.endswith("manifest.json"):
            try:
                manifest = json.loads(content)
            except json.JSONDecodeError:
                manifest = {}
            entries.append(EntryPoint(kind="extension_manifest", file_path=file_path, trigger_label="extension manifest"))
            for key in ("background", "content_scripts", "side_panel"):
                if key in manifest:
                    entries.append(EntryPoint(kind="extension_event", file_path=file_path, symbol_name=key, trigger_label=key))

        if low.endswith(("main.py", "cli.py", "index.ts", "index.js", "server.js")):
            entries.append(
                EntryPoint(
                    kind="script",
                    file_path=file_path,
                    symbol_name=inv.chunks[0].symbol_name if inv.chunks else None,
                    start_line=inv.chunks[0].start_line if inv.chunks else None,
                    end_line=inv.chunks[0].end_line if inv.chunks else None,
                    trigger_label=f"script {file_path.split('/')[-1]}",
                )
            )

    # Keep deterministic and avoid duplicate route entries from chunk repetition.
    unique: dict[tuple[str, str, str | None, str | None], EntryPoint] = {}
    for e in entries:
        unique.setdefault((e.kind, e.file_path, e.method, e.route), e)
    return sorted(unique.values(), key=lambda e: (e.kind, e.file_path, e.route or ""))
