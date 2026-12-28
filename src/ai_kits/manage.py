"""Install, remove and look at kits. Nothing here talks to an AI."""

from __future__ import annotations

import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

from .catalog import KITS, Kit

SKILL_FOLDERS = {"claude": Path(".claude/skills"), "codex": Path(".agents/skills")}
KEYS = {"GEMINI_API_KEY": "Google Gemini, has a free tier: https://aistudio.google.com/apikey",
        "OPENAI_API_KEY": "OpenAI: https://platform.openai.com/api-keys",
        "ANTHROPIC_API_KEY": "Claude: https://platform.claude.com"}


def installed(kit: Kit) -> str | None:
    """The installed version, or None."""
    try:
        return importlib.metadata.version(kit.package)
    except importlib.metadata.PackageNotFoundError:
        return None


def check_place() -> None:
    """Stop early, with a way out, where installing would fail or the kit's command would be hidden."""
    parts = Path(sys.prefix).parts
    if "pipx" in parts or ("uv" in parts and "tools" in parts):
        raise ValueError("ai-kits was installed with pipx or uv tool, which hides the kits' commands. "
                         "Install it with pip in a virtual environment instead:\n" + VENV)
    in_venv = sys.prefix != sys.base_prefix
    if not in_venv and Path(sysconfig.get_path("stdlib"), "EXTERNALLY-MANAGED").exists():
        raise ValueError("This Python belongs to your system and does not accept packages. "
                         "Use a virtual environment:\n" + VENV)


VENV = ("  python3 -m venv .venv\n"
        + ("  .venv\\Scripts\\activate\n" if os.name == "nt" else "  source .venv/bin/activate\n")
        + "  pip install ai-kits-by-ali")


def _pip(action: str, options: list[str], packages: list[str]) -> None:
    has_pip = subprocess.run([sys.executable, "-m", "pip", "--version"], capture_output=True).returncode == 0
    if has_pip:
        extra = ["--disable-pip-version-check"] + (["-y"] if action == "uninstall" else [])
        command = [sys.executable, "-m", "pip", action, *extra, *options, *packages]
    elif shutil.which("uv"):
        command = ["uv", "pip", action, "--python", sys.executable, *options, *packages]
    else:
        raise ValueError("This environment has neither pip nor uv, so nothing can be installed in it.")
    done = subprocess.run(command, stdout=sys.stderr)  # pip's own messages must not mix with --json
    if done.returncode:
        raise ValueError(f"The installer could not {action} {', '.join(packages)}. Its message is above.")


def _run_kit(kit: Kit, *args: str) -> dict:
    """Run a kit in its own process, so its packages are never loaded here."""
    code = f"import sys; from {kit.module}.cli import main; sys.exit(main())"
    done = subprocess.run([sys.executable, "-c", code, *args, "--json"], capture_output=True, text=True)
    try:
        out = json.loads(done.stdout)
    except ValueError:
        raise ValueError(f"{kit.title} did not answer: {(done.stderr or done.stdout).strip()[-300:]}") from None
    if isinstance(out, dict) and "error" in out:
        raise ValueError(f"{kit.title}: {out['error']}")
    return out


def add(kits: list[Kit], agents: list[str], project: Path) -> list[dict]:
    check_place()
    missing = [k for k in kits if not installed(k)]
    if missing:
        _pip("install", [], [k.package for k in missing])
        importlib.invalidate_caches()
    out = []
    for k in kits:
        for agent in agents:
            _run_kit(k, "skills", "--for", agent, "--project", str(project))
        out.append({"kit": k.name, "version": installed(k), "new": k in missing, "command": k.command,
                    "skills_for": agents})
    return out


def update(kits: list[Kit]) -> list[dict]:
    check_place()
    kits = [k for k in kits if installed(k)]
    before = {k.name: installed(k) for k in kits}
    if kits:
        _pip("install", ["--upgrade"], [k.package for k in kits])
        importlib.invalidate_caches()
    return [{"kit": k.name, "before": before[k.name], "now": installed(k)} for k in kits]


def _shipped_skill(kit: Kit, skill: str) -> str | None:
    try:
        path = importlib.metadata.distribution(kit.package).locate_file(f"{kit.module}/skills/{skill}/SKILL.md")
        return Path(path).read_text(encoding="utf-8")
    except (importlib.metadata.PackageNotFoundError, OSError):
        return None


def remove(kits: list[Kit], project: Path) -> list[dict]:
    """Uninstall kits and take their skills out of this project. Skills you changed and your data stay."""
    out, paths = [], []
    kits = [k for k in kits if installed(k)]
    for k in kits:
        gone, kept = [], []
        for folder in SKILL_FOLDERS.values():
            for skill in k.skills:
                path = project / folder / skill
                if path.is_symlink() or not (path / "SKILL.md").is_file():
                    continue
                same = (path / "SKILL.md").read_text(encoding="utf-8") == _shipped_skill(k, skill)
                if same and len(list(path.iterdir())) == 1:
                    paths.append(path)
                    gone.append(str(folder / skill))
                else:
                    kept.append(str(folder / skill))
        out.append({"kit": k.name, "skills_removed": gone, "skills_kept": kept,
                    "data_kept": k.home if (project / k.home).is_dir() else None,
                    "packages_kept": k.size.startswith("large")})
    if kits:
        _pip("uninstall", [], [k.package for k in kits])
    for path in paths:  # only after pip worked, so a kit never loses its skills by half
        (path / "SKILL.md").unlink()
        path.rmdir()
    return out


def usage(project: Path) -> list[dict]:
    """Real AI use of all kits in this folder, added up per kit and model."""
    totals: dict[tuple, dict] = {}
    for k in KITS.values():
        path = project / k.home / "usage.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
            try:
                r = json.loads(line)
                row = (int(r["input_tokens"]), int(r["output_tokens"]), r["cost_usd"])
                t = totals.setdefault((k.name, r["model"]), {"kit": k.name, "model": r["model"], "calls": 0,
                                                             "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0})
            except (ValueError, KeyError, TypeError):
                continue  # a damaged line must not hide the rest
            t["calls"] += 1
            t["input_tokens"] += row[0]
            t["output_tokens"] += row[1]
            t["cost_usd"] = None if None in (t["cost_usd"], row[2]) else round(t["cost_usd"] + row[2], 6)
    return list(totals.values())


def keys(project: Path) -> list[dict]:
    """Which keys are set and where. The keys themselves are never returned."""
    in_file = set()
    env = project / ".env"
    for line in env.read_text(encoding="utf-8").splitlines() if env.is_file() else []:
        name, eq, value = line.strip().removeprefix("export ").partition("=")
        if eq and value.strip().strip("\"'"):
            in_file.add(name.strip())
    return [{"key": k, "found": "environment" if os.environ.get(k, "").strip() else ".env" if k in in_file else None}
            for k in KEYS]


def create_env(project: Path) -> list[str]:
    """Make an empty .env that all kits share, and keep it out of git."""
    env = project / ".env"
    if env.exists():
        raise ValueError(".env already exists here. Open it and add your key there.")
    lines = ["# One key file for all kits. Fill in only what you use.",
             "# Never share a key or paste it into a chat.", ""]
    for name, where in KEYS.items():
        lines += [f"# {where}", f"{name}=", ""]
    env.touch(mode=0o600)
    env.write_text("\n".join(lines), encoding="utf-8")
    said = ["Made .env. Open it and fill in one key."]
    ignore = project / ".gitignore"
    text = ignore.read_text(encoding="utf-8") if ignore.is_file() else ""
    if ".env" not in (x.strip() for x in text.splitlines()):
        ignore.write_text(text + ("" if not text or text.endswith("\n") else "\n") + ".env\n", encoding="utf-8")
        said.append("Added .env to .gitignore, so git does not upload it.")
    return said


def add_guide(agents: list[str], project: Path) -> list[str]:
    """The small skill that helps an assistant to pick the right kit."""
    text = (Path(__file__).parent / "skill" / "SKILL.md").read_text(encoding="utf-8")
    out = []
    for agent in agents:
        path = project / SKILL_FOLDERS[agent] / "ai-kits" / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        out.append(str(path.relative_to(project)))
    return out
