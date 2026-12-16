"""Compare the default directory search with the targeted, bounded stream mode."""
import json
import os
import tempfile
import time
import tracemalloc
from pathlib import Path
from unittest.mock import patch

from gemini_bridge.project_registry import Projects
from gemini_bridge.project_tree import search


def run():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        state, folder = root / "state", root / "demo"
        state.mkdir()
        folder.mkdir()
        config = state / "projects.json"
        config.write_text(json.dumps({"default": "demo", "projects": {
            "demo": {"root": str(folder), "tasks": {}, "instructions": []}}}))
        with patch.object(Path, "home", return_value=root / "home"), patch.dict(os.environ, {
            "LOCALAPPDATA": str(root / "local"), "APPDATA": str(root / "roaming"),
        }):
            projects = Projects(config, root, state)
            source = folder / "large.log"
            with source.open("wb") as f:
                for _ in range(64):
                    f.write(b"abc\n" * 262144)
                f.write("中文 NeedLe".encode())
            for mode, under in (("text", "."), ("stream", source.name)):
                tracemalloc.start()
                then = time.perf_counter()
                try:
                    result = search(projects, None, None, mode, "needle", under, "*", False, False, 0, 10)
                    msg = f"hits={len(result['matches'])} skipped={result['files_skipped_so_far']}"
                    if result["matches"]:
                        msg += f" first_byte={result['matches'][0]['byte_offset']}"
                except ValueError as exc:
                    msg = str(exc)
                ms = (time.perf_counter() - then) * 1000
                peak = tracemalloc.get_traced_memory()[1] / 2**20
                tracemalloc.stop()
                print(mode, msg, f"ms={ms:.2f} peak_MiB={peak:.2f}")


if __name__ == "__main__":
    run()
