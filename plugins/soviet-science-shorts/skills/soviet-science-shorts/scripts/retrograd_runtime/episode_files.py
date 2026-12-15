import json
import pathlib
import typing

from retrograd_runtime import episode_types, local_files, settings, stress_review


EPISODE_SCHEMA: typing.Final = 1
GRAPHIC_KINDS: typing.Final = frozenset({"box", "ellipse", "line", "arrow", "flow", "label"})
VOICE_MODES: typing.Final = frozenset({"khmara", "levitan", "system", "file"})
REQUIRED_SHOT_TEXT: typing.Final = ("title", "narration")
SHOT_MEDIA_KEYS: typing.Final = ("image", "clip", "voice_file")
POINT_COMPONENTS: typing.Final = 2
BOUNDS_COMPONENTS: typing.Final = 4
MIN_STROKE: typing.Final = 1
MAX_STROKE: typing.Final = 24
MIN_LABEL_SIZE: typing.Final = 12
MAX_LABEL_SIZE: typing.Final = 72
DEFAULT_LABEL_SIZE: typing.Final = 28
DEFAULT_STROKE: typing.Final = 2
MIN_FLOW_SPEED: typing.Final = 0.05
MAX_FLOW_SPEED: typing.Final = 5
DEFAULT_FLOW_SPEED: typing.Final = 0.6
DEFAULT_FLOW_DOTS: typing.Final = 4
MAX_FLOW_DOTS: typing.Final = 24
MIN_SHOT_SECONDS: typing.Final = 0.5
MAX_SHOT_SECONDS: typing.Final = 120
MAX_SHOT_ZOOM: typing.Final = 1.15
PRESETS: typing.Final = typing.cast(
    "episode_types.Presets", json.loads(local_files.read_utf8_file(settings.ASSET_DIRECTORY / "presets.json"))
)


def require_valid(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parse_json_object(file_path: pathlib.Path) -> dict[str, object]:
    document: object = json.loads(local_files.read_utf8_file(file_path))
    if not isinstance(document, dict):
        raise TypeError(f"{file_path.name} must contain a JSON object.")
    return typing.cast("dict[str, object]", document)


def is_number_in_range(value: object, lower: float, upper: float) -> typing.TypeGuard[float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and lower <= value <= upper


def has_coordinates(values: object, component_count: int) -> typing.TypeGuard[list[float]]:
    return (
        isinstance(values, list)
        and len(values) == component_count
        and all(is_number_in_range(component, 0, 1) for component in values)
    )


def validate_graphic_shape(graphic: dict[str, object], shot_label: str) -> None:
    if graphic.get("type") in ("box", "ellipse"):
        box_bounds = graphic.get("bounds")
        if not has_coordinates(box_bounds, BOUNDS_COMPONENTS):
            raise ValueError(f"{shot_label} has invalid bounds.")
        left_edge, top_edge, right_edge, bottom_edge = box_bounds
        require_valid(left_edge < right_edge and top_edge < bottom_edge, f"{shot_label} has invalid bounds.")
        return
    if graphic.get("type") == "label":
        word_label = graphic.get("text")
        require_valid(
            has_coordinates(graphic.get("at"), POINT_COMPONENTS)
            and isinstance(word_label, str)
            and word_label.strip()
            and is_number_in_range(graphic.get("size", DEFAULT_LABEL_SIZE), MIN_LABEL_SIZE, MAX_LABEL_SIZE),
            f"{shot_label} needs a position, readable size and text.",
        )
        return
    path_points = graphic.get("points")
    require_valid(
        isinstance(path_points, list)
        and all(has_coordinates(path_point, POINT_COMPONENTS) for path_point in path_points)
        and len({tuple(path_point) for path_point in path_points}) >= POINT_COMPONENTS,
        f"{shot_label} has an invalid path.",
    )


def validate_graphic(raw_graphic: object, shot_label: str) -> None:
    if not isinstance(raw_graphic, dict):
        raise TypeError(f"{shot_label} must be an object.")
    graphic = typing.cast("dict[str, object]", raw_graphic)
    graphic_kind = graphic.get("type")
    require_valid(isinstance(graphic_kind, str) and graphic_kind in GRAPHIC_KINDS, f"{shot_label} has an unknown type.")
    for color_field in ("color", "fill"):
        if color_field in graphic:
            color_name = graphic.get(color_field)
            require_valid(
                isinstance(color_name, str) and color_name in settings.INK_COLORS,
                f"{shot_label} has an unknown {color_field}.",
            )
    cue_start_time, cue_end_time = graphic.get("start", 0), graphic.get("end", 1)
    require_valid(
        is_number_in_range(cue_start_time, 0, 1) and is_number_in_range(cue_end_time, cue_start_time, 1),
        f"{shot_label} has an invalid cue.",
    )
    require_valid(
        is_number_in_range(graphic.get("width", DEFAULT_STROKE), MIN_STROKE, MAX_STROKE),
        f"{shot_label} has an invalid width.",
    )
    validate_graphic_shape(graphic, shot_label)
    if graphic_kind == "flow":
        dot_count = graphic.get("count", DEFAULT_FLOW_DOTS)
        require_valid(
            is_number_in_range(graphic.get("speed", DEFAULT_FLOW_SPEED), MIN_FLOW_SPEED, MAX_FLOW_SPEED)
            and type(dot_count) is int
            and 1 <= dot_count <= MAX_FLOW_DOTS,
            f"{shot_label} has invalid flow settings.",
        )


def validate_shot(raw_shot: object, shot_label: str, project_folder: pathlib.Path, voice_mode: object) -> None:
    if not isinstance(raw_shot, dict):
        raise TypeError(f"{shot_label} must be an object.")
    shot_data = typing.cast("dict[str, object]", raw_shot)
    for required_field in REQUIRED_SHOT_TEXT:
        field_value = shot_data.get(required_field)
        require_valid(isinstance(field_value, str) and field_value.strip(), f"{shot_label} needs {required_field}.")
    if "voice_text" in shot_data:
        voice_text = shot_data["voice_text"]
        require_valid(isinstance(voice_text, str) and voice_text.strip(), f"{shot_label} needs nonempty voice_text.")
    if "stress_text" in shot_data:
        spoken = str(shot_data.get("voice_text", shot_data["narration"]))
        stress_review.validate_marks(shot_data["stress_text"], spoken, shot_label)
    require_valid(isinstance(shot_data.get("caption", ""), str), f"{shot_label} needs a text caption.")
    require_valid(
        is_number_in_range(shot_data.get("seconds", 1), MIN_SHOT_SECONDS, MAX_SHOT_SECONDS),
        f"{shot_label} duration must be {MIN_SHOT_SECONDS} to {MAX_SHOT_SECONDS} s.",
    )
    require_valid(is_number_in_range(shot_data.get("zoom", 1), 1, MAX_SHOT_ZOOM), f"{shot_label} has an invalid zoom.")
    require_valid(not ("image" in shot_data and "clip" in shot_data), f"{shot_label} accepts one image or clip.")
    require_valid(voice_mode != "file" or "voice_file" in shot_data, f"{shot_label} needs voice_file.")
    for media_field in SHOT_MEDIA_KEYS:
        if media_field in shot_data:
            local_files.resolve_project_media(project_folder, shot_data.get(media_field))
    overlay_graphics = shot_data.get("graphics", [])
    if not isinstance(overlay_graphics, list) or ("clip" in shot_data and overlay_graphics):
        raise ValueError(f"{shot_label} needs a graphics list. Clip overlays belong in the source clip.")
    for raw_graphic in overlay_graphics:
        validate_graphic(raw_graphic, shot_label)


def load_episode(file_path: pathlib.Path) -> episode_types.Episode:
    episode_data = parse_json_object(file_path)
    episode_title = episode_data.get("title")
    episode_version = episode_data.get("version")
    require_valid(type(episode_version) is int and episode_version == EPISODE_SCHEMA, "Use episode version 1.")
    require_valid(isinstance(episode_title, str) and episode_title.strip(), "Add an episode title.")
    for preset_name, default_value in PRESETS["defaults"].items():
        episode_data.setdefault(preset_name, default_value)
    require_valid(
        episode_data.get("signal") in ("classic", "vhs", "vhs-plus"), "Choose signal vhs-plus, vhs or classic."
    )
    for preset_name, preset_choices in (("opener", tuple(PRESETS["opener"])), ("music", tuple(PRESETS["music"]))):
        preset_value = episode_data.get(preset_name)
        require_valid(preset_value in (*preset_choices, "none"), f"Unknown {preset_name} preset: {preset_value}")
    require_valid(type(episode_data.get("outro")) is bool, "outro must be true or false.")
    if "min_seconds" in episode_data:
        minimum_seconds = episode_data.get("min_seconds")
        require_valid(
            is_number_in_range(minimum_seconds, 0, float("inf")) and 0 < minimum_seconds < float("inf"),
            "min_seconds must be a positive finite duration.",
        )
    voice_mode = episode_data.get("voice")
    require_valid(isinstance(voice_mode, str) and voice_mode in VOICE_MODES, "Unknown voice preset.")
    episode_shots = episode_data.get("shots")
    if not isinstance(episode_shots, list) or not episode_shots:
        raise ValueError("An episode needs at least one shot.")
    for shot_index, raw_shot in enumerate(episode_shots, 1):
        validate_shot(raw_shot, f"Shot {shot_index}", file_path.parent, voice_mode)
    return typing.cast("episode_types.Episode", episode_data)


def match_episode_takes(episode_spec: episode_types.Episode, manifests: list[pathlib.Path]) -> dict[int, pathlib.Path]:
    if not manifests:
        return {}
    indexed_takes: dict[str, pathlib.Path] = {}
    for manifest_path in (manifest_input.resolve() for manifest_input in manifests):
        take_record = parse_json_object(manifest_path)
        narration_text = take_record.get("text")
        if (
            take_record.get("voice") != episode_spec["voice"]
            or not isinstance(narration_text, str)
            or not narration_text.strip()
        ):
            raise ValueError(f"{manifest_path.name} must match the episode voice and contain narration text.")
        verified_take_path = local_files.resolve_project_media(manifest_path.parent, take_record.get("audio"))
        if indexed_takes.get(narration_text.strip(), verified_take_path) != verified_take_path:
            raise ValueError("Multiple recordings for the same text. Pass only the accepted take to render.")
        indexed_takes[narration_text.strip()] = verified_take_path

    matches: dict[int, pathlib.Path] = {}
    unused = set(indexed_takes)
    for shot_index, shot_spec in enumerate(episode_spec["shots"]):
        expected_text = shot_spec.get("voice_text", shot_spec["narration"]).strip()
        if expected_text in indexed_takes:
            matches[shot_index] = indexed_takes[expected_text]
            unused.discard(expected_text)
        elif "voice_file" not in shot_spec:
            raise ValueError(f"Missing a matching {episode_spec['voice']} take for shot {shot_index + 1}.")
    if unused:
        raise ValueError("A supplied take does not match the episode text.")
    return matches


def save_episode_takes(
    episode_spec: episode_types.Episode, project_path: pathlib.Path, matches: dict[int, pathlib.Path]
) -> None:
    project_folder = project_path.parent
    for shot_index, take_path in matches.items():
        asset_digest = local_files.fingerprint_local_file(take_path)
        relative_name = f"media/narration/{asset_digest}/{episode_spec['voice']}-{shot_index + 1:02}.wav"
        if not (project_folder / relative_name).resolve().is_relative_to(project_folder):
            raise ValueError("Narration media must stay in the project.")
        local_files.copy_local_file_atomically(take_path, project_folder / relative_name)
        episode_spec["shots"][shot_index]["voice_file"] = relative_name
    local_files.write_utf8_atomically(project_path, json.dumps(episode_spec, ensure_ascii=False, indent=2) + "\n")


def check_output_path(episode: episode_types.Episode, project: pathlib.Path, output: pathlib.Path) -> None:
    if output.suffix.lower() != ".mp4" or output.is_dir():
        raise ValueError("Output must use the .mp4 extension.")
    target = output.resolve()
    if target == project:
        raise ValueError("Output would overwrite the episode file.")
    for shot in episode["shots"]:
        for key in SHOT_MEDIA_KEYS:
            if key in shot and target == local_files.resolve_project_media(project.parent, shot.get(key)):
                raise ValueError(f"Output would overwrite a source {key}.")
