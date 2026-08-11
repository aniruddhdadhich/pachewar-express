"""Local proper-noun glossary.

Transcription mangles local names — Pachewar becomes पचावर, sarpanch names come
out phonetically wrong. Getting a functionary's name wrong in public costs him
reputation, and his reputation is the asset. So every known name is injected
into the LLM cleanup prompt, and anything he corrects is learned automatically.

In-memory for Milestone 1; this becomes the `glossary` table (CLAUDE.md §5).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class TermType(StrEnum):
    PERSON = "person"
    PLACE = "place"
    ORG = "org"


@dataclass(slots=True)
class Term:
    canonical: str
    type: TermType
    aliases: list[str] = field(default_factory=list)


# Seeded from the reference pamphlet's coverage area. Grows as he corrects things.
SEED: list[Term] = [
    Term("पचेवर", TermType.PLACE, ["पचावर", "पचेवार", "पचवर"]),
    Term("मालपुरा", TermType.PLACE, ["मालपूरा", "मलपुरा"]),
    Term("टोडारायसिंह", TermType.PLACE, ["टोडा रायसिंह", "तोडारायसिंह"]),
    Term("टोंक", TermType.PLACE, ["टोक"]),
    Term("ग्राम पंचायत", TermType.ORG, ["ग्रामपंचायत"]),
]


class Glossary:
    def __init__(self, terms: list[Term] | None = None) -> None:
        self._terms = list(terms if terms is not None else SEED)

    def add(self, canonical: str, type: TermType = TermType.PERSON, alias: str | None = None) -> None:
        """Learn a name he corrected. Idempotent."""
        for term in self._terms:
            if term.canonical == canonical:
                if alias and alias not in term.aliases:
                    term.aliases.append(alias)
                return
        self._terms.append(Term(canonical, type, [alias] if alias else []))

    def as_prompt_block(self) -> str:
        """Rendered into the cleanup prompt so the LLM can repair misheard names."""
        if not self._terms:
            return "(कोई शब्द नहीं)"
        lines = []
        for t in self._terms:
            heard = ", ".join(t.aliases) if t.aliases else "—"
            lines.append(f"- {t.canonical} ({t.type.value}) | गलत सुना जा सकता है: {heard}")
        return "\n".join(lines)

    def __len__(self) -> int:
        return len(self._terms)


glossary = Glossary()
