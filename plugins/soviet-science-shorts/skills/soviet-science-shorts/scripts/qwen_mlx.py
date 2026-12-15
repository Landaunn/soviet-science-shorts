"""Optional local Qwen3-TTS adapter for Apple Silicon."""

import os
import pathlib
import subprocess
import sys
import tempfile

from retrograd_runtime import local_files, media_tools, voice_arguments


def synthesize_voice_request(voice_request: voice_arguments.VoiceRequest) -> None:
    # The rest of the skill and --help also run where MLX is unavailable.
    import mlx.core  # noqa: PLC0415
    import mlx_audio.tts.generate  # noqa: PLC0415
    import mlx_audio.tts.utils  # noqa: PLC0415

    mlx.core.random.seed(voice_request.seed)
    voice_model = mlx_audio.tts.utils.load_model(str(voice_request.model_directory))
    voice_request.output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sss-qwen-", dir=voice_request.output_path.parent) as temporary_directory:
        mlx_audio.tts.generate.generate_audio(
            model=voice_model,
            text=voice_request.narration_text,
            lang_code=voice_arguments.RUSSIAN_LANGUAGE,
            ref_audio=str(voice_request.reference_file),
            ref_text=voice_request.reference_text,
            output_path=temporary_directory,
            file_prefix="voice",
            join_audio=True,
            temperature=voice_arguments.SYNTHESIS_TEMPERATURE,
            max_tokens=voice_arguments.MAX_OUTPUT_TOKENS,
            verbose=False,
        )
        temporary_path = pathlib.Path(temporary_directory)
        normalized = temporary_path / "normalized.wav"
        media_tools.normalize_narration(temporary_path / "voice.wav", normalized)
        local_files.publish_local_file(normalized, voice_request.output_path)


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    try:
        synthesize_voice_request(voice_arguments.load_voice_request(__doc__))
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Qwen MLX: {error}")
