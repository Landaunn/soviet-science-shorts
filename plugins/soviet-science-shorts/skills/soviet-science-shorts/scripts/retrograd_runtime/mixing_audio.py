from __future__ import annotations
import array
import dataclasses
import math
import sys
import typing

from retrograd_runtime import audio_tracks, settings


if typing.TYPE_CHECKING:
    import pathlib


DECIBEL_SCALE: typing.Final = 20
LEVEL_BASE: typing.Final = 10
MUSIC_BED_DB: typing.Final = -12.6
OPENING_DB: typing.Final = -1.0
CLOSING_DB: typing.Final = -6.5
SPEECH_DUCKING_DB: typing.Final = -4.5
OPENING_FADE_SECONDS: typing.Final = 0.55
CLOSING_RISE_SECONDS: typing.Final = 0.8
CLOSING_FADE_SECONDS: typing.Final = 0.65
BODY_FADE_SECONDS: typing.Final = 0.35
VOICE_RMS_THRESHOLD: typing.Final = 0.013
DUCK_ATTACK: typing.Final = 0.32
DUCK_RELEASE: typing.Final = 0.065
SAMPLES_PER_WINDOW: typing.Final = settings.SAMPLE_RATE // 100
OUTPUT_BUFFER_SIZE: typing.Final = settings.SAMPLE_RATE * audio_tracks.MUSIC_CHANNELS


@typing.final
@dataclasses.dataclass(kw_only=True, frozen=True, slots=True)
class MixTiming:
    intro_samples: int
    outro_samples: int
    total_samples: int


def convert_decibels(decibels: float) -> float:
    return float(LEVEL_BASE ** (decibels / DECIBEL_SCALE))


def calculate_music_level(position: int, timing: MixTiming) -> float:
    bed_level = convert_decibels(MUSIC_BED_DB)
    if timing.intro_samples and position < timing.intro_samples:
        fade = min(1.0, (timing.intro_samples - position) / (OPENING_FADE_SECONDS * settings.SAMPLE_RATE))
        return bed_level + (convert_decibels(OPENING_DB) - bed_level) * fade
    if timing.outro_samples and position >= timing.total_samples - timing.outro_samples:
        rise = min(
            1.0,
            (position - timing.total_samples + timing.outro_samples) / (CLOSING_RISE_SECONDS * settings.SAMPLE_RATE),
        )
        return bed_level + (convert_decibels(CLOSING_DB) - bed_level) * rise
    return bed_level


def mix_audio_tracks(
    destination_path: pathlib.Path,
    narration: array.array[float],
    music_path: pathlib.Path | None,
    timing: MixTiming,
) -> int:
    """Write interleaved little-endian PCM and return the input channel count for FFmpeg."""
    if music_path is None:
        # Speech is mono already. Let FFmpeg handle the stereo conversion.
        if sys.byteorder == "big":
            narration = narration[:]
            narration.byteswap()
        with destination_path.open("wb") as stream:
            narration.tofile(stream)
        return audio_tracks.VOICE_CHANNELS
    music = audio_tracks.decode_pcm_samples(
        music_path,
        audio_tracks.MUSIC_CHANNELS,
        timing.total_samples / settings.SAMPLE_RATE,
    )
    if not music:
        raise ValueError("The selected background recording is empty.")
    fade_seconds = CLOSING_FADE_SECONDS if timing.outro_samples else BODY_FADE_SECONDS
    envelope = 0.0
    values: array.array[float] = array.array("f")
    with destination_path.open("wb") as stream:
        for start_sample in range(0, timing.total_samples, SAMPLES_PER_WINDOW):
            voice_block = narration[start_sample : start_sample + SAMPLES_PER_WINDOW]
            speech_rms = math.sqrt(sum(sample * sample for sample in voice_block) / len(voice_block))
            target_level = 1.0 if speech_rms > VOICE_RMS_THRESHOLD else 0.0
            next_envelope = envelope + (target_level - envelope) * (
                DUCK_ATTACK if target_level > envelope else DUCK_RELEASE
            )
            for offset, sample in enumerate(voice_block):
                position = start_sample + offset
                reduction = envelope + (next_envelope - envelope) * offset / len(voice_block)
                music_level = calculate_music_level(position, timing) * convert_decibels(SPEECH_DUCKING_DB * reduction)
                music_level *= min(1.0, (timing.total_samples - position) / (fade_seconds * settings.SAMPLE_RATE))
                for channel in range(audio_tracks.MUSIC_CHANNELS):
                    background = music[(position * audio_tracks.MUSIC_CHANNELS + channel) % len(music)]
                    values.append(max(-1.0, min(1.0, sample + background * music_level)))
            envelope = next_envelope
            if len(values) >= OUTPUT_BUFFER_SIZE:
                if sys.byteorder == "big":
                    values.byteswap()
                values.tofile(stream)
                values = array.array("f")
        if sys.byteorder == "big":
            values.byteswap()
        values.tofile(stream)
    return audio_tracks.MUSIC_CHANNELS
