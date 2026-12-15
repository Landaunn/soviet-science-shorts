import collections.abc
import dataclasses
import random
import typing

from retrograd_runtime import episode_types, settings


FIRST_FAULT_RANGE: typing.Final = (8.5, 14)
FAULT_SPACING_RANGE: typing.Final = (16, 24)
FAULT_DURATION_RANGE: typing.Final = (0.17, 0.26)
OUTRO_MARGIN: typing.Final = 3
FAULT_LINE_MARGIN: typing.Final = 55
FAULT_SHIFT_AMPLITUDES: typing.Final = (-3.4, 3.4)
FAULT_BRIGHTNESS_RANGE: typing.Final = (0.018, 0.026)
DISPLACEMENT_MAP_WIDTH: typing.Final = 8
DISPLACEMENT_NEUTRAL: typing.Final = 128
ANALOG_BASE_SHIFT: typing.Final = "128+0.72*sin(Y/21+T*11)+2.56*sin(Y/16-T*18)*exp(-pow((Y-(mod(T*215,810)-45))/19,2))"
# The last lines bend independently as the head changes. Keep the centre stable.
HEAD_SWITCH: typing.Final = "H-7+1.6*sin(T*9)+0.75*sin(T*37)"
TAPE_SHIFT: typing.Final = (
    "+0.44*sin(Y/96+T*3.1)+1.85*exp(-Y/13)*sin(T*5)"
    f"+(8+5*sin(T*23)+3*sin(Y*14+T*51))*exp(-pow((Y-({HEAD_SWITCH}))/2.7,2))"
)
RASTER_WIDTH: typing.Final = 48
RASTER_LUMA: typing.Final = (
    "128.5+2.6*cos(2*PI*Y/3)-3.5*exp(-pow((Y-(mod(T*84,H+220)-110))/56,2))"
    f"+if(gt(Y,H-14),exp(-pow((Y-({HEAD_SWITCH}))/1.2,2))"
    "*(9+14*sin(16*X+T*39+Y*2.7)+10*cos(X*4+T*76)),0)"
)
WEAR_FIRST: typing.Final = (3.4, 5.2)
WEAR_GAP: typing.Final = (8.0, 11.0)
WEAR_CLEARANCE: typing.Final = 2.3
WEAR_MARGIN: typing.Final = 1.3
TRACKING_SHIFT: typing.Final = (-6.5, 6.5)
TRACKING_EDGE: typing.Final = 144
TRACKING_DURATION: typing.Final = (0.25, 0.39)
CHROMA_DURATION: typing.Final = (0.32, 0.48)
CHROMA_LOSS: typing.Final = (0.34, 0.55)
# Add two independent time-base errors and a stronger ripple in the travelling band.
WORN_SHIFT: typing.Final = (
    "+0.36*sin(Y/21+T*11)+0.51*sin(Y/71-T*4.2)+0.25*sin(Y/4.7+T*26+sin(Y/19))"
    "+1.2*sin(Y/16-T*18)*exp(-pow((Y-(mod(T*215,810)-45))/19,2))"
)
WORN_RASTER: typing.Final = (
    "+1.35*cos(2*PI*Y/3)-1.9*exp(-pow((Y-(mod(T*84,H+220)-110))/56,2))+1.1*sin(Y/3.6+T*12+sin(T*1.3))"
)


@typing.final
@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class SignalFault:
    start: float
    duration: float
    strength: float
    row: int | None


def schedule_signal_faults(
    episode_title: str,
    body_start: float,
    body_end: float,
) -> collections.abc.Iterator[SignalFault]:
    # The simulation is deliberately seeded by title so a rerender preserves the timing.
    randomizer = random.Random(episode_title)  # noqa: S311
    start = body_start + randomizer.uniform(*FIRST_FAULT_RANGE)
    is_tear = randomizer.choice((True, False))
    while start < body_end - OUTRO_MARGIN:
        duration = randomizer.uniform(*FAULT_DURATION_RANGE)
        if is_tear:
            yield SignalFault(
                start=start,
                duration=duration,
                strength=randomizer.choice(FAULT_SHIFT_AMPLITUDES),
                row=randomizer.randint(FAULT_LINE_MARGIN, settings.FRAME_HEIGHT - FAULT_LINE_MARGIN),
            )
        else:
            yield SignalFault(
                start=start,
                duration=duration,
                strength=-randomizer.uniform(*FAULT_BRIGHTNESS_RANGE),
                row=None,
            )
        start += randomizer.uniform(*FAULT_SPACING_RANGE)
        is_tear = not is_tear


def build_signal_pulse(clock: str, fault: SignalFault) -> str:
    end_time = fault.start + fault.duration
    return (
        f"if(between({clock},{fault.start:.4f},{end_time:.4f}),"
        f"pow(sin(PI*({clock}-{fault.start:.4f})/{fault.duration:.4f}),2),0)"
    )


def schedule_tape_wear(
    title: str, body_start: float, body_end: float, broadcast: tuple[SignalFault, ...]
) -> collections.abc.Iterator[SignalFault]:
    # A separate sequence keeps the original off-air faults in the same frames in all three modes.
    randomizer = random.Random(f"cassette/{title}")  # noqa: S311
    start = body_start + randomizer.uniform(*WEAR_FIRST)
    tracking = True
    for existing in (*broadcast, None):
        bound = body_end - WEAR_MARGIN if existing is None else existing.start - WEAR_CLEARANCE
        while start < bound:
            if tracking:
                fault = SignalFault(
                    start=start,
                    duration=randomizer.uniform(*TRACKING_DURATION),
                    strength=randomizer.choice(TRACKING_SHIFT),
                    row=randomizer.randint(TRACKING_EDGE, settings.FRAME_HEIGHT - TRACKING_EDGE),
                )
            else:
                fault = SignalFault(
                    start=start,
                    duration=randomizer.uniform(*CHROMA_DURATION),
                    strength=-randomizer.uniform(*CHROMA_LOSS),
                    row=None,
                )
            if start + fault.duration > bound:
                break
            yield fault
            start += randomizer.uniform(*WEAR_GAP)
            tracking = not tracking
        if existing is not None:
            start = max(start, existing.start + WEAR_CLEARANCE + existing.duration)


def tracking_band(fault: SignalFault) -> tuple[str, str]:
    # The noise travels with the head's loss of lock. Gate expensive terms outside those few frames.
    phase = f"(T-{fault.start:.4f})/{fault.duration:.4f}"
    offset = f"(Y-{fault.row}-95*({phase}-0.5))"
    envelope = (
        f"if(between(T,{fault.start:.4f},{fault.start + fault.duration:.4f}),sin(PI*{phase})*exp(-pow({offset}/12,2))"
    )
    bend = f"+{envelope}*({fault.strength}+3.8*sin(Y*3.1+N*7)),0)"
    flecks = f"+{envelope}*(5+12*sin(Y*11+N*4)+78*pow(abs(sin(X*5.2+Y*83+N*19+sin(X*Y*0.7))),12)),0)"
    return bend, flecks


def dropout_streak(fault: SignalFault) -> str:
    # One short white dash, just before a horizontal tear. No dropouts on title cards.
    if fault.row is None:
        return ""
    column = 4 + fault.row % (RASTER_WIDTH - 8)
    return (
        f"+if(between(T,{fault.start:.4f},{fault.start + 2 / settings.FRAME_RATE:.4f}),"
        f"if(eq(Y,{fault.row}),65*exp(-pow((X-{column})/1.6,2)),0),0)"
    )


def build_tape_filter(canvas_scale: str, streaks: str) -> str:
    # Spread colour further than luminance. The asymmetric kernel leaves a faint echo after bright edges.
    # A narrow luma mask models the raster, moving hum bar and mottled head-switch band.
    return (
        "convolution=0mode=row:0m='3 1 1 2 10 69 12 2 0 0 0',"
        "gblur=planes=6:sigma=1.65:sigmaV=0.55,chromashift=cbh=1:crh=1,"
        "vignette=angle=PI/7.8:dither=0[tape];"
        f"nullsrc=s={RASTER_WIDTH}x{settings.FRAME_HEIGHT}:r={settings.FRAME_RATE},"
        f"geq=lum='{RASTER_LUMA}{streaks}':cb=128:cr=128,{canvas_scale},format=yuv420p[raster];"
        "[tape][raster]blend=c0_mode=grainmerge:shortest=1,"
    )


def build_finish_filter(
    events: collections.abc.Iterable[SignalFault],
    signal: episode_types.Signal,
    wear: collections.abc.Iterable[SignalFault] = (),
) -> str:
    # Narrow maps reduce geq work. They are widened to 960 px before the displacement filter.
    horizontal_expression = ANALOG_BASE_SHIFT + (TAPE_SHIFT if signal != "classic" else "")
    streaks = ""
    brightness_expression = "0"
    for fault in events:
        if fault.row is None:
            brightness_expression += f"+({fault.strength:.4f})*{build_signal_pulse('t', fault)}"
        else:
            streaks += dropout_streak(fault)
            horizontal_expression += (
                f"+({fault.strength})*{build_signal_pulse('T', fault)}*exp(-pow((Y-{fault.row})/13,2))"
            )
    saturation = "1"
    chroma_windows = []
    if signal == "vhs-plus":
        horizontal_expression += WORN_SHIFT
        streaks += WORN_RASTER
        for fault in wear:
            if fault.row is not None:
                bend, flecks = tracking_band(fault)
                horizontal_expression += bend
                streaks += flecks
            else:
                saturation += f"+({fault.strength:.4f})*{build_signal_pulse('t', fault)}"
                chroma_windows.append(f"between(t,{fault.start:.4f},{fault.start + fault.duration:.4f})")
    canvas_scale = f"scale={settings.FRAME_WIDTH}:{settings.FRAME_HEIGHT}:flags=neighbor"
    tape_filter = build_tape_filter(canvas_scale, streaks) if signal != "classic" else ""
    if chroma_windows:
        tape_filter += f"chromashift=cbh=2:crh=1:enable='{'+'.join(chroma_windows)}',"
    grain = 4 if signal == "vhs-plus" else 2
    outline_map = f"geq=r='{horizontal_expression}':g='{horizontal_expression}':b='{horizontal_expression}'"
    blank_map = f"geq=r={DISPLACEMENT_NEUTRAL}:g={DISPLACEMENT_NEUTRAL}:b={DISPLACEMENT_NEUTRAL}"
    narrow_source = f"nullsrc=s={DISPLACEMENT_MAP_WIDTH}x{settings.FRAME_HEIGHT}:r={settings.FRAME_RATE},format=gbrp"
    return (
        f"[0:v]format=gbrp[main];{narrow_source},{outline_map},{canvas_scale}[dx];"
        f"{narrow_source},{blank_map},{canvas_scale}[dy];"
        "[main][dx][dy]displace=edge=smear,format=yuv420p,"
        f"eq=brightness='{brightness_expression}':saturation='{saturation}':eval=frame,"
        f"{tape_filter}noise=alls={grain}:allf=t+u,setsar=1[v]"
    )
