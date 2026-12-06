"""Read-only, sandboxed access to the repository checkout.

The agent can list, search and read files to point at likely code locations. Paths
are resolved and must stay inside the repository root, so an issue saying "read
../../.ssh/id_rsa" gets an error, not a file.
"""

from __future__ import annotations

import re
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}
TEXT_SUFFIXES = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".java",
    ".go",
    ".rb",
    ".rs",
    ".cs",
    ".php",
    ".md",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".html",
    ".css",
    ".sql",
    ".sh",
    ".txt",
}
SECRET_NAMES = re.compile(r"(^\.env|secret|credential|\.pem$|\.key$|id_rsa)", re.I)


class RepoAccessError(ValueError):
    pass


class RepoBrowser:
    def __init__(self, root: Path, max_file_bytes: int = 200_000):
        self.root = root.resolve()
        self.max_file_bytes = max_file_bytes

    def _resolve(self, rel: str) -> Path:
        path = (self.root / rel).resolve()
        if path != self.root and self.root not in path.parents:
            raise RepoAccessError(f"Path {rel!r} is outside the repository.")
        if SECRET_NAMES.search(path.name):
            raise RepoAccessError(f"Refusing to read {rel!r}: it may contain secrets.")
        return path

    def _files(self) -> list[Path]:
        out = []
        for p in self.root.rglob("*"):
            if any(part in SKIP_DIRS for part in p.relative_to(self.root).parts):
                continue
            if p.is_file() and p.suffix in TEXT_SUFFIXES and not SECRET_NAMES.search(p.name):
                out.append(p)
        return sorted(out)

    def list_files(self, prefix: str = "", limit: int = 200) -> list[str]:
        rels = [p.relative_to(self.root).as_posix() for p in self._files()]
        return [r for r in rels if r.startswith(prefix)][:limit]

    def search(self, pattern: str, limit: int = 30) -> list[dict]:
        """Case-insensitive literal search across text files."""
        if len(pattern) < 3:
            raise RepoAccessError("Search pattern must be at least 3 characters.")
        needle = pattern.lower()
        hits: list[dict] = []
        for p in self._files():
            try:
                lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            for n, line in enumerate(lines, 1):
                if needle in line.lower():
                    rel = p.relative_to(self.root).as_posix()
                    hits.append({"path": rel, "line": n, "text": line.strip()[:200]})
                    if len(hits) >= limit:
                        return hits
        return hits

    def read_file(self, rel: str, start: int = 1, end: int | None = None) -> dict:
        path = self._resolve(rel)
        if not path.is_file():
            raise RepoAccessError(f"No such file {rel!r}.")
        if path.stat().st_size > self.max_file_bytes:
            raise RepoAccessError(f"{rel!r} is too large to read.")
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        start = max(1, start)
        end = min(len(lines), end or start + 199)
        numbered = "\n".join(f"{n:>5}  {lines[n - 1]}" for n in range(start, end + 1))
        return {
            "path": rel,
            "start": start,
            "end": end,
            "total_lines": len(lines),
            "content": numbered,
        }
