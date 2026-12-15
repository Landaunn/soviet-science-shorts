![Ретрограднаучфильм studio logo](plugins/soviet-science-shorts/assets/observatory-small.png)

# Soviet Science Shorts

[![Latest release](https://img.shields.io/github/v/release/Landaunn/soviet-science-shorts?label=release&color=10646b&display_name=tag)](https://github.com/Landaunn/soviet-science-shorts/releases/latest)

**Ретрограднаучфильм** turns a question into a short film in the style of Soviet educational TV. Your agent writes the script, animates diagrams and renders a 4:3 MP4 with Russian narration and music.

| [![A lab assistant tries his luck at a slot machine](examples/kazik.jpg)](https://landaunn.github.io/soviet-science-shorts/kazik.mp4) | [![Miami skyline at sunset](examples/miami.jpg)](https://landaunn.github.io/soviet-science-shorts/miami.mp4) |
|:---:|:---:|
| [The Institute of One Last Bet](https://landaunn.github.io/soviet-science-shorts/kazik.mp4) · Khmara · 1:50 | [Miami, Day One of the G20](https://landaunn.github.io/soviet-science-shorts/miami.mp4) · Levitan · 1:47 |

Both films use synthetic voices generated locally with Qwen3-TTS. [Episode notes and sources (in Russian)](examples/README.md)

## Install

Choose one option. Run it from any directory.

**Codex CLI**

```sh
codex plugin marketplace add Landaunn/soviet-science-shorts --sparse .agents/plugins --sparse plugins
codex plugin add soviet-science-shorts@retrogradnauchfilm
```

**Other agents** · Requires Node.js

```sh
npx skills add Landaunn/soviet-science-shorts --skill soviet-science-shorts -g
```

## Make your first film

Rendering needs Python 3.10+, Pillow and FFmpeg. Use [local Qwen3-TTS](plugins/soviet-science-shorts/skills/soviet-science-shorts/references/voices.md) or supply your own WAV files. [Three music tracks](plugins/soviet-science-shorts/skills/soviet-science-shorts/assets/music/README.md) are included and automatically fade under speech.

> $soviet-science-shorts Can I cool my kitchen by leaving the fridge door open? Show where the heat goes in a cutaway of the fridge.
