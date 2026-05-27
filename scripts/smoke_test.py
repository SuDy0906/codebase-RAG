"""Smoke test: ingest fixtures + chat. Requires running backend + API keys."""
import json
import sys
from pathlib import Path

import httpx

API = "http://localhost:8000"


def main():
    source = str(Path(__file__).resolve().parents[1] / "backend" / "tests" / "fixtures")
    with httpx.Client(timeout=600.0) as client:
        repo_id = None
        with client.stream("POST", f"{API}/ingest", json={"source": source}) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line.startswith("data: "):
                    continue
                ev = json.loads(line[6:])
                print(ev.get("stage"), ev.get("message", "")[:50])
                if ev.get("stage") == "done":
                    repo_id = ev.get("repo_id")
                if ev.get("stage") == "error":
                    sys.exit(1)
        if not repo_id:
            sys.exit("missing repo_id")

        status = client.get(f"{API}/index/{repo_id}/status").json()
        assert status.get("repo_root"), "metadata.repo_root missing"
        print("repo_root", status.get("repo_root"))

        got_sources = False
        got_usage = False
        with client.stream(
            "POST",
            f"{API}/chat",
            json={"repo_id": repo_id, "question": "What does greet do?"},
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line.startswith("data: "):
                    continue
                ev = json.loads(line[6:])
                if ev.get("type") == "sources":
                    got_sources = True
                    print("sources", len(ev.get("sources", [])))
                if ev.get("type") == "usage":
                    got_usage = True
                    u = ev.get("usage", {})
                    print("usage", u.get("prompt_tokens"), u.get("completion_tokens"))
        if not got_sources:
            print("WARN: no sources")
        if not got_usage:
            sys.exit("missing usage SSE event")
        print("Smoke OK")


if __name__ == "__main__":
    main()
