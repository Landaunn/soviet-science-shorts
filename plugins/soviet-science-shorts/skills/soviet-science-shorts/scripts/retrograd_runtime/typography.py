import functools
import typing

import PIL.Image
import PIL.ImageDraw
import PIL.ImageFont

from retrograd_runtime import episode_types, local_files, settings


COVERED_CHARACTERS: typing.Final = frozenset(local_files.read_utf8_file(settings.FONT_COVERAGE))
MAX_TEXT_LINES: typing.Final = 3
MAIN_TITLE_SIZE: typing.Final = 47
MIN_TITLE_SIZE: typing.Final = 23
CAPTION_SIZE: typing.Final = 24
MIN_CAPTION_SIZE: typing.Final = 18
PHOTO_TITLE_WIDTH: typing.Final = 520
PHOTO_CAPTION_WIDTH: typing.Final = 510
BOARD_TITLE_WIDTH: typing.Final = 255
TITLE_SPACING: typing.Final = 4
CAPTION_SPACING: typing.Final = 5
CAPTION_GAP: typing.Final = 13
TITLE_LEFT: typing.Final = 56
TITLE_MIDDLE: typing.Final = 320
PHOTO_TITLE_BOTTOM: typing.Final = 656
BOX_LEFT: typing.Final = 38
BOX_ACCENT_RIGHT: typing.Final = 40
BOX_BASELINE: typing.Final = 674
BOX_TOP_PAD: typing.Final = 17
BOX_RIGHT_PAD: typing.Final = 23
BOX_COLOR: typing.Final = (20, 42, 42, 225)
RULE_GAP: typing.Final = 22
RULE_LENGTH: typing.Final = 45
RULE_WIDTH: typing.Final = 3
CENTER_DIVISOR: typing.Final = 2


@functools.lru_cache(maxsize=48)
def load_typeface(font_path: str, point_size: int) -> PIL.ImageFont.FreeTypeFont:
    return PIL.ImageFont.truetype(font_path, point_size)


def choose_font(text_content: str, point_size: int) -> PIL.ImageFont.FreeTypeFont:
    font_path = (
        settings.MAIN_FONT
        if all(character.isspace() or character in COVERED_CHARACTERS for character in text_content)
        else settings.FALLBACK_FONT
    )
    return load_typeface(str(font_path), point_size)


def wrap_paragraphs(text_content: str, typeface: PIL.ImageFont.FreeTypeFont, text_width: int) -> list[str]:
    text_lines: list[str] = []
    for paragraph in text_content.splitlines():
        current_line = ""
        for next_word in paragraph.split():
            proposal = f"{current_line} {next_word}".strip()
            if current_line and typeface.getlength(proposal) > text_width:
                text_lines.append(current_line)
                current_line = next_word
            else:
                current_line = proposal
        text_lines.append(current_line)
    return text_lines


def shorten_line(line_text: str, typeface: PIL.ImageFont.FreeTypeFont, text_width: int, mark_cut: bool) -> str:
    if typeface.getlength(line_text) <= text_width and not mark_cut:
        return line_text
    ellipsis_mark = "…"
    left_edge, right_edge = 0, len(line_text)
    while left_edge < right_edge:
        boundary = (left_edge + right_edge + 1) // CENTER_DIVISOR
        if typeface.getlength(line_text[:boundary].rstrip() + ellipsis_mark) <= text_width:
            left_edge = boundary
        else:
            right_edge = boundary - 1
    return line_text[:left_edge].rstrip() + ellipsis_mark


def fit_text_lines(
    text_content: str,
    text_width: int,
    starting_size: int,
    smallest_size: int,
) -> tuple[str, PIL.ImageFont.FreeTypeFont]:
    for try_size in range(starting_size, smallest_size, -1):
        trial_font = choose_font(text_content, try_size)
        text_lines = wrap_paragraphs(text_content, trial_font, text_width)
        if len(text_lines) <= MAX_TEXT_LINES and all(
            trial_font.getlength(line_text) <= text_width for line_text in text_lines
        ):
            return "\n".join(text_lines), trial_font
    floor_font = choose_font(text_content + "…", smallest_size)
    floor_lines = wrap_paragraphs(text_content, floor_font, text_width)
    visible_lines = [
        shorten_line(
            line_text, floor_font, text_width, line_index == MAX_TEXT_LINES - 1 and len(floor_lines) > MAX_TEXT_LINES
        )
        for line_index, line_text in enumerate(floor_lines[:MAX_TEXT_LINES])
    ]
    return "\n".join(visible_lines), floor_font


def paint_title_overlay(shot_spec: episode_types.Shot, on_picture: bool) -> PIL.Image.Image:
    title_plate = PIL.Image.new("RGBA", (settings.FRAME_WIDTH, settings.FRAME_HEIGHT))
    drawing_surface = PIL.ImageDraw.Draw(title_plate)
    title_copy = shot_spec["title"].strip().rstrip(".") or shot_spec["title"].strip()
    heading_text, title_font = fit_text_lines(
        title_copy,
        PHOTO_TITLE_WIDTH if on_picture else BOARD_TITLE_WIDTH,
        MAIN_TITLE_SIZE,
        MIN_TITLE_SIZE,
    )
    caption_text, caption_font = fit_text_lines(
        shot_spec.get("caption", "").strip(),
        PHOTO_CAPTION_WIDTH if on_picture else BOARD_TITLE_WIDTH,
        CAPTION_SIZE,
        MIN_CAPTION_SIZE,
    )
    _, _, title_right, title_height = drawing_surface.multiline_textbbox(
        (0, 0),
        heading_text,
        font=title_font,
        spacing=TITLE_SPACING,
        anchor="la",
    )
    _, _, _, caption_height = drawing_surface.multiline_textbbox(
        (0, 0),
        caption_text,
        font=caption_font,
        spacing=CAPTION_SPACING,
        anchor="la",
    )
    block_height = title_height + (caption_height + CAPTION_GAP if caption_text else 0)
    heading_y = PHOTO_TITLE_BOTTOM - block_height if on_picture else TITLE_MIDDLE - block_height // CENTER_DIVISOR

    if on_picture:
        caption_width = max(map(caption_font.getlength, caption_text.splitlines()), default=0.0)
        right_edge = TITLE_LEFT + round(max(title_right, caption_width)) + BOX_RIGHT_PAD
        drawing_surface.rectangle((BOX_LEFT, heading_y - BOX_TOP_PAD, right_edge, BOX_BASELINE), fill=BOX_COLOR)
        drawing_surface.rectangle(
            (BOX_LEFT, heading_y - BOX_TOP_PAD, BOX_ACCENT_RIGHT, BOX_BASELINE),
            fill=settings.INK_COLORS["ochre"],
        )
    else:
        drawing_surface.line(
            (TITLE_LEFT, heading_y - RULE_GAP, TITLE_LEFT + RULE_LENGTH, heading_y - RULE_GAP),
            fill=settings.INK_COLORS["ochre"],
            width=RULE_WIDTH,
        )
    drawing_surface.multiline_text(
        (TITLE_LEFT, heading_y),
        heading_text,
        font=title_font,
        fill=settings.INK_COLORS["cream"],
        spacing=TITLE_SPACING,
        anchor="la",
    )
    if caption_text:
        drawing_surface.multiline_text(
            (TITLE_LEFT, heading_y + title_height + CAPTION_GAP),
            caption_text,
            font=caption_font,
            fill=settings.INK_COLORS["cream"],
            spacing=CAPTION_SPACING,
            anchor="la",
        )
    return title_plate
