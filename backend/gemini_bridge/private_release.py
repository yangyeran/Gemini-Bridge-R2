"""Only the native host talks to gh. Never expose credentials to the page."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

REPO = "yangyeran/Gemini-Bridge-R2"


def latest():
    exe = shutil.which("gh")
    if os.name == "nt":
        installed = Path(os.environ["ProgramFiles"]) / "GitHub CLI" / "gh.exe"
        if installed.is_file():
            exe = str(installed)
    if not exe:
        raise RuntimeError("gh unavailable")
    try:
        result = subprocess.run(
            [exe, "api", "--hostname", "github.com", f"repos/{REPO}/releases/latest",
             "--jq", "{tag_name:.tag_name,published_at:.published_at}"],
            env={**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"},
            cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=7, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        meta = json.loads(result.stdout)
        if isinstance(meta, dict) and re.fullmatch(r"v\d+\.\d+\.\d+", str(meta.get("tag_name", ""))):
            return {"tag_name": meta["tag_name"], "published_at": str(meta.get("published_at", ""))[:32]}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    raise RuntimeError("Private release unavailable")
