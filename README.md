# AI Kits by Ali

[![tests](https://github.com/AliHaider5577/ai-kits/actions/workflows/ci.yml/badge.svg)](https://github.com/AliHaider5577/ai-kits/actions/workflows/ci.yml)

Small, free AI toolkits that solve one real problem each and tell you how often they are right. This command lets you **choose the kits you want** and looks after them in one place.

| Kit | What it finds | Measured accuracy |
| --- | --- | --- |
| [industrial](https://github.com/AliHaider5577/industrial-ai-kit) | Defects in product photos | 77.5% of defects, 5.7% false alarms |
| [energy](https://github.com/AliHaider5577/energy-ai-kit) | Wasted electricity in buildings | 33.8% of small wasted nights (best simple rule 26.0%), 1.9% false alarms |
| [solar](https://github.com/AliHaider5577/solar-ai-kit) | Lost solar production | 94% of hidden 20% losses within 12 weeks |

The numbers can't be compared with each other: each kit has its own problem and test. More about the kits: [learnaiwithali.com/ai-kits](https://learnaiwithali.com/ai-kits/)

## Install

Needs Python 3.10 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install ai-kits-by-ali
```

This installs only the small `ai-kits` command, with no other packages. No kit is installed until you choose one.

## Choose your kits

```bash
ai-kits list          # all kits, and what you have
ai-kits info solar    # what it does, what it needs, how accurate it is
ai-kits add solar     # install it. Without a name you get a menu
```

| Command | What it does |
| --- | --- |
| `ai-kits add solar energy` | Installs several kits |
| `ai-kits add solar --for claude` | Also adds the kit's skills to Claude Code in this folder. `codex` and `all` work too |
| `ai-kits guide --for claude` | Adds one small skill that helps your assistant pick the right kit. It asks you before it installs one |
| `ai-kits update` | Gets the newest version of the kits you have |
| `ai-kits remove solar` | Uninstalls a kit and its skills. Your data and skills you changed stay |
| `ai-kits keys` | Shows which AI keys are set, never the keys themselves. `--create` makes one `.env` file for all kits |
| `ai-kits usage` | Tokens and money used by all kits in this folder |

Every command also takes `--json` for programs and assistants.

## Good to know

- **The kits stay independent.** You can also install one directly, for example with `pip install solar-ai-kit`. It works the same.
- **No AI is needed.** The checks run on your own computer without a key. A key from Gemini, OpenAI or Claude is only for explanations in plain words.
- **Only the kits in the list above can be installed** with this command, from PyPI.
- `pipx` and `uv tool` hide the kits' commands, so use a virtual environment.
- The industrial kit is a large download, because it needs PyTorch: about 5 GB on Linux with the graphics card files, less on a Mac. PyTorch stays when you remove the kit; delete the virtual environment to free the space.

> Status: early version (0.1).

## Develop

```bash
git clone https://github.com/AliHaider5577/ai-kits.git && cd ai-kits
pip install -e ".[dev]"
ruff check . && pytest
```

A new kit is one entry in [catalog.py](https://github.com/AliHaider5577/ai-kits/blob/main/src/ai_kits/catalog.py).

## Author

Built by [Ali Haider](https://learnaiwithali.com), with AI assistance. MIT licence.
