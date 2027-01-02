"""Second pass over articles already read. Scores influence selection, never verification."""

import re

from .clues import cues
from .entities import REQUEST, STOP
from .intent import matches
from .verification import LABELS

GENERIC = set("acid chemical compound element formula symbol number group language metal".split())
GENERIC.update(value.casefold() for pair in LABELS.values() for value in pair)
TOKEN = re.compile(r"[a-z]{4,}", re.I)


def terms(text):
    return set(TOKEN.findall(text.casefold())) - STOP - GENERIC


class Relevance:
    def __init__(self, question):
        self.question = question.casefold()
        self.named = {word.casefold() for _, group in matches(question) for word in group}
        self.words = terms(question)
        explicit = REQUEST.search(question)
        self.alias = (
            next((s.strip().casefold() for s in explicit.groups() if s), "") if explicit else ""
        )
        self.descriptive = bool(
            re.search(
                r"\bi (?:remember|recall)\b|\bidentify (?:this|the)\b|描述|记得|線索|线索",
                self.question,
            )
        )

        if self.descriptive:
            self.words = cues(question) - STOP - GENERIC

    def score(self, title, markdown):
        name = title.casefold().strip()
        if not name:
            return 0.0, ""
        if not self.descriptive and not self.alias and name not in GENERIC:
            if name in self.named:
                return 3.0, "language_variant"
            if len(name) > 2 and re.search(
                r"(?<![a-z])" + re.escape(name) + r"(?![a-z])", self.question
            ):
                return 4.0 + min(len(name) / 30, 1.0), "question_title"
        # Ignore markup, links and bibliography far from the lead. Look for co-occurrence
        # in a single block, not a bag of all terms mentioned anywhere in a long article.
        if not self.alias and len(self.words) < 3:
            return 0.0, ""
        best = 0
        for block in re.split(r"\n\s*\n", markdown[:16000])[:32]:
            snippet = re.sub(r"\]\([^)]*\)|[*_|]", " ", block[:1600].casefold())
            if (
                self.alias
                and self.alias in " ".join(snippet.split())
                and (
                    name == self.alias
                    or re.search(r"other names?|synonyms?|called|known as|别名|又称", snippet)
                )
            ):
                return 4.0, "alias_context"
            best = max(
                best, len(self.words & (cues(snippet) if self.descriptive else terms(snippet)))
            )
        if best >= 3:
            return round(5 * best / len(self.words), 4), "description_overlap"
        return 0.0, ""
