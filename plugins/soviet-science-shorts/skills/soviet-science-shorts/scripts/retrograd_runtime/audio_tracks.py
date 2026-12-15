from __future__ import annotations
import array
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import typing

from retrograd_runtime import episode_types, media_tools, settings


PROVIDER_VARIABLE: typing.Final = "SSS_VOICE_COMMAND"
VOICE_CHANNELS: typing.Final = 1
MUSIC_CHANNELS: typing.Final = 2


def load_voice_command() -> tuple[str, ...] | None:
    saved_command = os.environ.get(PROVIDER_VARIABLE)
    if not saved_command:
        return None
    raw_arguments: object = json.loads(saved_command)
    if (
        not isinstance(raw_arguments, list)
        or not raw_arguments
        or not all(isinstance(argument, str) and argument for argument in raw_arguments)
    ):
        raise ValueError(f"{PROVIDER_VARIABLE} must be a nonempty JSON array of argument strings.")
    executable, *arguments = raw_arguments
    return (media_tools.resolve_executable(executable), *arguments)


def find_system_voice() -> tuple[str, ...] | None:
    macos_speech = shutil.which("say")
    if platform.system() == "Darwin" and macos_speech:
        executable = media_tools.resolve_executable(macos_speech)
        installed_voices = subprocess.check_output([executable, "-v", "?"], text=True)  # noqa: S603
        for line_text in installed_voices.splitlines():
            voice_fields = line_text.split("#", 1)[0].split()
            if voice_fields and voice_fields[-1] == "ru_RU":
                return (executable, "-v", " ".join(voice_fields[:-1]))
    linux_speech = shutil.which("espeak-ng")
    if linux_speech:
        return (media_tools.resolve_executable(linux_speech), "-v", "ru")
    return None


def decode_pcm_samples(
    audio_path: pathlib.Path,
    channels: int = VOICE_CHANNELS,
    maximum_seconds: float | None = None,
) -> array.array[float]:
    limit_options = () if maximum_seconds is None else ("-t", maximum_seconds)
    pcm_result = media_tools.run_media_command(
        "-i",
        audio_path,
        *limit_options,
        "-vn",
        "-f",
        "f32le",
        "-ac",
        channels,
        "-ar",
        settings.SAMPLE_RATE,
        "pipe:1",
        capture=True,
    )
    pcm_samples: array.array[float] = array.array("f")
    pcm_samples.frombytes(pcm_result.stdout)
    if sys.byteorder == "big":
        pcm_samples.byteswap()
    return pcm_samples


def synthesize_system_voice(voice_command: tuple[str, ...], narration_text: str, target_path: pathlib.Path) -> None:
    if pathlib.Path(voice_command[0]).name == "say":
        source_path = target_path.with_suffix(".aiff")
        arguments = (*voice_command, "-o", str(source_path), narration_text)
    else:
        source_path = target_path.with_name("system-" + target_path.name)
        arguments = (*voice_command, "-w", str(source_path), narration_text)
    subprocess.run(arguments, check=True)  # noqa: S603
    media_tools.normalize_narration(source_path, target_path)


def synthesize_local_voice(
    voice_mode: episode_types.VoiceMode,
    voice_command: tuple[str, ...] | None,
    narration_text: str,
    target_path: pathlib.Path,
) -> None:
    if voice_mode in {"khmara", "levitan"}:
        if voice_command is None:
            raise ValueError(f"Configure {PROVIDER_VARIABLE} for {voice_mode}, choose system or supply voice_file.")
        subprocess.run(  # noqa: S603
            [*voice_command, "--voice", voice_mode, "--text", narration_text, "--output", str(target_path)],
            check=True,
        )
        return
    if voice_command is None:
        raise ValueError("Install a Russian system voice or supply voice_file.")
    synthesize_system_voice(voice_command, narration_text, target_path)


def validate_voice_samples(audio_path: pathlib.Path) -> array.array[float]:
    pcm_samples = decode_pcm_samples(audio_path)
    if not pcm_samples or not any(abs(sample_value) > settings.MINIMUM_AUDIO_PEAK for sample_value in pcm_samples):
        raise ValueError(f"Narration {audio_path.name} is silent.")
    return pcm_samples


def prepare_shot_narration(
    shot_spec: episode_types.Shot,
    voice_mode: episode_types.VoiceMode,
    target_path: pathlib.Path,
    voice_command: tuple[str, ...] | None,
    selected_take: pathlib.Path | None,
) -> array.array[float]:
    if selected_take is not None:
        return validate_voice_samples(selected_take)
    spoken_text = shot_spec.get("voice_text", shot_spec["narration"]).strip()
    synthesize_local_voice(voice_mode, voice_command, spoken_text, target_path)
    if not target_path.is_file():
        raise FileNotFoundError(f"Voice command did not produce {target_path.name}.")
    return validate_voice_samples(target_path)
