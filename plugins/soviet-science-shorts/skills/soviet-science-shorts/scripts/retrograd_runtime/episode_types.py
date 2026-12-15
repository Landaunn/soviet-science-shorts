import typing


Point = tuple[float, float]
Bounds = tuple[float, float, float, float]
GraphicKind = typing.Literal["box", "ellipse", "label", "line", "arrow", "flow"]
Palette = typing.Literal["cream", "ink", "steel", "ochre", "cold", "hot"]
Speaker = typing.Literal["khmara", "levitan"]
VoiceMode = typing.Literal["khmara", "levitan", "system", "file"]
Opener = typing.Literal["observatory", "film", "tv", "none"]
Signal = typing.Literal["classic", "vhs", "vhs-plus"]
Track = typing.Literal["observatory", "workshop", "newsreel", "none"]


@typing.final
class Graphic(typing.TypedDict, total=False):
    type: GraphicKind
    color: Palette
    fill: Palette
    width: float
    start: float
    end: float
    bounds: Bounds
    at: Point
    text: str
    size: float
    points: list[Point]
    speed: float
    count: int


@typing.final
class Shot(typing.TypedDict, total=False):
    title: str
    narration: str
    voice_text: str
    stress_text: str
    caption: str
    seconds: float
    zoom: float
    image: str
    clip: str
    voice_file: str
    graphics: list[Graphic]


@typing.final
class Episode(typing.TypedDict, total=False):
    version: int
    title: str
    signal: Signal
    opener: Opener
    music: Track
    voice: VoiceMode
    outro: bool
    min_seconds: float
    shots: list[Shot]


@typing.final
class Presets(typing.TypedDict):
    opener: list[Opener]
    music: dict[Track, str]
    defaults: Episode
