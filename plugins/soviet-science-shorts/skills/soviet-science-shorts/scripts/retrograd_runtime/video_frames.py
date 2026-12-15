import collections.abc
import pathlib
import typing

import PIL.Image
import PIL.ImageDraw
import PIL.ImageOps

from retrograd_runtime import episode_types, graphics, local_files, media_tools, settings, typography


FRAME_SIZE: typing.Final = (settings.FRAME_WIDTH, settings.FRAME_HEIGHT)
CENTER_DIVISOR: typing.Final = 2
BOARD_FRAME: typing.Final = (335, 78, 920, 652)
BOARD_CORNER_RADIUS: typing.Final = 3
BOARD_COLOR: typing.Final = "#1a3436"
BOARD_BORDER_COLOR: typing.Final = "#547071"
STUDIO_DUSK: typing.Final = "#101c1d"
SKY_DARKENING: typing.Final = (105, 720, 1.4)
PHOTO_TITLE_COLUMN: typing.Final = 70
STUDIO_MARK_Y: typing.Final = 256
STUDIO_LABEL_Y: typing.Final = 319
STUDIO_NAME_Y: typing.Final = 360
STUDIO_LABEL_SIZE: typing.Final = 22
PHOTO_STUDIO_NAME_SIZE: typing.Final = 37
CARD_STUDIO_NAME_SIZE: typing.Final = 47
TV_TYPE_DELAY: typing.Final = 0.26
FILM_TYPE_DELAY: typing.Final = 0.12
TYPE_FADE_DURATION: typing.Final = 0.33
OPENING_FADE_IN: typing.Final = 0.24
OPENING_FADE_OUT: typing.Final = 0.10
CLOSING_FADE_OUT: typing.Final = 0.65
OPENING_PUSH: typing.Final = 0.023
CLOSING_ZOOM: typing.Final = 1.028
CLOSING_PULL: typing.Final = 0.022


def load_cover_image(image_path: pathlib.Path) -> PIL.Image.Image:
    with PIL.Image.open(image_path) as loaded_image:
        return PIL.ImageOps.fit(PIL.ImageOps.exif_transpose(loaded_image).convert("RGB"), FRAME_SIZE)


def zoom_frame(source_image: PIL.Image.Image, zoom_factor: float) -> PIL.Image.Image:
    left_crop = (settings.FRAME_WIDTH - settings.FRAME_WIDTH / zoom_factor) / CENTER_DIVISOR
    top_crop = (settings.FRAME_HEIGHT - settings.FRAME_HEIGHT / zoom_factor) / CENTER_DIVISOR
    return source_image.resize(
        FRAME_SIZE,
        PIL.Image.Resampling.BICUBIC,
        (left_crop, top_crop, settings.FRAME_WIDTH - left_crop, settings.FRAME_HEIGHT - top_crop),
    )


def paint_diagram_board() -> PIL.Image.Image:
    board_canvas = PIL.Image.new("RGB", FRAME_SIZE, BOARD_COLOR)
    drawing_surface = PIL.ImageDraw.Draw(board_canvas)
    left_edge, top_edge, right_edge, bottom_edge = BOARD_FRAME
    drawing_surface.rectangle(BOARD_FRAME, outline=BOARD_BORDER_COLOR, width=1)
    for center_x, center_y in (
        (left_edge, top_edge),
        (right_edge, top_edge),
        (left_edge, bottom_edge),
        (right_edge, bottom_edge),
    ):
        drawing_surface.ellipse(
            (
                center_x - BOARD_CORNER_RADIUS,
                center_y - BOARD_CORNER_RADIUS,
                center_x + BOARD_CORNER_RADIUS,
                center_y + BOARD_CORNER_RADIUS,
            ),
            fill=settings.INK_COLORS["ochre"],
        )
    return board_canvas


def render_board(
    shot_spec: episode_types.Shot,
    project_folder: pathlib.Path,
    target_path: pathlib.Path,
    frame_count: int,
) -> None:
    source_name = shot_spec.get("image")
    picture_source = (
        load_cover_image(local_files.resolve_project_media(project_folder, source_name)) if source_name else None
    )
    board_canvas = paint_diagram_board()
    title_overlay = typography.paint_title_overlay(shot_spec, on_picture=picture_source is not None)
    title_opacity = title_overlay.getchannel("A")
    board_canvas.paste(title_overlay, mask=title_opacity)

    def draw_frames() -> collections.abc.Iterator[bytes]:
        for frame_index in range(frame_count):
            shot_phase = frame_index / max(1, frame_count - 1)
            if picture_source is None:
                picture_frame = board_canvas.copy()
            else:
                picture_frame = zoom_frame(picture_source, 1 + shot_phase * (shot_spec.get("zoom", 1) - 1))
                picture_frame.paste(title_overlay, mask=title_opacity)
            drawing_surface = PIL.ImageDraw.Draw(picture_frame)
            for graphic in shot_spec.get("graphics", []):
                graphics.draw_graphic(drawing_surface, graphic, shot_phase, frame_count / settings.FRAME_RATE)
            yield picture_frame.tobytes()

    media_tools.encode_image_frames(target_path, draw_frames())


def render_video_clip(
    source_path: pathlib.Path,
    target_path: pathlib.Path,
    frame_count: int,
    shot_spec: episode_types.Shot,
) -> None:
    title_path = target_path.with_suffix(".png")
    typography.paint_title_overlay(shot_spec, on_picture=True).save(title_path)
    filters = (
        f"[0:v]fps={settings.FRAME_RATE},scale=w='ceil(iw*sar/2)*2':h=ih,setsar=1,"
        f"scale={settings.FRAME_WIDTH}:{settings.FRAME_HEIGHT}:force_original_aspect_ratio=increase:"
        f"force_divisible_by=2,crop={settings.FRAME_WIDTH}:{settings.FRAME_HEIGHT},setsar=1,"
        "tpad=stop_mode=clone:stop=-1[plate];[plate][1:v]overlay"
    )
    media_tools.run_media_command(
        "-i",
        source_path,
        "-i",
        title_path,
        "-filter_complex",
        filters,
        "-frames:v",
        frame_count,
        "-an",
        *settings.VIDEO_OPTIONS,
        target_path,
    )


def draw_studio_mark(drawing_surface: PIL.ImageDraw.ImageDraw, center_point: episode_types.Point) -> None:
    center_x, center_y = center_point
    cream = settings.INK_COLORS["cream"]
    drawing_surface.arc((center_x - 31, center_y - 27, center_x + 31, center_y + 21), 19, 170, fill=cream, width=3)
    drawing_surface.line((center_x - 29, center_y + 2, center_x + 28, center_y - 6), fill=cream, width=2)
    drawing_surface.line(
        (center_x, center_y + 18, center_x - 13, center_y + 34, center_x + 13, center_y + 34, center_x, center_y + 18),
        fill=cream,
        width=3,
    )
    drawing_surface.ellipse(
        (center_x + 12, center_y - 19, center_x + 16, center_y - 15), fill=settings.INK_COLORS["ochre"]
    )


def prepare_studio_backdrop(studio_preset: episode_types.Opener) -> PIL.Image.Image:
    if studio_preset == "observatory":
        backdrop = load_cover_image(settings.STUDIO_PHOTO)
        strength, distance, shade_slope = SKY_DARKENING
        shade_mask = PIL.Image.new("L", (settings.FRAME_WIDTH, 1))
        shade_mask.putdata(
            [
                round(strength * max(0, 1 - position / distance) ** shade_slope)
                for position in range(settings.FRAME_WIDTH)
            ]
        )
        backdrop.paste("#101d20", (0, 0, *FRAME_SIZE), shade_mask.resize(FRAME_SIZE))
        return backdrop
    light_mask = PIL.Image.radial_gradient("L").resize(FRAME_SIZE).point(lambda level: 255 - level)
    bright_color, dark_color = ("#383d33", "#1a211e") if studio_preset == "tv" else ("#304944", "#152929")
    return PIL.Image.composite(
        PIL.Image.new("RGB", FRAME_SIZE, bright_color), PIL.Image.new("RGB", FRAME_SIZE, dark_color), light_mask
    )


def paint_studio_titles(photographed: bool, closing: bool) -> PIL.Image.Image:
    title_layer = PIL.Image.new("RGBA", FRAME_SIZE)
    drawing_surface = PIL.ImageDraw.Draw(title_layer)
    horizontal = PHOTO_TITLE_COLUMN if photographed else settings.FRAME_WIDTH // CENTER_DIVISOR
    anchor = "lt" if photographed else "mt"
    label = "КОНЕЦ ФИЛЬМА" if closing else "КИНОСТУДИЯ"
    cream = settings.INK_COLORS["cream"]
    draw_studio_mark(drawing_surface, (horizontal + 30 if photographed else horizontal, STUDIO_MARK_Y))
    drawing_surface.text(
        (horizontal, STUDIO_LABEL_Y),
        label,
        font=typography.choose_font(label, STUDIO_LABEL_SIZE),
        fill=cream,
        anchor=anchor,
    )
    name_size = PHOTO_STUDIO_NAME_SIZE if photographed else CARD_STUDIO_NAME_SIZE
    drawing_surface.text(
        (horizontal, STUDIO_NAME_Y),
        settings.STUDIO_NAME,
        font=typography.choose_font(settings.STUDIO_NAME, name_size),
        fill=cream,
        anchor=anchor,
    )
    return title_layer


def render_studio_card(target_path: pathlib.Path, studio_preset: episode_types.Opener, closing: bool = False) -> None:
    photographed = studio_preset == "observatory"
    backdrop = prepare_studio_backdrop(studio_preset)
    title_layer = paint_studio_titles(photographed, closing)
    overlay_mask = title_layer.getchannel("A")
    duration_frames = settings.CLOSING_FRAMES if closing else settings.OPENING_FRAMES
    dark_matte = PIL.Image.new("RGB", FRAME_SIZE, STUDIO_DUSK)
    title_delay = TV_TYPE_DELAY if studio_preset == "tv" else FILM_TYPE_DELAY
    fade_out_time = CLOSING_FADE_OUT if closing else OPENING_FADE_OUT

    def draw_frames() -> collections.abc.Iterator[bytes]:
        for frame_index in range(duration_frames):
            time_seconds = frame_index / settings.FRAME_RATE
            shot_phase = frame_index / (duration_frames - 1)
            zoom_factor = CLOSING_ZOOM - CLOSING_PULL * shot_phase if closing else 1 + OPENING_PUSH * shot_phase
            background = zoom_frame(backdrop, zoom_factor) if photographed else backdrop.copy()
            title_opacity = min(1, max(0, (time_seconds - title_delay) / TYPE_FADE_DURATION))
            background.paste(
                title_layer,
                mask=overlay_mask.point(lambda alpha, title_opacity=title_opacity: round(alpha * title_opacity)),
            )
            tail_seconds = (duration_frames - frame_index - 1) / settings.FRAME_RATE
            exposure = min(1, time_seconds / OPENING_FADE_IN, tail_seconds / fade_out_time)
            yield PIL.Image.blend(dark_matte, background, exposure).tobytes()

    media_tools.encode_image_frames(target_path, draw_frames())
