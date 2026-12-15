import itertools
import pathlib

import pytest
from retrograd_runtime import analog_effects, stress_meter, stress_review


@pytest.mark.parametrize(
    ("reading", "alignment", "margin", "expected"),
    [
        (1, 0.70, 0.35, "match"),
        (0, 0.92, 0.79, "mismatch"),
        (1, 0.69, 0.99, "uncertain"),
        (0, 0.99, 0.34, "uncertain"),
        (None, 1, 1, "uncertain"),
        (10, 1, 1, "uncertain"),
    ],
)
def test_should_rate_only_confident_readings(
    reading: int | None,
    alignment: float,
    margin: float,
    expected: str,
) -> None:
    (target,) = stress_review.get_targets("Как работает битко́ин?")
    word: dict[str, object] = {"word": "биткОин", "best": reading, "align": alignment, "margin": margin}
    result = stress_review.evaluate(target, [{}, {}, word])
    assert result["status"] == expected
    assert ("heard" in result) == (expected != "uncertain")
    assert stress_review.evaluate(target, [word])["status"] == "uncertain"


def test_should_score_repeated_words_by_position() -> None:
    first, second = stress_review.get_targets("Сколько сто́ит и где стои́т?")
    reading: dict[str, object] = {"word": "стоит", "best": 0, "align": 1, "margin": 1}
    words = [{}, reading, {}, {}, {**reading, "best": 1}]
    assert stress_review.evaluate(first, words)["status"] == "match"
    assert stress_review.evaluate(second, words)["status"] == "match"
    assert stress_review.evaluate(second, [*words[:-1], reading])["status"] == "mismatch"


def test_should_reject_an_unrecognized_detector(tmp_path: pathlib.Path) -> None:
    (tmp_path / "meter2.py").write_text("raise RuntimeError('invalid module')", encoding="utf-8")
    with pytest.raises(ValueError, match="Unexpected meter2"):
        stress_meter.load_detector(tmp_path, tmp_path)


def test_should_apply_tape_effects_only_when_selected() -> None:
    faults = list(analog_effects.schedule_signal_faults("Студия", 3.2, 105))
    assert faults == list(analog_effects.schedule_signal_faults("Студия", 3.2, 105))
    assert any(fault.row is not None for fault in faults)
    classic = analog_effects.build_finish_filter(faults, "classic")
    tape = analog_effects.build_finish_filter(faults, "vhs")
    assert "chromashift" in tape
    assert "chromashift" not in classic
    for finish in (classic, tape):
        assert analog_effects.ANALOG_BASE_SHIFT in finish
    for event in faults:
        if event.row is not None:
            assert analog_effects.dropout_streak(event) in tape
            assert analog_effects.dropout_streak(event) not in classic


@pytest.mark.parametrize("title", ["Как работает биткоин", "Давление", "Цвет", "Радиоволны"])
def test_should_space_tape_wear_between_broadcast_faults(title: str) -> None:
    opening, closing = 3.2, 97.2
    broadcast = tuple(analog_effects.schedule_signal_faults(title, opening, closing))
    wear = tuple(analog_effects.schedule_tape_wear(title, opening, closing, broadcast))
    assert wear == tuple(analog_effects.schedule_tape_wear(title, opening, closing, broadcast))
    assert wear != tuple(analog_effects.schedule_tape_wear(title + " II", opening, closing, broadcast))
    assert any(event.row is None for event in wear)
    assert any(event.row is not None for event in wear)
    sequence = sorted((*broadcast, *wear), key=lambda event: event.start)
    assert opening < sequence[0].start
    assert sequence[-1].start + sequence[-1].duration < closing
    for previous, following in itertools.pairwise(sequence):
        earliest = previous.start + previous.duration + analog_effects.WEAR_CLEARANCE
        assert following.start >= earliest - 1e-8


def test_should_limit_new_effects_to_vhs_plus() -> None:
    broadcast = tuple(analog_effects.schedule_signal_faults("Эфир", 0, 90))
    wear = tuple(analog_effects.schedule_tape_wear("Эфир", 0, 90, broadcast))
    assert not list(analog_effects.schedule_tape_wear("Заставка", 0, 3, ()))
    assert analog_effects.build_finish_filter(broadcast, "classic", wear) == analog_effects.build_finish_filter(
        broadcast, "classic"
    )
    assert analog_effects.build_finish_filter(broadcast, "vhs", wear) == analog_effects.build_finish_filter(
        broadcast, "vhs"
    )
    finish = analog_effects.build_finish_filter(broadcast, "vhs-plus", wear)
    assert analog_effects.WORN_SHIFT in finish
    assert analog_effects.WORN_RASTER in finish
    for event in wear:
        if event.row is None:
            assert analog_effects.build_signal_pulse("t", event) in finish
        else:
            bend, noise = analog_effects.tracking_band(event)
            assert bend in finish
            assert noise in finish
