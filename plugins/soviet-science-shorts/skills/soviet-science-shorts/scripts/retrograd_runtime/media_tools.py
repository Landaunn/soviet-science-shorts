import collections.abc
import pathlib
import shutil
import subprocess
import typing

from retrograd_runtime import settings


CommandPart = str | int | float | pathlib.Path
LOCAL_PROTOCOLS: typing.Final = "file,pipe"
FFMPEG_FLAGS: typing.Final = ("-hide_banner", "-nostdin", "-v", "error", "-y")
ENCODER_CHECK_SECONDS: typing.Final = 10


def has_h264_encoder(executable: str) -> bool:
    try:
        result = subprocess.run(  # noqa: S603
            [str(pathlib.Path(executable).absolute()), "-hide_banner", "-encoders"],
            capture_output=True,
            check=True,
            timeout=ENCODER_CHECK_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return any(encoder_line.split()[1:2] == [b"libx264"] for encoder_line in result.stdout.splitlines())


def resolve_executable(program_name: str) -> str:
    executable = shutil.which(program_name)
    if executable is None:
        raise FileNotFoundError(f"Executable is unavailable: {program_name}")
    return str(pathlib.Path(executable).absolute())


def run_media_command(*parameters: CommandPart, capture: bool = False) -> subprocess.CompletedProcess[bytes]:
    media_command = [resolve_executable("ffmpeg"), *FFMPEG_FLAGS]
    for parameter in parameters:
        if parameter == "-i":
            media_command.extend(("-protocol_whitelist", LOCAL_PROTOCOLS))
        media_command.append(str(parameter))
    # Only local sources and pipes are permitted, including for playlists.
    return subprocess.run(media_command, check=True, stdout=subprocess.PIPE if capture else None)  # noqa: S603


def probe_media_duration(video_path: pathlib.Path) -> float:
    return float(
        subprocess.check_output(  # noqa: S603
            [
                resolve_executable("ffprobe"),
                "-v",
                "error",
                "-protocol_whitelist",
                LOCAL_PROTOCOLS,
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(video_path),
            ],
            text=True,
        ).strip(),
    )


def encode_image_frames(video_path: pathlib.Path, raw_frames: collections.abc.Iterable[bytes]) -> None:
    media_command = [
        resolve_executable("ffmpeg"),
        *FFMPEG_FLAGS,
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        f"{settings.FRAME_WIDTH}x{settings.FRAME_HEIGHT}",
        "-framerate",
        str(settings.FRAME_RATE),
        "-protocol_whitelist",
        LOCAL_PROTOCOLS,
        "-i",
        "pipe:0",
        "-an",
        *settings.VIDEO_OPTIONS,
        str(video_path),
    ]
    with subprocess.Popen(media_command, stdin=subprocess.PIPE) as encoder_process:  # noqa: S603
        if encoder_process.stdin is None:
            raise RuntimeError("FFmpeg did not open its frame pipe.")
        with encoder_process.stdin as input_stream:
            for picture_bytes in raw_frames:
                input_stream.write(picture_bytes)
        if encoder_process.wait() != 0:
            raise RuntimeError(f"FFmpeg could not encode {video_path.name}.")


def normalize_narration(source_path: pathlib.Path, destination_path: pathlib.Path) -> None:
    run_media_command(
        "-i",
        source_path,
        "-af",
        settings.VOICE_FILTER,
        "-ar",
        settings.SAMPLE_RATE,
        "-ac",
        1,
        destination_path,
    )
