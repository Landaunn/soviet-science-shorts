"""Use the position of each word so two homographs can have different targets."""

import dataclasses
import re
import typing


ACUTE: typing.Final = "\u0301"
VOWELS: typing.Final = "аеёиоуыэюя"
WORD: typing.Final = re.compile(r"[\u0430-\u044fё\u0301]+(?:-[\u0430-\u044fё\u0301]+)*", re.IGNORECASE)
MARKED_VOWEL: typing.Final = re.compile(rf"([{VOWELS}]){ACUTE}", re.IGNORECASE)
MIN_ALIGNMENT: typing.Final = 0.70
MIN_MARGIN: typing.Final = 0.35


@typing.final
@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Target:
    word_index: int
    marked_word: str
    vowel: int
    alternative: str


def plain_text(text: str) -> str:
    return text.replace(ACUTE, "").strip()


def get_targets(marked_text: str) -> list[Target]:
    targets = []
    for index, word in enumerate(WORD.finditer(marked_text)):
        written = word.group()
        if ACUTE not in written:
            continue
        accent = MARKED_VOWEL.search(written)
        if accent is None or written.count(ACUTE) != 1:
            raise ValueError(f"Place a single stress mark after a vowel in {written!r}.")
        vowel = sum(letter in VOWELS for letter in written[: accent.start()].lower())
        position = word.start() + accent.start()
        alternative = marked_text[:position] + marked_text[position].upper() + marked_text[position + 1 :]
        targets.append(Target(word_index=index, marked_word=written, vowel=vowel, alternative=plain_text(alternative)))
    return targets


def validate_marks(marked_text: object, spoken: str, label: str) -> None:
    if not isinstance(marked_text, str) or plain_text(marked_text).casefold() != spoken.strip().casefold():
        raise ValueError(f"{label} stress_text must match the spoken text except for stress marks and case.")
    if not get_targets(marked_text) or ACUTE in MARKED_VOWEL.sub("", marked_text):
        raise ValueError(f"{label} stress_text requires an acute after each target vowel.")


def evaluate(target: Target, words: list[dict[str, object]]) -> dict[str, object]:
    observation = words[target.word_index] if target.word_index < len(words) else {}
    found = observation.get("word")
    expected = plain_text(target.marked_word)
    if not isinstance(found, str) or found.casefold() != expected.casefold():
        observation = {}
    alignment = observation.get("align")
    margin = observation.get("margin")
    best = observation.get("best")
    positions = [index for index, letter in enumerate(expected.lower()) if letter in VOWELS]
    result: dict[str, object] = {
        "target": target.marked_word,
        "start": observation.get("start"),
        "end": observation.get("end"),
        "status": "uncertain",
        "alternative": target.alternative,
    }
    if (
        isinstance(alignment, (int, float))
        and MIN_ALIGNMENT <= alignment <= 1
        and isinstance(margin, (int, float))
        and MIN_MARGIN <= margin <= 1
        and type(best) is int
        and 0 <= best < len(positions)
    ):
        offset = positions[best] + 1
        result["heard"] = expected[:offset] + ACUTE + expected[offset:]
        result["status"] = "match" if best == target.vowel else "mismatch"
    return result
