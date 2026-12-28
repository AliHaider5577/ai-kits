"""The kits that can be installed. Only names from this list are ever passed to pip.

To add a kit: add one entry here. Every kit must have the commands `skills` and `usage`,
read its API key from .env, and write its AI use to <home>/usage.jsonl.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Kit:
    name: str
    title: str
    does: str
    needs: str
    result: str
    size: str
    skills: tuple[str, ...]

    @property
    def package(self) -> str:
        return f"{self.name}-ai-kit"

    @property
    def module(self) -> str:
        return f"{self.name}_kit"

    @property
    def command(self) -> str:
        return f"{self.name}-kit"

    @property
    def home(self) -> str:
        return f".{self.name}-kit"

    @property
    def page(self) -> str:
        return f"https://learnaiwithali.com/projects/{self.package}/"

    @property
    def code(self) -> str:
        return f"https://github.com/AliHaider5577/{self.package}"


KITS = {k.name: k for k in (
    Kit("industrial", "Industrial AI Kit", "Finds defects in product photos",
        "At least 5 photos of good parts, better 20 or more",
        "77.5% of defects found, 5.7% false alarms, on 8 products not used to set it up",
        "large: PyTorch, about 5 GB on Linux, less on a Mac",
        ("industrial-setup", "industrial-inspect", "industrial-explain", "industrial-report")),
    Kit("energy", "Energy AI Kit", "Finds wasted electricity in buildings",
        "A file of meter readings, hourly or more often, for at least 6 weeks",
        "33.8% of small wasted nights found (best simple rule 26.0%), 1.9% false alarms, on 802 new buildings",
        "small", ("energy-check", "energy-explain")),
    Kit("solar", "Solar AI Kit", "Finds lost solar production",
        "Hourly inverter readings for at least 8 months, the place, and size, tilt and direction of the panels",
        "94% of hidden 20% losses found within 12 weeks, about one false or unexplained alert per home in 4 to 6 years",
        "small", ("solar-check", "solar-explain")),
)}


def find(name: str) -> Kit:
    """Accepts solar, solar-kit, solar-ai-kit and 'Solar'."""
    short = name.strip().lower().removesuffix("-kit").removesuffix("-ai")
    if short not in KITS:
        raise ValueError(f"There is no kit named '{name}'. Kits: {', '.join(KITS)}")
    return KITS[short]
