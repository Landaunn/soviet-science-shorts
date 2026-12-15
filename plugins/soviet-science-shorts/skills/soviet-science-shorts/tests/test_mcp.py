import asyncio
import json
import pathlib
import sys
import typing
import uuid
import wave

import mcp
import mcp.client.stdio


VOICE_ENTRYPOINT: typing.Final = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "voice_mcp.py"
VOICE_TIMEOUT: typing.Final = 25
SAMPLE_RATE: typing.Final = 48_000
AUDIO_PRECISION: typing.Final = 2
WAVEFORM: typing.Final = bytes.fromhex("800180fe") * 1024
PROVIDER_SCRIPT: typing.Final = """import shutil
import sys
from pathlib import Path
parameters = sys.argv[2:]
if '--seed' in parameters:
    assert parameters[parameters.index('--seed') + 1] == '113'
elif parameters[parameters.index('--text') + 1].startswith('Вариант'):
    raise ValueError('Missing seed')
target = Path(parameters[parameters.index('--output') + 1])
shutil.copyfile(Path(sys.argv[1]), target)
"""


async def synthesize_from_local_provider(
    staging_folder: pathlib.Path,
    raw_wave: pathlib.Path,
    fake_provider: pathlib.Path,
    narration_text: str,
) -> pathlib.Path:
    parameters = mcp.StdioServerParameters(
        command=sys.executable,
        args=[
            "-I",
            str(VOICE_ENTRYPOINT),
            "--output-dir",
            str(staging_folder),
            "--provider",
            sys.executable,
            str(fake_provider),
            str(raw_wave),
        ],
    )
    async with (
        mcp.client.stdio.stdio_client(parameters) as (read_stream, write_stream),
        mcp.ClientSession(
            read_stream,
            write_stream,
        ) as session,
    ):
        await session.initialize()
        rejected = await session.call_tool("synthesize_shot", {"voice": "khmara", "text": " "})
        assert rejected.isError
        bad_seed = await session.call_tool("synthesize_shot", {"text": narration_text, "seed": -1})
        assert bad_seed.isError
        assert not list(staging_folder.iterdir())
        retake = await session.call_tool("synthesize_shot", {"text": "Вариант", "seed": 113})
        assert not retake.isError, retake.content
        (retake_path,) = staging_folder.glob("*/take.json")
        retake_data = json.loads(retake_path.read_text(encoding="utf-8"))
        assert retake_data == {"text": "Вариант", "voice": "khmara", "seed": 113, "audio": "narration.wav"}
        response = await session.call_tool("synthesize_shot", {"voice": "levitan", "text": narration_text})
        assert not response.isError, response.content
        payload = response.structuredContent
        if payload is None:
            content, *_ = response.content
            assert content.type == "text"
            payload = json.loads(content.text)
        assert payload["voice"] == "levitan"
        return pathlib.Path(payload["take"])


def test_should_publish_complete_narration_through_mcp(tmp_path: pathlib.Path) -> None:
    staging_folder = tmp_path / "Голосовые дубли"
    staging_folder.mkdir()
    raw_wave = tmp_path / "Исходная речь.wav"
    with wave.open(str(raw_wave), "wb") as recording:
        recording.setparams((1, AUDIO_PRECISION, SAMPLE_RATE, 0, "NONE", "not compressed"))
        recording.writeframes(WAVEFORM)
    fake_provider = tmp_path / "test_provider.py"
    fake_provider.write_text(PROVIDER_SCRIPT, encoding="utf-8")
    narration_text = f"Опыт {uuid.uuid4().hex}."

    manifest_path = asyncio.run(
        asyncio.wait_for(
            synthesize_from_local_provider(staging_folder, raw_wave, fake_provider, narration_text),
            VOICE_TIMEOUT,
        ),
    )

    assert manifest_path.is_relative_to(staging_folder)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["text"] == narration_text
    assert (manifest_path.parent / manifest["audio"]).read_bytes() == raw_wave.read_bytes()
