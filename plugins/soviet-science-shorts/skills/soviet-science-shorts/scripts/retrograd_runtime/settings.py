import pathlib
import types
import typing


ASSET_DIRECTORY: typing.Final = pathlib.Path(__file__).resolve().parents[2] / "assets"
MAIN_FONT: typing.Final = ASSET_DIRECTORY / "fonts/PTFNeueSoviet-Regular.ttf"
FALLBACK_FONT: typing.Final = ASSET_DIRECTORY / "fonts/PTSansNarrow-Bold.ttf"
FONT_COVERAGE: typing.Final = ASSET_DIRECTORY / "fonts/neue-soviet-coverage.txt"
STUDIO_PHOTO: typing.Final = ASSET_DIRECTORY / "studio/observatory.jpg"
STUDIO_NAME: typing.Final = "РЕТРОГРАДНАУЧФИЛЬМ"
FRAME_WIDTH: typing.Final = 960
FRAME_HEIGHT: typing.Final = 720
FRAME_RATE: typing.Final = 30
SAMPLE_RATE: typing.Final = 48_000
OPENING_FRAMES: typing.Final = 96
CLOSING_FRAMES: typing.Final = 84
LEADING_PAUSE: typing.Final = 0.23
TRAILING_PAUSE: typing.Final = 0.38
PREVIEW_WORD_RATE: typing.Final = 2.6
MINIMUM_AUDIO_PEAK: typing.Final = 0.005
VOICE_FILTER: typing.Final = "highpass=f=58,loudnorm=I=-20.8:TP=-1.5:LRA=11"
VIDEO_OPTIONS: typing.Final = (
    "-c:v",
    "libx264",
    "-threads",
    "4",
    "-preset",
    "veryfast",
    "-crf",
    "19",
    "-pix_fmt",
    "yuv420p",
)
INK_COLORS: typing.Final = types.MappingProxyType(
    {"cream": "#f2e6c6", "ink": "#152929", "steel": "#91acaa", "ochre": "#bda778", "cold": "#8fc7d5", "hot": "#df8b62"},
)
