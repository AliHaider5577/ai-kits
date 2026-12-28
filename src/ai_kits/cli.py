"""The ai-kits command."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from . import __version__, manage
from .catalog import KITS, Kit, find

HERE = Path(".")


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="short machine-readable output")
    p = argparse.ArgumentParser(prog="ai-kits", description="Choose, install and manage AI Kits by Ali.",
                                epilog="Start with: ai-kits list")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list", parents=[common], help="show all kits and what is installed")
    s = sub.add_parser("info", parents=[common], help="what one kit does, needs and how accurate it is")
    s.add_argument("kit")
    s = sub.add_parser("add", parents=[common], help="install the kits you choose")
    s.add_argument("kits", nargs="*", metavar="KIT", help=f"{', '.join(KITS)}. Without a name you get a menu")
    _agent(s, "also add the kit's skills to your AI assistant, in this folder")
    s = sub.add_parser("remove", parents=[common], help="uninstall kits; your data stays")
    s.add_argument("kits", nargs="+", metavar="KIT")
    s = sub.add_parser("update", parents=[common], help="get the newest version of installed kits")
    s.add_argument("kits", nargs="*", metavar="KIT", help="default: all installed kits")
    s = sub.add_parser("guide", parents=[common], help="add a small skill that lets your assistant pick the right kit")
    _agent(s, "which assistant", required=True)
    s = sub.add_parser("keys", parents=[common], help="show which AI keys are set, never the keys themselves")
    s.add_argument("--create", action="store_true", help="make an empty .env file that all kits share")
    sub.add_parser("usage", parents=[common], help="tokens and money used by all kits in this folder")
    return p


def _agent(s: argparse.ArgumentParser, text: str, required: bool = False) -> None:
    s.add_argument("--for", dest="agent", choices=["claude", "codex", "all"] + ([] if required else ["none"]),
                   required=required, help=text)


def _agents(choice: str | None) -> list[str]:
    if choice in (None, "none"):
        return []
    return ["claude", "codex"] if choice == "all" else [choice]


def _ask(question: str) -> str:
    print(question, end=" ", file=sys.stderr, flush=True)
    return input().strip().lower()


def _menu() -> list[Kit]:
    kits = list(KITS.values())
    for i, k in enumerate(kits, 1):
        have = " (installed)" if manage.installed(k) else ""
        print(f"  {i}  {k.title}: {k.does}. Download: {k.size}{have}", file=sys.stderr)
    answer = _ask("Which kits? Numbers with commas, or Enter to stop:").replace(",", " ").split()
    chosen = []
    for a in answer:
        if a.isdigit() and not 1 <= int(a) <= len(kits):
            raise ValueError(f"There is no number {a}.")
        chosen.append(kits[int(a) - 1] if a.isdigit() else find(a))
    return list(dict.fromkeys(chosen))


def _money(dollars: float | None) -> str:
    return "cost unknown" if dollars is None else f"${dollars:.4f}"


def _run(a: argparse.Namespace) -> tuple[object, list[str]]:
    if a.command == "list":
        r = [{"kit": k.name, "does": k.does, "installed": manage.installed(k), "download": k.size}
             for k in KITS.values()]
        text = [f"{x['kit']:<11} {x['does']:<39} {'version ' + x['installed'] if x['installed'] else 'not installed'}"
                for x in r]
        return r, text + ["", "Install one:  ai-kits add solar", "Learn more:   ai-kits info solar"]

    if a.command == "info":
        k = find(a.kit)
        r = {"kit": k.name, "does": k.does, "needs": k.needs, "accuracy": k.result, "download": k.size,
             "installed": manage.installed(k), "command": k.command, "page": k.page, "code": k.code}
        return r, [k.title, f"  Does:      {k.does}", f"  Needs:     {k.needs}", f"  Accuracy:  {k.result}",
                   f"  Download:  {k.size}", f"  Installed: {r['installed'] or 'no'}", f"  Read more: {k.page}"]

    if a.command == "add":
        person = sys.stdin.isatty() and not a.json
        if not a.kits and not person:
            raise ValueError(f"Name at least one kit: {', '.join(KITS)}")
        kits = list(dict.fromkeys(find(x) for x in a.kits)) if a.kits else _menu()
        if not kits:
            return [], ["Nothing installed."]
        manage.check_place()
        for k in kits:
            if k.size.startswith("large") and not manage.installed(k):
                print(f"{k.title}: this download is {k.size}. It can take some minutes.", file=sys.stderr)
        agent = a.agent
        if agent is None and person:
            agent = {"1": "claude", "2": "codex", "3": "all"}.get(_ask(
                "Add the skills to an AI assistant in this folder? 1 Claude Code, 2 Codex, 3 both, Enter for none:"))
        r = manage.add(kits, _agents(agent), HERE)
        text = []
        for x in r:
            how = "installed" if x["new"] else "was already installed"
            text.append(f"{KITS[x['kit']].title} {x['version']}: {how}")
            if x["skills_for"]:
                text.append("  Skills added. Restart your AI assistant so it finds them.")
            text.append(f"  Next: {x['command']} --help")
        if not all(shutil.which(x["command"]) for x in r):
            text.append("The commands are not on your path yet. Activate your virtual environment first.")
        return r, text

    if a.command == "remove":
        kits = [find(x) for x in a.kits]
        r = manage.remove(list(dict.fromkeys(kits)), HERE)
        text = []
        for x in r:
            text.append(f"Removed {KITS[x['kit']].title}.")
            if x["skills_kept"]:
                text.append(f"  Kept, because you changed them: {', '.join(x['skills_kept'])}")
            if x["data_kept"]:
                text.append(f"  Your data is still in {x['data_kept']}.")
            if x["packages_kept"]:
                text.append("  PyTorch is still there and takes a lot of space. To free it: delete the virtual "
                            "environment, or run pip uninstall torch torchvision if nothing else needs it.")
        return r, text or ["None of these kits is installed."]

    if a.command == "update":
        r = manage.update([find(x) for x in a.kits] or list(KITS.values()))
        text = [f"{KITS[x['kit']].title}: {x['before']} to {x['now']}" if x["before"] != x["now"]
                else f"{KITS[x['kit']].title}: {x['now']} is the newest" for x in r]
        return r, text or ["No kit is installed yet. See: ai-kits list"]

    if a.command == "guide":
        r = manage.add_guide(_agents(a.agent), HERE)
        return {"added": r}, [f"Added {x}" for x in r] + ["Restart your AI assistant so it finds it."]

    if a.command == "keys":
        if a.create:
            said = manage.create_env(HERE)
            return {"created": ".env"}, said
        r = manage.keys(HERE)
        text = [f"{x['key']:<18} {'found in ' + x['found'] if x['found'] else 'not set'}" for x in r]
        return r, text + ["A key is only needed for the explain commands. Make a key file: ai-kits keys --create"]

    r = manage.usage(HERE)
    text = [f"{x['kit']:<11} {x['model']}: {x['calls']} calls, {x['input_tokens']:,} tokens in, "
            f"{x['output_tokens']:,} out, {_money(x['cost_usd'])}" for x in r]
    if len(r) > 1:
        costs = [x["cost_usd"] for x in r]
        text.append(f"Together: {_money(None if None in costs else sum(costs))}")
    return r, text or ["No AI use in this folder yet."]


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    try:
        r, text = _run(a)
    except (ValueError, OSError) as e:
        print(json.dumps({"error": str(e)}) if a.json else f"Error: {e}", file=sys.stdout if a.json else sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        return 130
    print(json.dumps(r, separators=(",", ":"), ensure_ascii=False) if a.json else "\n".join(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
