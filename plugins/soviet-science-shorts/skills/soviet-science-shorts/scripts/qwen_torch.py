"""Optional local Qwen3-TTS adapter for PyTorch hosts."""

import os
import pathlib
import subprocess
import sys
import tempfile

from retrograd_runtime import local_files, media_tools, voice_arguments


def synthesize_voice_request(voice_request: voice_arguments.VoiceRequest) -> None:
    # PyTorch is optional and its GPU runtime is initialized only here.
    import qwen_tts  # noqa: PLC0415
    import soundfile  # noqa: PLC0415
    import torch  # noqa: PLC0415

    has_cuda = torch.cuda.is_available()
    device_name = voice_request.device_name or ("cuda:0" if has_cuda else "cpu")
    if device_name != "cpu" and not (device_name.startswith("cuda:") and has_cuda):
        raise ValueError("Use cpu or an available CUDA device.")
    torch.manual_seed(voice_request.seed)
    audio_dtype = torch.float32 if device_name == "cpu" else torch.float16
    voice_model = qwen_tts.Qwen3TTSModel.from_pretrained(
        str(voice_request.model_directory),
        device_map=device_name,
        dtype=audio_dtype,
        attn_implementation="eager",
        local_files_only=True,
    )
    voice_takes, sample_rate = voice_model.generate_voice_clone(
        text=voice_request.narration_text,
        language=voice_arguments.RUSSIAN_LANGUAGE,
        ref_audio=str(voice_request.reference_file),
        ref_text=voice_request.reference_text,
        temperature=voice_arguments.SYNTHESIS_TEMPERATURE,
    )
    if not voice_takes:
        raise ValueError("Qwen returned no narration audio.")
    voice_samples, *_ = voice_takes
    voice_request.output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sss-qwen-", dir=voice_request.output_path.parent) as temporary_directory:
        temporary_path = pathlib.Path(temporary_directory)
        raw_voice, normalized = temporary_path / "raw.wav", temporary_path / "normalized.wav"
        soundfile.write(raw_voice, voice_samples, sample_rate)
        media_tools.normalize_narration(raw_voice, normalized)
        local_files.publish_local_file(normalized, voice_request.output_path)


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    try:
        synthesize_voice_request(voice_arguments.load_voice_request(__doc__))
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Qwen PyTorch: {error}")
