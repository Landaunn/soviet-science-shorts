from __future__ import annotations
import array
import dataclasses
import math
import pathlib
import sys
import tempfile
import typing

from retrograd_runtime import (
    analog_effects,
    audio_tracks,
    episode_files,
    episode_types,
    local_files,
    media_tools,
    mixing_audio,
    settings,
    video_frames,
)


PREVIEW_MINIMUM_SECONDS: typing.Final = 2
AUDIO_BITRATE: typing.Final = "160k"
FILTER_THREADS: typing.Final = 2


@typing.final
@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class Timeline:
    opener_frames: int
    closing_frames: int
    shot_frames: tuple[int, ...]
    narration: array.array[float]

    @property
    def total_frames(self) -> int:
        return self.opener_frames + sum(self.shot_frames) + self.closing_frames


def select_voice_command(episode: episode_types.Episode, silent: bool) -> tuple[str, ...] | None:
    if silent or all("voice_file" in shot for shot in episode["shots"]):
        return None
    return audio_tracks.find_system_voice() if episode["voice"] == "system" else audio_tracks.load_voice_command()


def calculate_shot_frames(shot: episode_types.Shot, sample_count: int, leading_samples: int, silent: bool) -> int:
    minimum = max(
        shot.get("seconds", 0), (leading_samples + sample_count) / settings.SAMPLE_RATE + settings.TRAILING_PAUSE
    )
    if silent and "seconds" not in shot:
        minimum = max(
            PREVIEW_MINIMUM_SECONDS,
            len(shot["narration"].split()) / settings.PREVIEW_WORD_RATE
            + (settings.LEADING_PAUSE + settings.TRAILING_PAUSE),
        )
    return max(1, math.ceil(minimum * settings.FRAME_RATE))


def prepare_timeline(
    episode: episode_types.Episode,
    project_folder: pathlib.Path,
    scratch: pathlib.Path,
    silent: bool,
    takes: dict[int, pathlib.Path],
) -> Timeline:
    opener_frames = settings.OPENING_FRAMES if episode["opener"] != "none" else 0
    closing_frames = settings.CLOSING_FRAMES if episode["outro"] else 0
    narration: array.array[float] = array.array("f", [0.0]) * (
        opener_frames * settings.SAMPLE_RATE // settings.FRAME_RATE
    )
    scene_frames: list[int] = []
    voice_command = None if takes else select_voice_command(episode, silent)
    for shot_index, shot in enumerate(episode["shots"]):
        recording = takes.get(shot_index)
        if recording is None and "voice_file" in shot:
            recording = local_files.resolve_project_media(project_folder, shot["voice_file"])
        samples = (
            array.array("f")
            if silent
            else audio_tracks.prepare_shot_narration(
                shot,
                episode["voice"],
                scratch / f"voice-{shot_index}.wav",
                voice_command,
                recording,
            )
        )
        leading_samples = round(settings.SAMPLE_RATE * settings.LEADING_PAUSE) if samples else 0
        frames = calculate_shot_frames(shot, len(samples), leading_samples, silent)
        tail_samples = frames * settings.SAMPLE_RATE // settings.FRAME_RATE - leading_samples - len(samples)
        scene_frames.append(frames)
        narration.extend(array.array("f", [0.0]) * leading_samples)
        narration.extend(samples)
        narration.extend(array.array("f", [0.0]) * tail_samples)
    narration.extend(array.array("f", [0.0]) * (closing_frames * settings.SAMPLE_RATE // settings.FRAME_RATE))
    return Timeline(
        opener_frames=opener_frames,
        closing_frames=closing_frames,
        shot_frames=tuple(scene_frames),
        narration=narration,
    )


def render_timeline_clips(
    episode: episode_types.Episode,
    project_folder: pathlib.Path,
    scratch: pathlib.Path,
    timeline: Timeline,
) -> list[pathlib.Path]:
    clips: list[pathlib.Path] = []
    if timeline.opener_frames:
        opening_path = scratch / "opening.mp4"
        video_frames.render_studio_card(opening_path, episode["opener"])
        clips.append(opening_path)
    for shot_index, (shot, frames) in enumerate(zip(episode["shots"], timeline.shot_frames, strict=True)):
        sys.stdout.write(f"Shot {shot_index + 1}/{len(episode['shots'])} · {shot['title']}\n")
        sys.stdout.flush()
        target_path = scratch / f"shot-{shot_index}.mp4"
        if "clip" in shot:
            clip_source = local_files.resolve_project_media(project_folder, shot["clip"])
            video_frames.render_video_clip(clip_source, target_path, frames, shot)
        else:
            video_frames.render_board(shot, project_folder, target_path, frames)
        clips.append(target_path)
    if timeline.closing_frames:
        closing_path = scratch / "closing.mp4"
        preset = episode["opener"] if episode["opener"] != "none" else "film"
        video_frames.render_studio_card(closing_path, preset, closing=True)
        clips.append(closing_path)
    return clips


def assemble_episode(
    episode: episode_types.Episode,
    clips: list[pathlib.Path],
    timeline: Timeline,
    scratch: pathlib.Path,
    music_path: pathlib.Path | None,
) -> pathlib.Path:
    playlist = scratch / "playlist.txt"
    local_files.write_utf8_atomically(playlist, "".join(f"file '{clip.name}'\n" for clip in clips))
    audio_path = scratch / "mix.f32"
    channels = mixing_audio.mix_audio_tracks(
        audio_path,
        timeline.narration,
        music_path,
        mixing_audio.MixTiming(
            intro_samples=timeline.opener_frames * settings.SAMPLE_RATE // settings.FRAME_RATE,
            outro_samples=timeline.closing_frames * settings.SAMPLE_RATE // settings.FRAME_RATE,
            total_samples=len(timeline.narration),
        ),
    )
    result_path = scratch / "result.mp4"
    body_start = timeline.opener_frames / settings.FRAME_RATE
    body_end = (timeline.total_frames - timeline.closing_frames) / settings.FRAME_RATE
    scheduled_faults = tuple(analog_effects.schedule_signal_faults(episode["title"], body_start, body_end))
    wear = analog_effects.schedule_tape_wear(episode["title"], body_start, body_end, scheduled_faults)
    # Long episodes can exceed the Windows command-line limit with inline VHS filters.
    filter_path = scratch / "finish.ffgraph"
    filter_path.write_text(
        analog_effects.build_finish_filter(scheduled_faults, episode["signal"], wear), encoding="utf-8"
    )
    media_tools.run_media_command(
        "-f",
        "concat",
        "-safe",
        1,
        "-i",
        playlist,
        "-f",
        "f32le",
        "-ac",
        channels,
        "-ar",
        settings.SAMPLE_RATE,
        "-i",
        audio_path,
        "-filter_complex_threads",
        FILTER_THREADS,
        "-filter_complex_script",
        filter_path,
        "-map",
        "[v]",
        "-map",
        "1:a",
        "-frames:v",
        timeline.total_frames,
        *settings.VIDEO_OPTIONS,
        "-af",
        "pan=stereo|c0=c0|c1=c0" if channels == audio_tracks.VOICE_CHANNELS else "anull",
        "-c:a",
        "aac",
        "-b:a",
        AUDIO_BITRATE,
        "-movflags",
        "+faststart",
        "-metadata",
        f"title={episode['title']}",
        result_path,
    )
    return result_path


def resolve_background(preset: episode_types.Track) -> pathlib.Path | None:
    if preset == "none":
        return None
    track = settings.ASSET_DIRECTORY / episode_files.PRESETS["music"][preset]
    if not track.is_file():
        raise FileNotFoundError(f"Missing audio for preset '{preset}': {track.name}. Check studio.py doctor.")
    return track


def render_episode(
    episode: episode_types.Episode,
    project_path: pathlib.Path,
    output_path: pathlib.Path,
    silent: bool,
    manifests: list[pathlib.Path],
) -> None:
    media_tools.resolve_executable("ffmpeg")
    media_tools.resolve_executable("ffprobe")
    episode_files.check_output_path(episode, project_path, output_path)
    takes = episode_files.match_episode_takes(episode, manifests)
    music_path = None if silent else resolve_background(episode["music"])
    project_folder = project_path.parent
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sss-render-", dir=output_path.parent) as temp_directory:
        scratch = pathlib.Path(temp_directory)
        timeline = prepare_timeline(episode, project_folder, scratch, silent, takes)
        runtime_seconds = timeline.total_frames / settings.FRAME_RATE
        target_seconds = episode.get("min_seconds", 0)
        if not silent and runtime_seconds < target_seconds:
            raise ValueError(
                f"The planned film is {runtime_seconds:.2f} s, below the {target_seconds:g} s minimum. "
                "Add an explanatory shot or develop an example and record the new narration.",
            )
        clips = render_timeline_clips(episode, project_folder, scratch, timeline)
        result_path = assemble_episode(episode, clips, timeline, scratch, music_path)
        runtime_seconds = media_tools.probe_media_duration(result_path)
        if not silent and runtime_seconds < target_seconds:
            raise ValueError(f"The encoded film is below the {target_seconds:g} s minimum.")
        if takes:
            episode_files.save_episode_takes(episode, project_path, takes)
        local_files.publish_local_file(result_path, output_path)
    sys.stdout.write(f"{output_path} · {runtime_seconds:.2f} s\n")
