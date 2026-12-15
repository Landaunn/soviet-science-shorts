"""Plan stress-sensitive retakes or inspect recorded shots. This command never edits the episode."""

import argparse
import collections.abc
import json
import pathlib
import sys
import typing

from retrograd_runtime import episode_files, episode_types, local_files, stress_meter, stress_review


@typing.final
class Arguments(argparse.Namespace):
    episode: pathlib.Path
    shot: int | None
    take: list[pathlib.Path]
    meter: pathlib.Path | None
    encoder: pathlib.Path | None


def parse_arguments() -> Arguments:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=pathlib.Path)
    parser.add_argument("--shot", type=int, help="One-based shot number")
    parser.add_argument("--take", type=pathlib.Path, action="append", default=[], help="Compare takes for --shot")
    parser.add_argument("--meter", type=pathlib.Path, help="Trusted local folder containing meter2.py and head.pt")
    parser.add_argument("--encoder", type=pathlib.Path, help="Local Russian wav2vec2 SafeTensors folder")
    arguments = parser.parse_args(namespace=Arguments())
    if arguments.take and arguments.shot is None:
        parser.error("Use --shot when comparing takes.")
    if (arguments.meter is None) != (arguments.encoder is None):
        parser.error("Provide --meter and --encoder together.")
    return arguments


def recordings(
    arguments: Arguments, shot: episode_types.Shot, voice: episode_types.VoiceMode
) -> collections.abc.Iterator[tuple[str, pathlib.Path | None]]:
    spoken = shot.get("voice_text", shot["narration"]).strip()
    if "voice_file" in shot:
        yield spoken, local_files.resolve_project_media(arguments.episode.resolve().parent, shot["voice_file"])
    elif not arguments.take:
        yield spoken, None
    for manifest_path in arguments.take:
        record = episode_files.parse_json_object(manifest_path)
        candidate = record.get("text")
        if (
            record.get("voice") != voice
            or not isinstance(candidate, str)
            or candidate.strip().casefold() != spoken.casefold()
        ):
            raise ValueError(f"Take must match this shot's voice and words: {manifest_path}")
        yield candidate.strip(), local_files.resolve_project_media(manifest_path.resolve().parent, record.get("audio"))


def inspect_recordings(arguments: Arguments) -> list[dict[str, object]]:
    episode = episode_files.load_episode(arguments.episode.resolve())
    judge = None
    if arguments.meter is not None and arguments.encoder is not None:
        judge = stress_meter.load_detector(arguments.meter.resolve(), arguments.encoder.resolve())
    reports = []
    for index, shot in enumerate(episode["shots"], 1):
        if "stress_text" not in shot or arguments.shot not in (None, index):
            continue
        targets = stress_review.get_targets(shot["stress_text"])
        for text, path in recordings(arguments, shot, episode["voice"]):
            if judge is not None and path is not None:
                words = judge(str(path), text)
                mode = "meter2"
            else:
                words = []
                mode = "manual"
            reports.append(
                {
                    "shot": index,
                    "text": text,
                    "audio": str(path) if path is not None else None,
                    "mode": mode,
                    "words": [stress_review.evaluate(target, words) for target in targets],
                }
            )
    if not reports:
        raise ValueError("No matching shot with stress_text.")
    return reports


if __name__ == "__main__":
    try:
        reports = inspect_recordings(parse_arguments())
        sys.stdout.buffer.write((json.dumps(reports, ensure_ascii=False, indent=2) + "\n").encode())
    except (OSError, ValueError, TypeError, ImportError, RuntimeError) as error:
        sys.exit(f"Stress review: {error}")
