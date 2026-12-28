import json
import re
import subprocess
from pathlib import Path

import pytest

from ai_kits import cli, manage
from ai_kits.catalog import KITS, find


@pytest.fixture
def here(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for k in manage.KEYS:
        monkeypatch.delenv(k, raising=False)
    return tmp_path


@pytest.fixture
def fake(here, monkeypatch):
    """Kits that install in memory, so no test needs the internet."""
    have, calls = {}, []
    monkeypatch.setattr(manage, "installed", lambda k: have.get(k.name))
    monkeypatch.setattr(manage, "check_place", lambda: None)

    def pip(action, options, packages):
        calls.append((action, options, packages))
        for p in packages:
            name = p.removesuffix("-ai-kit")
            have.pop(name, None) if action == "uninstall" else have.__setitem__(name, "1.1" if options else "1.0")

    def run(kit, *args):
        root = here / manage.SKILL_FOLDERS[args[2]]
        for s in kit.skills:
            (root / s).mkdir(parents=True, exist_ok=True)
            (root / s / "SKILL.md").write_text("shipped")
        return {}

    monkeypatch.setattr(manage, "_pip", pip)
    monkeypatch.setattr(manage, "_run_kit", run)
    monkeypatch.setattr(manage, "_shipped_skill", lambda k, s: "shipped")
    return have, calls


def run(capsys, *args):
    code = cli.main([*args, "--json"])
    return code, json.loads(capsys.readouterr().out)


def test_names():
    assert {find(x).name for x in ("solar", "Solar", "solar-kit", "solar-ai-kit")} == {"solar"}
    for bad in ("weather", "", "--upgrade", "solar; rm", "../solar"):
        with pytest.raises(ValueError):
            find(bad)


def test_list_and_info(capsys, fake):
    code, r = run(capsys, "list")
    assert code == 0 and [x["kit"] for x in r] == list(KITS) and not any(x["installed"] for x in r)
    code, r = run(capsys, "info", "energy")
    assert r["command"] == "energy-kit" and "802" in r["accuracy"]
    assert cli.main(["list"]) == 0 and "not installed" in capsys.readouterr().out


def test_add_installs_only_what_was_asked(capsys, fake, here):
    have, calls = fake
    code, r = run(capsys, "add", "solar", "solar-kit", "--for", "claude")
    assert code == 0 and have == {"solar": "1.0"} and calls == [("install", [], ["solar-ai-kit"])]
    assert r[0]["new"] and (here / ".claude/skills/solar-check/SKILL.md").exists() and not (here / ".agents").exists()
    code, r = run(capsys, "add", "solar")
    assert not r[0]["new"] and len(calls) == 1  # not installed twice


def test_unknown_kit_installs_nothing(capsys, fake):
    code, r = run(capsys, "add", "solar", "weather")
    assert code == 2 and "weather" in r["error"] and fake[1] == []
    code, r = run(capsys, "add")
    assert code == 2 and fake[1] == []


def test_menu(monkeypatch, capsys, fake, here):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    answers = iter(["2, 3", "1"])
    monkeypatch.setattr("builtins.input", lambda: next(answers))
    assert cli.main(["add"]) == 0
    assert set(fake[0]) == {"energy", "solar"} and (here / ".claude/skills/energy-check").is_dir()
    for wrong in ("9", "0"):
        monkeypatch.setattr("builtins.input", lambda w=wrong: w)
        assert cli.main(["add"]) == 2
    monkeypatch.setattr("builtins.input", lambda: "")
    assert cli.main(["add"]) == 0 and len(fake[1]) == 1


def test_remove_keeps_changed_skills_and_data(capsys, fake, here):
    run(capsys, "add", "solar", "--for", "all")
    (here / ".claude/skills/solar-check/SKILL.md").write_text("mine")
    (here / ".agents/skills/solar-check/notes.md").write_text("mine too")
    (here / ".claude/skills/other").mkdir()
    (here / ".solar-kit").mkdir()
    code, r = run(capsys, "remove", "solar")
    assert code == 0 and fake[0] == {} and len(r[0]["skills_kept"]) == 2 and r[0]["data_kept"] == ".solar-kit"
    assert (here / ".claude/skills/solar-check/SKILL.md").read_text() == "mine"
    assert not (here / ".claude/skills/solar-explain").exists() and (here / ".claude/skills/other").is_dir()
    assert (here / ".solar-kit").is_dir()


def test_failed_uninstall_keeps_the_skills(capsys, fake, here, monkeypatch):
    run(capsys, "add", "solar", "--for", "claude")
    monkeypatch.setattr(manage, "_pip", lambda *a: (_ for _ in ()).throw(ValueError("no")))
    code, _ = run(capsys, "remove", "solar")
    assert code == 2 and (here / ".claude/skills/solar-check/SKILL.md").exists()


def test_update_only_touches_installed_kits(capsys, fake):
    run(capsys, "add", "energy")
    code, r = run(capsys, "update")
    assert r == [{"kit": "energy", "before": "1.0", "now": "1.1"}]
    assert fake[1][-1] == ("install", ["--upgrade"], ["energy-ai-kit"])


def test_usage_adds_up_all_kits(capsys, here):
    row = {"model": "m", "input_tokens": 600, "output_tokens": 122, "cost_usd": 0.0003}
    for k, n in (("solar", 2), ("energy", 1)):
        (here / f".{k}-kit").mkdir()
        (here / f".{k}-kit/usage.jsonl").write_text((json.dumps(row) + "\n") * n + "broken\n")
    _, r = run(capsys, "usage")
    assert {(x["kit"], x["calls"], x["input_tokens"]) for x in r} == {("solar", 2, 1200), ("energy", 1, 600)}
    cli.main(["usage"])
    assert "Together: $0.0009" in capsys.readouterr().out


def test_unknown_cost_stays_unknown(capsys, here):
    (here / ".solar-kit").mkdir()
    (here / ".solar-kit/usage.jsonl").write_text(
        '{"model":"x","input_tokens":1,"output_tokens":1,"cost_usd":null}\n')
    cli.main(["usage"])
    assert "cost unknown" in capsys.readouterr().out


def test_keys_are_never_shown(capsys, here, monkeypatch):
    (here / ".env").write_text("GEMINI_API_KEY=secret-1\nOPENAI_API_KEY=\n")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-2")
    for args in (["keys"], ["keys", "--json"]):
        cli.main(args)
        out = capsys.readouterr()
        assert "secret" not in out.out + out.err and ".env" in out.out and "environment" in out.out
    assert [x["found"] for x in manage.keys(Path("."))] == [".env", None, "environment"]


def test_create_env_never_overwrites(capsys, here):
    (here / ".gitignore").write_text("data/")
    assert cli.main(["keys", "--create"]) == 0
    assert (here / ".env").stat().st_mode & 0o077 == 0
    assert (here / ".gitignore").read_text() == "data/\n.env\n"
    (here / ".env").write_text("GEMINI_API_KEY=abc")
    assert cli.main(["keys", "--create"]) == 2 and (here / ".env").read_text() == "GEMINI_API_KEY=abc"


def test_guide(capsys, here):
    code, r = run(capsys, "guide", "--for", "all")
    assert r["added"] == [".claude/skills/ai-kits/SKILL.md", ".agents/skills/ai-kits/SKILL.md"]
    text = (here / r["added"][0]).read_text()
    assert re.match(r"---\nname: ai-kits\ndescription: .{50,1000}\n", text) and len(text) < 2500


def test_places_where_installing_cannot_work(monkeypatch, tmp_path):
    monkeypatch.setattr("sys.prefix", "/home/a/.local/pipx/venvs/ai-kits-by-ali")
    with pytest.raises(ValueError, match="pipx"):
        manage.check_place()
    monkeypatch.setattr("sys.prefix", "/usr")
    monkeypatch.setattr("sys.base_prefix", "/usr")
    (tmp_path / "EXTERNALLY-MANAGED").touch()
    monkeypatch.setattr("sysconfig.get_path", lambda _: str(tmp_path))
    with pytest.raises(ValueError, match="virtual environment"):
        manage.check_place()


def test_pip_failure_is_reported(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda c, **k: subprocess.CompletedProcess(c, 1 if "install" in c else 0))
    with pytest.raises(ValueError, match="could not install"):
        manage._pip("install", [], ["solar-ai-kit"])


def test_large_kit_says_so_before_and_after(capsys, fake):
    cli.main(["add", "industrial"])
    assert "5 GB" in capsys.readouterr().err
    cli.main(["remove", "industrial"])
    assert "PyTorch is still there" in capsys.readouterr().out
    cli.main(["add", "solar"])
    assert "GB" not in capsys.readouterr().err
