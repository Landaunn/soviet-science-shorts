"""Render a Retrogradnauchfilm episode from a self-contained shot list."""

import argparse
import importlib.util
import io
import json
import pathlib
import shutil
import subprocess
import sys
import typing

from retrograd_runtime import audio_tracks, episode_files, media_tools, settings


@typing.final
class StudioArguments(argparse.Namespace):
    action: typing.Literal["doctor", "validate", "render"]
    episode_spec: pathlib.Path
    output: pathlib.Path
    take: list[pathlib.Path]
    silent: bool


def parse_studio_arguments() -> StudioArguments:
    argument_parser = argparse.ArgumentParser(description=__doc__)
    commands = argument_parser.add_subparsers(dest="action", required=True)
    commands.add_parser("doctor", help="Report available rendering and voice tools")
    commands.add_parser("validate", help="Check project JSON and referenced files").add_argument(
        "episode_spec",
        metavar="episode",
        type=pathlib.Path,
    )
    render_command = commands.add_parser("render", help="Render an MP4")
    render_command.add_argument("episode_spec", metavar="episode", type=pathlib.Path)
    render_command.add_argument("--output", type=pathlib.Path, default=pathlib.Path("episode.mp4"))
    render_command.add_argument(
        "--take",
        type=pathlib.Path,
        action="append",
        default=[],
        help="Attach a local Qwen take manifest. Repeat once per shot.",
    )
    render_command.add_argument("--silent", action="store_true", help="Preview without narration or sound")
    return argument_parser.parse_args(namespace=StudioArguments())


def report_studio_capabilities() -> None:
    ffmpeg_path = shutil.which("ffmpeg")
    sys.stdout.write(
        json.dumps(
            {
                "ffmpeg": ffmpeg_path,
                "ffprobe": shutil.which("ffprobe"),
                "libx264": ffmpeg_path is not None and media_tools.has_h264_encoder(ffmpeg_path),
                "pillow": importlib.util.find_spec("PIL") is not None,
                "custom_voice": audio_tracks.load_voice_command() is not None,
                "system_voice": audio_tracks.find_system_voice(),
                "default_music": episode_files.PRESETS["defaults"]["music"],
                "music_available": {
                    name: (settings.ASSET_DIRECTORY / path).is_file()
                    for name, path in episode_files.PRESETS["music"].items()
                },
            },
            ensure_ascii=False,
        )
        + "\n"
    )


def run_studio() -> None:
    if sys.platform == "win32":
        for console_stream in (sys.stdout, sys.stderr):
            if isinstance(console_stream, io.TextIOWrapper):
                console_stream.reconfigure(encoding="utf-8")
    arguments = parse_studio_arguments()
    if arguments.action == "doctor":
        report_studio_capabilities()
        return
    episode_path = arguments.episode_spec.resolve()
    episode_spec = episode_files.load_episode(episode_path)
    if arguments.action == "validate":
        sys.stdout.write(f"Valid episode · {len(episode_spec['shots'])} shots\n")
        return
    if arguments.take and arguments.silent:
        raise ValueError("--take requires a narrated render.")
    # Validation and doctor must remain usable before Pillow is installed.
    from retrograd_runtime import render_driver  # noqa: PLC0415

    render_driver.render_episode(episode_spec, episode_path, arguments.output, arguments.silent, arguments.take)


if __name__ == "__main__":
    try:
        run_studio()
    except (OSError, ValueError, TypeError, ImportError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"Ретрограднаучфильм: {error}")
