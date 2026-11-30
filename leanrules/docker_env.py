"""Run commands inside a fresh Docker container (one container per task run).

Uses the docker CLI through subprocess, so it works the same on Windows, macOS and Linux.
All output is decoded as UTF-8 explicitly: on Windows the default would be cp1252, which breaks on "₹".
"""
from __future__ import annotations

import subprocess
import uuid

LABEL = "leanrules=1"


class Container:
    def __init__(self, image: str, name: str | None = None):
        self.image = image
        self.name = name or f"leanrules_{uuid.uuid4().hex[:10]}"
        self.started = False

    def start(self) -> None:
        # --network none: no internet (the agent cannot pip install or leak data).
        subprocess.run(["docker", "run", "-d", "--rm", "--name", self.name, "--label", LABEL,
                        "--network", "none", "--memory", "1g", "--cpus", "1", self.image,
                        "sleep", "infinity"], check=True, capture_output=True)
        self.started = True

    def exec(self, command: str, timeout: int = 120, stdin: bytes | None = None,
             workdir: str = "/repo") -> tuple[int, str]:
        """Run a shell command; return (exit_code, combined stdout+stderr)."""
        args = ["docker", "exec"]
        if stdin is not None:
            args.append("-i")
        args += ["-w", workdir, self.name, "timeout", str(timeout), "sh", "-c", command]
        try:
            proc = subprocess.run(args, input=stdin, capture_output=True, timeout=timeout + 15)
        except subprocess.TimeoutExpired:
            return 124, f"(command timed out after {timeout}s)"
        out = proc.stdout.decode("utf-8", errors="replace") + proc.stderr.decode("utf-8", errors="replace")
        if proc.returncode == 124:
            out += f"\n(command timed out after {timeout}s)"
        return proc.returncode, out

    def write_file(self, path: str, content: str) -> None:
        code, out = self.exec(f'mkdir -p "$(dirname "{path}")" && cat > "{path}"',
                              stdin=content.encode("utf-8"))
        if code != 0:
            raise OSError(f"could not write {path}: {out}")

    def read_file(self, path: str) -> str:
        code, out = self.exec(f'cat "{path}"')
        if code != 0:
            raise FileNotFoundError(out.strip() or path)
        return out

    def copy_in(self, host_path: str, container_path: str) -> None:
        subprocess.run(["docker", "cp", str(host_path), f"{self.name}:{container_path}"],
                       check=True, capture_output=True)

    def stop(self) -> None:
        if self.started:
            subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)
            self.started = False

    def __enter__(self) -> "Container":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()


def cleanup_stale_containers() -> int:
    """Remove containers left behind by a crashed or interrupted run (only ours, by label)."""
    proc = subprocess.run(["docker", "ps", "-aq", "--filter", f"label={LABEL}"],
                          capture_output=True, text=True)
    ids = proc.stdout.split()
    if ids:
        subprocess.run(["docker", "rm", "-f", *ids], capture_output=True)
    return len(ids)
