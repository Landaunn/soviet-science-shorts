"""Codex MCP adapter for a configured, local Qwen narration provider."""

import argparse
import asyncio
import contextlib
import dataclasses
import json
import os
import pathlib
import shutil
import signal
import tempfile
import typing
import wave

from mcp.server.fastmcp import FastMCP


Speaker = typing.Literal["khmara", "levitan"]
NARRATION_LIMIT: typing.Final = 400
MAXIMUM_SEED: typing.Final = 2**32 - 1
VOICE_TIMEOUT_SECONDS: typing.Final = 300
TAKE_FILENAME: typing.Final = "take.json"
NARRATION_FILENAME: typing.Final = "narration.wav"
TEMP_PREFIX: typing.Final = ".render-"


@typing.final
class VoiceServerArguments(argparse.Namespace):
    output_dir: pathlib.Path
    provider: list[str]


@typing.final
class TakeResult(typing.TypedDict):
    voice: Speaker
    take: str


@typing.final
@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class VoiceProviderSettings:
    output_directory: pathlib.Path
    provider_command: tuple[str, ...]


def parse_server_arguments() -> VoiceProviderSettings:
    argument_parser = argparse.ArgumentParser(description=__doc__)
    argument_parser.add_argument("--output-dir", type=pathlib.Path, required=True)
    argument_parser.add_argument("--provider", nargs=argparse.REMAINDER, required=True)
    arguments = argument_parser.parse_args(namespace=VoiceServerArguments())
    output_directory = arguments.output_dir.resolve()
    if not output_directory.is_dir():
        argument_parser.error("--output-dir must be an existing directory")
    if not arguments.provider:
        argument_parser.error("--provider must start with an absolute executable path")
    executable = pathlib.Path(arguments.provider[0])
    if not executable.is_absolute() or not executable.is_file():
        argument_parser.error("--provider must start with an existing absolute executable path")
    return VoiceProviderSettings(output_directory=output_directory, provider_command=tuple(arguments.provider))


async def terminate_voice_process(voice_process: asyncio.subprocess.Process) -> None:
    if voice_process.returncode is not None:
        return
    if os.name == "posix":
        with contextlib.suppress(ProcessLookupError):
            os.killpg(voice_process.pid, signal.SIGKILL)
    elif os.name == "nt":
        taskkill_path = shutil.which("taskkill")
        if taskkill_path:
            tree_terminator = await asyncio.create_subprocess_exec(
                taskkill_path,
                "/PID",
                str(voice_process.pid),
                "/T",
                "/F",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await tree_terminator.wait()
    if voice_process.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            voice_process.kill()
    await voice_process.wait()


async def run_voice_provider(
    settings: VoiceProviderSettings,
    voice: Speaker,
    narration_text: str,
    output_path: pathlib.Path,
    seed: int | None,
) -> None:
    # Omit the option for providers using the original voice/text/output contract.
    seed_options = () if seed is None else ("--seed", str(seed))
    voice_process = await asyncio.create_subprocess_exec(
        *settings.provider_command,
        *seed_options,
        "--voice",
        voice,
        "--text",
        narration_text,
        "--output",
        str(output_path),
        env={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
        start_new_session=os.name == "posix",
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        return_code = await asyncio.wait_for(voice_process.wait(), timeout=VOICE_TIMEOUT_SECONDS)
    except asyncio.TimeoutError as error:
        await terminate_voice_process(voice_process)
        raise RuntimeError(f"Voice synthesis exceeded {VOICE_TIMEOUT_SECONDS} seconds. Split the shot.") from error
    except asyncio.CancelledError:
        await terminate_voice_process(voice_process)
        raise
    if return_code or not output_path.is_file():
        raise RuntimeError(f"Local Qwen provider failed ({return_code}). Check its installation.")


def publish_voice_take(
    stage_path: pathlib.Path, published_path: pathlib.Path, voice: Speaker, narration: str, seed: int | None
) -> TakeResult:
    audio_path = stage_path / NARRATION_FILENAME
    try:
        with wave.open(str(audio_path), "rb") as wave_input:
            frame_count = wave_input.getnframes()
    except (EOFError, wave.Error) as error:
        raise ValueError("The voice provider returned an invalid WAV.") from error
    if not frame_count:
        raise ValueError("The voice provider returned an empty WAV.")
    record: dict[str, str | int] = {"voice": voice, "text": narration, "audio": audio_path.name}
    if seed is not None:
        record["seed"] = seed
    metadata = json.dumps(record, ensure_ascii=False)
    (stage_path / TAKE_FILENAME).write_text(metadata + "\n", encoding="utf-8")
    stage_path.rename(published_path)
    return {"voice": voice, "take": str(published_path / TAKE_FILENAME)}


def run_voice_server() -> None:
    settings = parse_server_arguments()
    mcp_server = FastMCP("Ретрограднаучфильм · озвучка")
    provider_lock = asyncio.Lock()

    @mcp_server.tool()
    async def synthesize_shot(text: str, voice: Speaker = "khmara", seed: int | None = None) -> TakeResult:
        """Narrate a Russian shot locally. Omit seed normally. Use 113 or 203 for retakes with the same voice."""
        narration = text.strip()
        if seed is not None and not 0 <= seed <= MAXIMUM_SEED:
            raise ValueError("Use an unsigned 32-bit seed.")
        if not narration or len(narration) > NARRATION_LIMIT or "\x00" in narration:
            raise ValueError(f"Provide 1 to {NARRATION_LIMIT} characters of final narration.")
        async with provider_lock:
            with tempfile.TemporaryDirectory(prefix=TEMP_PREFIX, dir=settings.output_directory) as scratch_directory:
                stage_path = pathlib.Path(scratch_directory)
                await run_voice_provider(settings, voice, narration, stage_path / NARRATION_FILENAME, seed)
                published_path = settings.output_directory / stage_path.name.replace(TEMP_PREFIX, "take-", 1)
                return publish_voice_take(stage_path, published_path, voice, narration, seed)

    mcp_server.run()


if __name__ == "__main__":
    run_voice_server()
