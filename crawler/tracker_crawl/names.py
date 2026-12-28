"""Matching a model's name on one site to its name in the workbook.

A match is exact after spelling is evened out (case, spaces, dashes, "(Max)" style settings). There is no fuzzy
matching: a name that doesn't match is reported for a person to decide, never guessed."""
from __future__ import annotations

import re

SETTINGS = {"max", "high", "medium", "low", "xhigh", "minimal", "none", "thinking", "non-thinking", "nonthinking",
            "reasoning", "non-reasoning", "unknown", "default fallback", "adaptive", "default"}
HOSTING = {"batch", "tee", "free", "beta", "fast", "nitro", "extended"}


def split_setting(raw: str) -> tuple[str, str]:
    """'Claude Opus 5.6 (Max)' -> ('Claude Opus 5.6', 'Max'). Brackets that hold anything else stay in the name."""
    name, setting = " ".join(str(raw).split())[:200], []
    while True:
        m = re.search(r"\s*\(([^()]{1,60})\)$", name)
        if not m:
            break
        words = [w.strip().lower() for w in m[1].split(",")]
        if not all(w in SETTINGS for w in words):
            break
        setting = [w for w in words if w not in ("unknown", "none", "default", "default fallback")] + setting
        name = name[: m.start()]
    return name.strip(), ", ".join(setting).capitalize()


def slug_name(slug: str) -> tuple[str, str]:
    """'claude-fable-5-1_max' -> ('claude-fable-5.1', 'Max'): file names write a version's dot as a dash."""
    base, _, setting = str(slug).rpartition("_")
    if not base or setting.lower() not in SETTINGS:
        base, setting = str(slug), ""
    base = re.sub(r"(?<=\d)-(\d)(?!\d)", r".\1", base.split("/")[-1])
    return base, "" if setting.lower() in ("unknown", "none") else setting.capitalize()


def key(name: str) -> str:
    s = str(name).lower().replace("+", " plus ")
    return re.sub(r"[^a-z0-9.]", "", s).strip(".")


class Names:
    def __init__(self, tracked: list[str], aliases: dict[str, list[str]]):
        self.index: dict[str, str] = {}
        for n in tracked:
            self.index.setdefault(key(n), n)
        for canonical, others in (aliases or {}).items():
            for o in others or []:
                k = key(o)
                if self.index.get(k, canonical) != canonical:
                    raise ValueError(f"alias {o!r} points to both {self.index[k]!r} and {canonical!r}")
                self.index[k] = canonical

    def find(self, name: str) -> str | None:
        return self.index.get(key(name))
