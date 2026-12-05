"""Where generated code lands and gets tested.

Generated code is untrusted. This module:
- refuses paths that escape the workspace, absolute paths, odd file types, oversized files;
- runs tests in a subprocess with a timeout and a stripped environment, so the
  generated code never sees ANTHROPIC_API_KEY or other secrets.
It is NOT a full sandbox: run the factory in a container or GitHub Actions
for anything beyond trusted experiments.
"""
from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .config import FactoryConfig


class UnsafeFileError(ValueError):
    pass


@dataclass
class TestResult:
    passed: bool
    exit_code: int
    output: str  # tail of combined stdout/stderr


class Workspace:
    def __init__(self, root: Path, config: FactoryConfig):
        self.root = root.resolve()
        self.config = config
        self.root.mkdir(parents=True, exist_ok=True)

    def safe_path(self, rel: str) -> Path:
        p = PurePosixPath(rel.replace("\\", "/"))
        if p.is_absolute() or not p.parts or any(part in ("..", "") for part in p.parts):
            raise UnsafeFileError(f"Refused path: {rel!r}")
        if p.suffix not in self.config.allowed_suffixes:
            raise UnsafeFileError(f"Refused file type: {rel!r}")
        target = (self.root / Path(*p.parts)).resolve()
        if self.root not in target.parents:
            raise UnsafeFileError(f"Refused path outside workspace: {rel!r}")
        return target

    def write_files(self, files) -> list[str]:
        """Validate ALL files first, then write. Nothing is written if any file is unsafe."""
        if len(files) > self.config.max_files:
            raise UnsafeFileError(f"Too many files ({len(files)} > {self.config.max_files}).")
        planned = []
        for f in files:
            if len(f.content.encode()) > self.config.max_file_bytes:
                raise UnsafeFileError(f"File too large: {f.path!r}")
            planned.append((self.safe_path(f.path), f.content))
        for target, content in planned:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        return [f.path for f in files]

    def snapshot(self, max_chars: int = 150_000) -> str:
        """All text files, concatenated, for the Fix and Review stations."""
        parts, total = [], 0
        for p in sorted(self.root.rglob("*")):
            if p.is_file() and p.suffix in self.config.allowed_suffixes and "__pycache__" not in p.parts:
                rel = p.relative_to(self.root).as_posix()
                block = f"=== {rel} ===\n{p.read_text(encoding='utf-8', errors='replace')}\n"
                if total + len(block) > max_chars:
                    parts.append(f"=== [truncated: more files not shown] ===\n")
                    break
                parts.append(block)
                total += len(block)
        return "".join(parts)

    def run_tests(self) -> TestResult:
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.root),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(self.root),
        }
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header"]
        try:
            proc = subprocess.run(cmd, cwd=self.root, env=env, capture_output=True, text=True, timeout=self.config.test_timeout_s)
        except subprocess.TimeoutExpired:
            return TestResult(False, -1, f"Tests timed out after {self.config.test_timeout_s}s.")
        out = (proc.stdout + proc.stderr)[-8_000:]
        if proc.returncode == 5:
            return TestResult(False, 5, "No tests were collected. The build must include tests.\n" + out)
        return TestResult(proc.returncode == 0, proc.returncode, out)
