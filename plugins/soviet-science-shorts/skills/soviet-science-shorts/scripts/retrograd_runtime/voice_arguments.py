import argparse
import dataclasses
import pathlib
import typing

from retrograd_runtime import episode_files, episode_types


SUPPORTED_SPEAKERS: typing.Final = ("khmara", "levitan")
RUSSIAN_LANGUAGE: typing.Final = "Russian"
SYNTHESIS_SEED: typing.Final = 62
MAXIMUM_SEED: typing.Final = 2**32 - 1
SYNTHESIS_TEMPERATURE: typing.Final = 0.56
MAX_OUTPUT_TOKENS: typing.Final = 330


@typing.final
class VoiceArguments(argparse.Namespace):
    config: pathlib.Path
    voice: episode_types.Speaker
    text: str
    output: pathlib.Path
    seed: int


@typing.final
@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class VoiceRequest:
    output_path: pathlib.Path
    model_directory: pathlib.Path
    reference_file: pathlib.Path
    reference_text: str
    narration_text: str
    device_name: str | None
    seed: int


def load_voice_request(description: str | None = None) -> VoiceRequest:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--config", type=pathlib.Path, required=True)
    parser.add_argument("--voice", choices=SUPPORTED_SPEAKERS, required=True)
    parser.add_argument("--text", required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    parser.add_argument("--seed", type=int, default=SYNTHESIS_SEED, help="Change only for an alternate take.")
    arguments = parser.parse_args(namespace=VoiceArguments())
    if not 0 <= arguments.seed <= MAXIMUM_SEED:
        parser.error("Use an unsigned 32-bit seed.")
    configuration = episode_files.parse_json_object(arguments.config)
    voices = configuration.get("voices")
    reference = voices.get(arguments.voice) if isinstance(voices, dict) else None
    if not isinstance(reference, dict):
        parser.error(f"Configure a local reference for {arguments.voice}.")
    model_name = configuration.get("model")
    audio_name = reference.get("audio")
    transcript = reference.get("transcript")
    narration = arguments.text.strip()
    device_name = configuration.get("device")
    if (
        not isinstance(model_name, str)
        or not model_name.strip()
        or not isinstance(audio_name, str)
        or not audio_name.strip()
    ):
        parser.error("Configure a local Qwen3-TTS Base model and a local voice reference.")
    if not isinstance(transcript, str) or not transcript.strip() or not narration:
        parser.error("Narration and reference transcript must contain text.")
    if device_name is not None and not isinstance(device_name, str):
        parser.error("device must be a string.")
    configuration_folder = arguments.config.resolve().parent
    model_directory = (configuration_folder / model_name).resolve()
    reference_file = (configuration_folder / audio_name).resolve()
    if not model_directory.is_dir() or not reference_file.is_file():
        parser.error("Configure a local Qwen3-TTS Base model and a local voice reference.")
    output_path = arguments.output.resolve()
    if output_path.suffix.lower() != ".wav":
        parser.error("Output must use the .wav extension.")
    if output_path == reference_file or (output_path.exists() and output_path.samefile(reference_file)):
        parser.error("Choose an output different from the voice reference.")
    return VoiceRequest(
        output_path=output_path,
        model_directory=model_directory,
        reference_file=reference_file,
        reference_text=transcript.strip(),
        narration_text=narration,
        device_name=device_name,
        seed=arguments.seed,
    )
