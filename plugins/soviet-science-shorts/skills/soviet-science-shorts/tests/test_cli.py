import array
import json
import os
import pathlib
import shutil
import subprocess
import sys
import typing
import uuid
import wave

import pytest
from retrograd_runtime import audio_tracks, settings


RUNTIME_ROOT: typing.Final = pathlib.Path(__file__).resolve().parents[1]
RENDERER: typing.Final = RUNTIME_ROOT / "scripts/studio.py"
ADAPTERS: typing.Final = ("qwen_mlx.py", "qwen_torch.py", "voice_mcp.py", "stress.py")
MINIMUM_EPISODE_SECONDS: typing.Final = 90
SAMPLE_RATE: typing.Final = 48_000
AUDIO_PRECISION: typing.Final = 2
SAMPLE_AMPLITUDE: typing.Final = 1200
SAMPLE_PAIRS: typing.Final = SAMPLE_RATE // 6
VIDEO_DIMENSIONS: typing.Final = (960, 720, "4:3")
TEST_TIMEOUT: typing.Final = 40
EPISODE_SCHEMA: typing.Final = 1


def run_python(arguments: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
    use_coverage = os.environ.get("RETROGRAD_TEST_COVERAGE") == "1"
    if use_coverage:
        command = [sys.executable, "-m", "coverage", "run", "--parallel-mode", *arguments]
    else:
        command = [sys.executable, *arguments]
    return subprocess.run(command, capture_output=True, encoding="utf-8", timeout=TEST_TIMEOUT, check=False)  # noqa: S603


def write_json_file(destination: pathlib.Path, document: dict[str, object]) -> None:
    destination.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")


def create_voice_recording(destination: pathlib.Path, silent: bool = False) -> None:
    amplitude = 0 if silent else SAMPLE_AMPLITUDE
    waveform = array.array("h", [amplitude, -amplitude]) * SAMPLE_PAIRS
    if sys.byteorder == "big":
        waveform.byteswap()
    with wave.open(str(destination), "wb") as recording:
        recording.setparams((1, AUDIO_PRECISION, SAMPLE_RATE, 0, "NONE", "not compressed"))
        recording.writeframes(waveform.tobytes())


def create_project_folder(parent: pathlib.Path) -> pathlib.Path:
    folder = parent / "Тестовый выпуск и пробелы"
    folder.mkdir()
    return folder


def build_episode_document(voice_mode: str, shot: dict[str, object]) -> dict[str, object]:
    return {
        "version": EPISODE_SCHEMA,
        "title": f"Проверка {uuid.uuid4()}",
        "voice": voice_mode,
        "opener": "none",
        "outro": False,
        "music": "none",
        "shots": [shot],
    }


def probe_streams(video_path: pathlib.Path) -> list[dict[str, object]]:
    probe = shutil.which("ffprobe")
    assert probe is not None
    content = subprocess.check_output(  # noqa: S603
        [
            probe,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height,display_aspect_ratio",
            "-of",
            "json",
            str(video_path),
        ],
        encoding="utf-8",
        timeout=TEST_TIMEOUT,
    )
    return typing.cast("list[dict[str, object]]", json.loads(content)["streams"])


def test_should_find_render_dependencies() -> None:
    response = run_python((str(RENDERER), "doctor"))

    assert response.returncode == 0, response.stderr
    capabilities = json.loads(response.stdout)
    assert pathlib.Path(capabilities["ffmpeg"]).is_file()
    assert pathlib.Path(capabilities["ffprobe"]).is_file()
    assert capabilities["pillow"] is True
    assert capabilities["libx264"] is True
    assert capabilities["default_music"] == "observatory"
    assert capabilities["music_available"] == {"observatory": True, "workshop": True, "newsreel": True}


@pytest.mark.parametrize("preset", [None, "workshop", "newsreel"])
def test_should_hear_the_bundled_track_after_narration(tmp_path: pathlib.Path, preset: str | None) -> None:
    recording = tmp_path / "voice.wav"
    create_voice_recording(recording)
    episode = tmp_path / "episode.json"
    spec = build_episode_document(
        "file",
        {"title": "Проверка", "narration": "Опыт.", "voice_file": recording.name, "seconds": 2},
    )
    if preset is None:
        del spec["music"]
    else:
        spec["music"] = preset
    write_json_file(episode, spec)
    output = tmp_path / "film.mp4"

    result = run_python((str(RENDERER), "render", str(episode), "--output", str(output)))

    assert result.returncode == 0, result.stderr
    # The voice ends before 0.4 s. Only the background should remain after the first second.
    samples = audio_tracks.decode_pcm_samples(output)
    assert max(map(abs, samples[SAMPLE_RATE:])) > settings.MINIMUM_AUDIO_PEAK


@pytest.mark.parametrize("preset", ["observatory", "workshop", "newsreel"])
def test_should_report_a_missing_background_before_synthesis(tmp_path: pathlib.Path, preset: str) -> None:
    # Simulate an incomplete installation with the bundled audio directory missing.
    skill = tmp_path / "studio"
    shutil.copytree(RENDERER.parent, skill / "scripts")
    shutil.copytree(RUNTIME_ROOT / "assets", skill / "assets", ignore=shutil.ignore_patterns("music"))
    episode = tmp_path / "episode.json"
    spec = build_episode_document("khmara", {"title": "Проверка", "narration": "Опыт."})
    if preset == "observatory":
        del spec["music"]
    else:
        spec["music"] = preset
    write_json_file(episode, spec)
    target = tmp_path / "movie.mp4"
    result = run_python((str(skill / "scripts/studio.py"), "render", str(episode), "--output", str(target)))
    assert result.returncode != 0
    assert f"Missing audio for preset '{preset}'" in result.stderr
    assert not target.exists()


@pytest.mark.parametrize("adapter", ADAPTERS)
def test_should_expose_provider_help(adapter: str) -> None:
    response = run_python((str(RUNTIME_ROOT / "scripts" / adapter), "--help"))

    assert response.returncode == 0, response.stderr
    assert "usage:" in response.stdout


@pytest.mark.parametrize(
    ("malformed_shot", "expected_error"),
    [
        ({"graphics": [{"type": []}]}, "unknown type"),
        ({"graphics": [{"type": "label", "at": [1, 0], "text": "Подпись", "color": []}]}, "unknown color"),
        ({"image": "../outside.png"}, "Missing project media"),
        ({"graphics": [{"type": "arrow", "points": [[0, 0], [0, 0]]}]}, "invalid path"),
        ({"voice_text": " "}, "needs nonempty voice_text"),
        ({"stress_text": "Прове́рить."}, "stress_text must match"),
        ({"stress_text": "Проверка"}, "stress_text requires"),
        ({"stress_text": "Пров́ерка"}, "after a vowel"),
        ({"stress_text": "Про́ве́рка"}, "single stress mark"),
    ],
)
def test_should_reject_malformed_projects(
    tmp_path: pathlib.Path,
    malformed_shot: dict[str, object],
    expected_error: str,
) -> None:
    project_path = create_project_folder(tmp_path) / "episode.json"
    shot = {"title": "Движение", "narration": "Проверка", **malformed_shot}
    write_json_file(project_path, build_episode_document("khmara", shot))

    response = run_python((str(RENDERER), "validate", str(project_path)))

    assert response.returncode != 0
    assert expected_error in response.stderr
    assert "Traceback" not in response.stderr


@pytest.mark.parametrize(("silent", "minimum"), [(True, False), (False, True)])
def test_should_preserve_output_on_failed_render(tmp_path: pathlib.Path, silent: bool, minimum: bool) -> None:
    project_folder = create_project_folder(tmp_path)
    voice_path = project_folder / "voice.wav"
    create_voice_recording(voice_path, silent=silent)
    project_path = project_folder / "episode.json"
    output_path = project_folder / "existing.mp4"
    existing_bytes = uuid.uuid4().bytes
    output_path.write_bytes(existing_bytes)
    document = build_episode_document(
        "file",
        {"title": "Модель", "narration": "Смотрим на модель.", "voice_file": voice_path.name},
    )
    if minimum:
        document["min_seconds"] = MINIMUM_EPISODE_SECONDS
    write_json_file(project_path, document)

    response = run_python((str(RENDERER), "render", str(project_path), "--output", str(output_path)))

    assert response.returncode != 0
    assert ("is silent" if silent else "below the 90 s minimum") in response.stderr
    assert output_path.read_bytes() == existing_bytes


def test_should_not_attach_a_take_when_the_cut_is_too_short(tmp_path: pathlib.Path) -> None:
    project = create_project_folder(tmp_path)
    take = tmp_path / "take.json"
    audio = tmp_path / "line.wav"
    create_voice_recording(audio)
    line = "Тестовый дубль"
    write_json_file(take, {"text": line, "voice": "khmara", "audio": audio.name})
    episode = project / "episode.json"
    spec = build_episode_document("khmara", {"title": "Начало", "narration": line})
    spec["min_seconds"] = MINIMUM_EPISODE_SECONDS
    write_json_file(episode, spec)
    before = episode.read_bytes()
    result = run_python(
        (str(RENDERER), "render", str(episode), "--take", str(take), "--output", str(project / "a.mp4"))
    )
    assert result.returncode != 0
    assert "below the 90 s minimum" in result.stderr
    assert episode.read_bytes() == before
    assert list(project.iterdir()) == [episode]


def test_should_never_render_over_the_source_clip(tmp_path: pathlib.Path) -> None:
    clip = tmp_path / "Кадр.mp4"
    contents = uuid.uuid4().bytes
    clip.write_bytes(contents)
    episode = tmp_path / "episode.json"
    write_json_file(
        episode, build_episode_document("khmara", {"title": "Кадр", "narration": "Опыт.", "clip": clip.name})
    )
    response = run_python((str(RENDERER), "render", str(episode), "--silent", "--output", str(clip)))
    assert response.returncode != 0
    assert "overwrite a source clip" in response.stderr
    assert clip.read_bytes() == contents


def test_should_replace_only_the_selected_take(tmp_path: pathlib.Path) -> None:
    directory = create_project_folder(tmp_path)
    episode = directory / "episode.json"
    original = directory / "original.wav"
    create_voice_recording(original, silent=True)
    selected = tmp_path / "new.wav"
    create_voice_recording(selected)
    line = "Новое наблюдение"
    shot = {"title": "Опыт", "narration": line, "voice_file": original.name}
    write_json_file(episode, build_episode_document("levitan", dict(shot)))
    take = tmp_path / "take.json"
    command = (str(RENDERER), "render", str(episode), "--take", str(take), "--output", str(directory / "cut.mp4"))
    write_json_file(take, {"text": "Другой текст", "voice": "levitan", "audio": selected.name})
    assert "does not match" in run_python(command).stderr
    before = original.read_bytes()
    write_json_file(take, {"text": line, "voice": "levitan", "audio": selected.name})
    response = run_python(command)
    assert response.returncode == 0, response.stderr
    saved = json.loads(episode.read_text(encoding="utf-8"))["shots"][0]["voice_file"]
    assert (directory / saved).read_bytes() == selected.read_bytes()
    assert original.read_bytes() == before


@pytest.mark.parametrize("adapter", ["qwen_mlx.py", "qwen_torch.py"])
def test_should_protect_the_voice_reference(tmp_path: pathlib.Path, adapter: str) -> None:
    config = tmp_path / "voices.json"
    reference = tmp_path / "voice.wav"
    create_voice_recording(reference)
    write_json_file(config, {"model": ".", "voices": {"khmara": {"audio": reference.name, "transcript": "Голос."}}})
    result = run_python(
        (
            str(RENDERER.with_name(adapter)),
            "--config",
            str(config),
            "--voice",
            "khmara",
            "--text",
            "Проба.",
            "--output",
            str(reference),
        )
    )
    assert result.returncode != 0
    assert "different from the voice reference" in result.stderr


@pytest.mark.parametrize("speech_override", [False, True])
def test_should_render_local_take_into_portable_video(tmp_path: pathlib.Path, speech_override: bool) -> None:
    project_folder = create_project_folder(tmp_path)
    voice_path = tmp_path / "take.wav"
    create_voice_recording(voice_path)
    manifest_path = tmp_path / "take.json"
    narration = f"Опыт номер {uuid.uuid4().hex}."
    stress_example = "Дверной замо́к показан на схеме."
    spoken_text = f"{narration} {stress_example}" if speech_override else narration
    project_path = project_folder / "episode.json"
    episode = build_episode_document(
        "khmara",
        {
            "title": "Модель работает",
            "narration": narration,
            **({"voice_text": spoken_text} if speech_override else {}),
            "graphics": [
                {"type": "label", "at": [0.1, 0.2], "text": "Схема"},
                {"type": "arrow", "points": [[0.1, 0.5], [0.8, 0.5]], "color": "hot"},
            ],
        },
    )
    if speech_override:
        episode["signal"] = "classic"
    write_json_file(project_path, episode)
    output_path = project_folder / "Мой фильм.mp4"

    arguments = (
        str(RENDERER),
        "render",
        str(project_path),
        "--take",
        str(manifest_path),
        "--output",
        str(output_path),
    )
    if speech_override:
        write_json_file(manifest_path, {"text": narration, "voice": "khmara", "audio": voice_path.name})
        stale_take = run_python(arguments)
        assert stale_take.returncode != 0
        assert "Missing a matching khmara take" in stale_take.stderr
        assert not output_path.exists()
    write_json_file(manifest_path, {"text": spoken_text, "voice": "khmara", "audio": voice_path.name})
    rendered = run_python(arguments)

    assert rendered.returncode == 0, rendered.stderr
    saved_shot = json.loads(project_path.read_text(encoding="utf-8"))["shots"][0]
    assert saved_shot["narration"] == narration
    assert saved_shot.get("voice_text", narration) == spoken_text
    expected_signal = "classic" if speech_override else "vhs-plus"
    assert json.loads(project_path.read_text(encoding="utf-8"))["signal"] == expected_signal
    assert (project_folder / saved_shot["voice_file"]).read_bytes() == voice_path.read_bytes()
    video, audio = probe_streams(output_path)
    assert video["codec_type"] == "video"
    assert (video["width"], video["height"], video["display_aspect_ratio"]) == VIDEO_DIMENSIONS
    assert audio["codec_type"] == "audio"


def test_should_reject_unknown_signal(tmp_path: pathlib.Path) -> None:
    project = tmp_path / "episode.json"
    document = build_episode_document("khmara", {"title": "Свет", "narration": "Опыт."})
    document["signal"] = "unknown"
    write_json_file(project, document)
    response = run_python((str(RENDERER), "validate", str(project)))
    assert response.returncode != 0
    assert "signal vhs-plus, vhs or classic" in response.stderr


def test_should_compare_variants_without_replacing_the_original(tmp_path: pathlib.Path) -> None:
    project = tmp_path / "episode.json"
    text = "Замок и замок."
    marked = "За́мок и замо́к."  # noqa: RUF001
    shot: dict[str, object] = {"title": "Слова", "narration": text, "stress_text": marked}
    write_json_file(project, build_episode_document("khmara", shot))
    before = project.read_bytes()
    options: list[str] = []
    for index, variant in enumerate((text, "Замок и замОк.")):
        recording = tmp_path / f"{index}.wav"
        create_voice_recording(recording)
        manifest = tmp_path / f"{index}.json"
        write_json_file(manifest, {"voice": "khmara", "text": variant, "audio": recording.name})
        options.extend(("--take", str(manifest)))
    command = (str(RENDERER.with_name("stress.py")), str(project), "--shot", "1")
    response = run_python((*command, *options))
    assert response.returncode == 0, response.stderr
    first, second = json.loads(response.stdout)
    assert first["mode"] == "manual"
    assert first["audio"] != second["audio"]
    assert first["words"][0]["alternative"] == "ЗАмок и замок."
    assert second["words"][1]["alternative"] == "Замок и замОк."
    assert second["words"][1]["status"] == "uncertain"
    write_json_file(manifest, {"voice": "levitan", "text": text, "audio": recording.name})
    assert run_python((*command, *options)).returncode != 0
    write_json_file(manifest, {"voice": "khmara", "text": text, "audio": recording.name})
    response = run_python((str(RENDERER), "render", str(project), *options, "--output", str(tmp_path / "out.mp4")))
    assert "only the accepted take" in response.stderr
    assert project.read_bytes() == before
