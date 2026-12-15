"""Optional local adapter for a pinned meter2 detector and a local Russian CTC encoder."""

import collections.abc
import importlib
import importlib.util
import json
import os
import pathlib
import typing

from retrograd_runtime import local_files


Judge = collections.abc.Callable[[str, str], list[dict[str, object]]]
METER_HASH: typing.Final = "f02ec38a3798a3253a31dc7c1820d9fb27e41572f7b41c3a4aff30dc36797fd9"
HEAD_HASH: typing.Final = "323ffe740d6dd27f5aff63f1d767c596650399a7e7d544a2937cdb51cec21253"


def load_detector(meter_folder: pathlib.Path, encoder_folder: pathlib.Path) -> Judge:
    source = meter_folder / "meter2.py"
    head = meter_folder / "head.pt"
    for path, digest in ((source, METER_HASH), (head, HEAD_HASH)):
        if local_files.fingerprint_local_file(path) != digest:
            raise ValueError(f"Unexpected {path.name}. Use the detector revision in references/voices.md.")
    if not (encoder_folder / "model.safetensors").is_file():
        raise ValueError("Provide a local wav2vec2 folder with model.safetensors.")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TORCH_FORCE_WEIGHTS_ONLY_LOAD="1")
    os.environ["METER2_DEVICE"] = "cpu"
    os.environ.setdefault("METER2_THREADS", "4")
    specification = importlib.util.spec_from_file_location("meter2", source)
    if specification is None or specification.loader is None:
        raise ImportError("Cannot load meter2.")
    meter = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(meter)
    transformers = importlib.import_module("transformers")
    # Preload all three objects. The detector otherwise tries to fetch vocab.json from a model hub.
    models = meter._Models  # noqa: SLF001
    models.ctc = transformers.Wav2Vec2ForCTC.from_pretrained(
        encoder_folder, local_files_only=True, use_safetensors=True
    ).eval()
    models.proc = transformers.Wav2Vec2FeatureExtractor.from_pretrained(encoder_folder, local_files_only=True)
    models.vocab = json.loads(local_files.read_utf8_file(encoder_folder / "vocab.json"))
    meter.load_head(str(head))

    def judge(wave_path: str, plain_text: str) -> list[dict[str, object]]:
        return typing.cast("list[dict[str, object]]", meter.judge_file(wave_path, plain_text, head=str(head)))

    return judge
