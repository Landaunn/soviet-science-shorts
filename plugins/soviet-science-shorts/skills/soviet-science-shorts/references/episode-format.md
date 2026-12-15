# Episode input, version 1

Save UTF-8 JSON. All shot and media paths are relative to the JSON file. Colors used for typography are fixed to cream. Body shots can show animated hand-drawn graphics, still images with optional graphic overlays, or a full-bleed clip. The renderer fills a 960 × 720 (4:3) canvas for every shot. It center-crops imported media with a different aspect ratio. The renderer discards audio in video clips and uses the episode narration.

```json
{
  "version": 1,
  "title": "Почему стрелка поворачивается",
  "opener": "observatory",
  "signal": "vhs-plus",
  "music": "observatory",
  "outro": true,
  "voice": "khmara",
  "sources": ["https://example.org/replace-with-your-source"],
  "shots": [
    {
      "title": "Стрелка в поле",
      "narration": "Чуть толкнём стрелку. Она возвращается в прежнее положение.",
      "seconds": 5.2,
      "graphics": [
        {"type":"ellipse","bounds":[0.30,0.25,0.70,0.75],"color":"steel"},
        {"type":"arrow","points":[[0.50,0.63],[0.50,0.35]],"color":"ochre","width":5,"start":0.20},
        {"type":"label","at":[0.54,0.32],"text":"Север","start":0.40}
      ]
    }
  ]
}
```

- `signal` defaults to `vhs-plus` when omitted, including in older projects. It adds stronger ripple, tape tracking streaks and brief colour loss. An explicit `vhs` keeps the 0.1.8 finish, and `classic` keeps the 0.1.7 finish. This setting is independent of `opener` and does not change the soundtrack or timing.
- `opener` is `observatory`, `film`, `tv`, or `none`. `outro` is a boolean and defaults to `true`. With the opener disabled, the optional ending uses the film studio card.
- `music` selects one of the [bundled tracks](../assets/music/README.md). Use `observatory` (default), `workshop`, `newsreel` or `none` for voice only. The renderer loops the track and lowers it under narration. If the selected file is missing, check `music_available` in `studio.py doctor` and restore the package. The `--silent` preview mutes both speech and music.
- Set `min_seconds` to `90` for newly authored standard films. This checks the actual timed cut, including studio cards, before encoding. Narration may make a shot longer than its `seconds` cue. Use scenes and examples to reach the minimum. The field is optional for existing projects and silent previews can render before the voice timing is ready.
- `voice` is `khmara`, `levitan`, `file`, or `system`. Use `voice_file` on any shot with a separate narration recording. Choose `file` when every shot has one. The final shot duration follows speech with short pauses, with `seconds` as a minimum. Silent preview uses `seconds` or estimates timing.
- A shot needs `title` and `narration`. Give it one new idea, a short on-screen title and only the diagram labels needed at that moment. Add `caption` for one secondary line where needed. Add `image` for a 4:3 still and optional overlays or `clip` for clean footage. Leave room at the lower left for the titles the renderer adds to both. For a still set `zoom` between 1 and 1.15 to add a gentle push.
- Optional `voice_text` supplies the exact text to speak for one shot. Use it for pronunciation hints, expanded symbols, or a spoken paraphrase. Keep `narration` in ordinary Russian. A supplied `voice_file` takes precedence over either text.
- Optional `stress_text` is the full spoken text with U+0301 immediately after one intended vowel per target word. Match `voice_text` or, if absent, `narration`, except for case and stress marks. Example: `"narration": "Играет орган.", "voice_text": "Играет оргАн.", "stress_text": "Играет орга́н."` The marks are only for [review](voices.md#check-pronunciation-before-rendering). Explicitly mark ё with U+0301 if it is itself a target. Update this field when the words change.
- Without an image, the large shot title sits at left. Graphics use normalized coordinates in the box from pixels (348, 93) to (900, 637) in a 960×720 frame. With an image, the graphics cover that same box in screen space. A path is an array of points, e.g. `[[0.1,0.4],[0.3,0.4],[0.3,0.8]]`.
- Graphic types are `box` and `ellipse` with `bounds` `[x0,y0,x1,y1]`, `line`, `arrow`, and `flow` with `points`, and `label` with `at` and `text`. Boxes and ellipses accept `fill` and `width`. Labels accept a font `size` in pixels. Palette names are `cream`, `ink`, `steel`, `ochre`, `cold`, `hot`. Widths are 1–24 pixels. `start` and `end` between 0 and 1 give cue positions as portions of shot duration. Arrows draw progressively and `flow` walks points along the path. Set a flow's `speed` in traversals per second and `count` for the number of moving dots.
- For mixed stills and diagrams, use stills for setting, details and the payoff. Use diagrams for clearly communicating causal links and read directions.

## Local Qwen takes

A registered local voice tool returns a take manifest with `voice`, the exact spoken `text`, and an `audio` path relative to the manifest. Pass `--take /path/to/take.json` for recorded shots that need to be attached. The renderer matches `text` against `voice_text` when present and falls back to `narration`. It saves the WAVs and relative `voice_file` entries in the episode. A matching explicit take replaces the recording for every shot with that spoken text after the encoded cut passes the duration check. Keep the existing entries for shots that need no rerecording. Compare alternatives in `scripts/stress.py`. Only pass the selected one to render. Different recordings for identical text are rejected together.
