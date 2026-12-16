"""Offline, synthetic read benchmark. Run with PYTHONPATH=backend from the repo root."""
import gc
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

from gemini_bridge.project_edit import lines_at


def run():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "fixture.txt"
        for name, chunk, repeats, start in (
            ("8MiB-short-first", b"abc\n" * 16384, 128, 1),
            ("8MiB-short-deep", b"abc\n" * 16384, 128, 2000000),
            ("64MiB-first", b"abc\n" * 16384, 1024, 1),
            ("64MiB-one-line", b"x" * 65536, 1024, 1),
        ):
            with path.open("wb") as f:
                for _ in range(repeats):
                    f.write(chunk)
            def sample():
                try:
                    result = lines_at(path, start, 100)
                except ValueError as exc:
                    return str(exc)
                if name == "64MiB-one-line":
                    assert result["partial_line"] and result["text"] == "x" * 16384
                    return f'partial line, next_offset={result["next_offset"]}'
                assert result["text"] == "abc\n" * 100
                return f'100 lines, next_line={result["next_line"]}'
            times = []
            for _ in range(5):
                gc.collect()
                then = time.perf_counter()
                outcome = sample()
                times.append(round((time.perf_counter() - then) * 1000, 2))
            tracemalloc.start()
            assert sample() == outcome
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            print(name, "ms=", times, "median=", statistics.median(times),
                  "peak_MiB=", round(peak / 2**20, 3), outcome, flush=True)


if __name__ == "__main__":
    run()
