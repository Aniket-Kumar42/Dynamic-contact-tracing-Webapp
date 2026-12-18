"""Bridge between Python services and the compiled C++ graph engine."""

import json
import os
import platform
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional


class CppGraphEngine:
    """Resolves/builds the C++ graph binary and executes commands over JSON stdin/stdout."""

    def __init__(self, cpp_dir: Optional[Path] = None, build_on_missing: bool = True) -> None:
        self.cpp_dir = cpp_dir or (Path(__file__).resolve().parent.parent / "cpp")
        self.build_on_missing = build_on_missing
        self.exec_path = self._resolve_executable()

    def _resolve_executable(self) -> Path:
        system = platform.system().lower()
        machine = platform.machine().lower()

        if machine in ("amd64", "x86_64", "x64"):
            arch = "x86_64"
        elif machine in ("arm64", "aarch64"):
            arch = "arm64"
        else:
            arch = machine

        if system == "windows":
            candidates = [f"graph_logic_windows_{arch}.exe", "graph_logic.exe"]
        elif system == "darwin":
            candidates = [f"graph_logic_darwin_{arch}", "graph_logic"]
        elif system == "linux":
            candidates = [f"graph_logic_linux_{arch}", "graph_logic"]
        else:
            candidates = [f"graph_logic_{system}_{arch}", "graph_logic"]

        for name in candidates:
            path = self.cpp_dir / name
            if path.exists():
                return path

        target = self.cpp_dir / candidates[-1]
        source = self.cpp_dir / "graph_logic.cpp"
        if self.build_on_missing and source.exists():
            subprocess.run(
                ["g++", "-std=c++17", "-O2", "-o", str(target), str(source)],
                check=True,
            )
            if system != "windows":
                os.chmod(target, 0o755)
        return target

    def run(self, payload: Dict[str, Any], timeout: int = 10) -> Dict[str, Any]:
        """Execute a graph command in the C++ binary and return its parsed JSON response."""
        if not self.exec_path.exists():
            return {
                "status": "error",
                "msg": f"C++ graph executable not found at {self.exec_path}",
            }

        try:
            proc = subprocess.run(
                [str(self.exec_path)],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                timeout=timeout,
            )
            if proc.returncode != 0:
                err_msg = proc.stderr.strip() or f"Exit code {proc.returncode}"
                return {"status": "error", "msg": f"C++ execution failed: {err_msg}"}

            output = proc.stdout.strip()
            if not output:
                return {"status": "error", "msg": "Empty output from C++ graph engine"}
            return json.loads(output)
        except subprocess.TimeoutExpired:
            return {"status": "error", "msg": "C++ graph computation timed out"}
        except Exception as exc:
            return {"status": "error", "msg": f"C++ execution error: {exc}"}
