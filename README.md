![Ретрограднаучфильм studio logo](plugins/soviet-science-shorts/assets/observatory-small.png)

# Soviet Science Shorts

[![Latest release](https://img.shields.io/github/v/release/Landaunn/soviet-science-shorts?label=release&color=10646b&display_name=tag)](https://github.com/Landaunn/soviet-science-shorts/releases/latest)

**Ретрограднаучфильм** turns a question into a short film in the style of Soviet educational TV. Your agent writes the script, animates diagrams and renders a 4:3 MP4 with Russian narration and music.

<table align="left">
<tr><td align="center" width="400">

https://github.com/user-attachments/assets/d65ad046-e253-4d94-852d-f95c2eb65c01

**The Institute of One Last Bet**<br>Khmara · 1:50 · [MP4](https://landaunn.github.io/soviet-science-shorts/kazik.mp4)

</td></tr>
</table>

<table align="left">
<tr><td align="center" width="400">

https://github.com/user-attachments/assets/64c2fffd-3d55-4f3a-9ca6-b468a625d7d3

**Miami, Day One of the G20**<br>Levitan · 1:46 · [MP4](https://landaunn.github.io/soviet-science-shorts/miami.mp4)

</td></tr>
</table>
<br clear="both">

Unmute for Russian narration and music. Both voices are synthesized locally with Qwen3-TTS. [Episode notes and sources (in Russian)](examples/README.md)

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
