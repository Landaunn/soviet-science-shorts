import collections.abc
import itertools
import math
import typing

import PIL.ImageDraw

from retrograd_runtime import episode_files, episode_types, settings, typography


BOARD_LEFT: typing.Final = 348
BOARD_TOP: typing.Final = 93
BOARD_WIDTH: typing.Final = 552
BOARD_HEIGHT: typing.Final = 544
MIN_GRAPH_LABEL: typing.Final = 18
LABEL_RIGHT_MARGIN: typing.Final = 28
LABEL_LEFT_MARGIN: typing.Final = 24
ARROW_DRAW_PHASE: typing.Final = 0.16
MIN_ARROW_TIP: typing.Final = 11
ARROW_TIP_SCALE: typing.Final = 2.8
ARROW_TIP_ANGLE: typing.Final = 0.53


def project_point(coordinates: collections.abc.Sequence[float]) -> episode_types.Point:
    horizontal, vertical = coordinates
    return (BOARD_LEFT + BOARD_WIDTH * horizontal, BOARD_TOP + BOARD_HEIGHT * vertical)


def follow_path(progress: float, projected_points: list[episode_types.Point]) -> list[episode_types.Point]:
    first_point, *_ = projected_points
    segments = [math.dist(left_point, right_point) for left_point, right_point in itertools.pairwise(projected_points)]
    remaining = progress * sum(segments)
    visible_path = [first_point]
    for left_point, right_point, segment_length in zip(projected_points, projected_points[1:], segments, strict=False):
        if segment_length > remaining:
            segment_fraction = remaining / segment_length
            horizontal = left_point[0] + (right_point[0] - left_point[0]) * segment_fraction
            vertical = left_point[1] + (right_point[1] - left_point[1]) * segment_fraction
            visible_path.append((horizontal, vertical))
            return visible_path
        remaining -= segment_length
        visible_path.append(right_point)
    return visible_path


def draw_graphic_shape(
    drawing_surface: PIL.ImageDraw.ImageDraw,
    graphic_spec: episode_types.Graphic,
    ink_color: str,
    stroke_width: int,
) -> None:
    coordinates = graphic_spec["bounds"]
    projected_points = [project_point(coordinates[:2]), project_point(coordinates[2:])]
    fill_color = graphic_spec.get("fill")
    shape_fill = settings.INK_COLORS[fill_color] if fill_color else None
    draw_shape = drawing_surface.rounded_rectangle if graphic_spec["type"] == "box" else drawing_surface.ellipse
    draw_shape(projected_points, fill=shape_fill, outline=ink_color, width=stroke_width)


def draw_graphic_label(drawing_surface: PIL.ImageDraw.ImageDraw, graphic_spec: episode_types.Graphic) -> None:
    horizontal, vertical = project_point(graphic_spec["at"])
    text_content = graphic_spec["text"]
    font_size = int(graphic_spec.get("size", episode_files.DEFAULT_LABEL_SIZE))
    selected_font = typography.choose_font(text_content, font_size)
    while font_size > MIN_GRAPH_LABEL and horizontal + selected_font.getlength(text_content) > (
        settings.FRAME_WIDTH - LABEL_RIGHT_MARGIN
    ):
        font_size -= 1
        selected_font = typography.choose_font(text_content, font_size)
    label_x = min(
        horizontal,
        max(LABEL_LEFT_MARGIN, settings.FRAME_WIDTH - LABEL_RIGHT_MARGIN - selected_font.getlength(text_content)),
    )
    drawing_surface.text((label_x, vertical), text_content, fill=settings.INK_COLORS["cream"], font=selected_font)


def draw_path_with_tip(
    drawing_surface: PIL.ImageDraw.ImageDraw,
    projected_points: list[episode_types.Point],
    ink_color: str,
    stroke_width: int,
    arrow: bool,
) -> None:
    drawing_surface.line(projected_points, fill=ink_color, width=stroke_width, joint="curve")
    if (
        not arrow
        or len(projected_points) < episode_files.POINT_COMPONENTS
        or projected_points[-1] == projected_points[-2]
    ):
        return
    tip_point = projected_points[-1]
    near_point = projected_points[-2]
    tip_angle = math.atan2(tip_point[1] - near_point[1], tip_point[0] - near_point[0])
    tip_size = max(MIN_ARROW_TIP, stroke_width * ARROW_TIP_SCALE)
    tip_edges = [
        (
            tip_point[0] - tip_size * math.cos(tip_angle + tip_side),
            tip_point[1] - tip_size * math.sin(tip_angle + tip_side),
        )
        for tip_side in (-ARROW_TIP_ANGLE, ARROW_TIP_ANGLE)
    ]
    drawing_surface.polygon([tip_point, *tip_edges], fill=ink_color)


def draw_graphic(
    drawing_surface: PIL.ImageDraw.ImageDraw,
    graphic_spec: episode_types.Graphic,
    shot_phase: float,
    shot_seconds: float,
) -> None:
    cue_start = graphic_spec.get("start", 0)
    if not cue_start <= shot_phase <= graphic_spec.get("end", 1):
        return
    graphic_kind = graphic_spec["type"]
    ink_color = settings.INK_COLORS[graphic_spec.get("color", "steel")]
    stroke_width = int(graphic_spec.get("width", episode_files.DEFAULT_STROKE))
    if graphic_kind in ("box", "ellipse"):
        draw_graphic_shape(drawing_surface, graphic_spec, ink_color, stroke_width)
        return
    if graphic_kind == "label":
        draw_graphic_label(drawing_surface, graphic_spec)
        return
    projected_points = [project_point(path_point) for path_point in graphic_spec["points"]]
    if graphic_kind == "flow":
        dot_count = graphic_spec.get("count", episode_files.DEFAULT_FLOW_DOTS)
        dot_travel = (
            (shot_phase - cue_start) * shot_seconds * graphic_spec.get("speed", episode_files.DEFAULT_FLOW_SPEED)
        )
        for dot_index in range(dot_count):
            center_x, center_y = follow_path((dot_travel + dot_index / dot_count) % 1, projected_points)[-1]
            drawing_surface.ellipse(
                (center_x - stroke_width, center_y - stroke_width, center_x + stroke_width, center_y + stroke_width),
                fill=ink_color,
            )
        return
    arrow = graphic_kind == "arrow"
    path_points = (
        follow_path(min(1, (shot_phase - cue_start) / ARROW_DRAW_PHASE), projected_points)
        if arrow
        else projected_points
    )
    draw_path_with_tip(drawing_surface, path_points, ink_color, stroke_width, arrow=arrow)
