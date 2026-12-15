# Set up a local narrator

On a new host, the agent follows this guide when the chosen voice is unavailable. Reuse an existing voice MCP server or local config whenever possible. The renderer reads `SSS_VOICE_COMMAND` as a JSON argument list. For a direct adapter call, look for a local `.sss-voice/voices.json` and pass its path through `--config`. Prepare only the requested preset. The episode defaults to Khmara. Select Levitan when requested.

## 1. Install the engine and download a Base checkpoint

Use Python 3.11 in an isolated environment, FFmpeg on PATH, and a workspace cache such as `.sss-voice`. Run the following installation in that environment. Keep the environment separate from the voice config so the config, downloaded weights and recorded WAVs can move together. On Windows, use the environment's Python and `Scripts` paths.

**Apple Silicon with MLX**

```sh
python -m pip install mlx-audio huggingface_hub
hf download mlx-community/Qwen3-TTS-12Hz-0.6B-Base-4bit --local-dir .sss-voice/model
```

Use the included `qwen_mlx.py` adapter. [Checkpoint](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-0.6B-Base-4bit) · [MLX Audio](https://github.com/Blaizzy/mlx-audio)

**PyTorch on CPU or NVIDIA CUDA**

```sh
python -m pip install qwen-tts soundfile huggingface_hub
hf download Qwen/Qwen3-TTS-12Hz-0.6B-Base --local-dir .sss-voice/model
```

Use the included `qwen_torch.py` adapter. Install a PyTorch build appropriate for the machine. CUDA is optional. CPU takes longer. If the host's PyTorch stack works better in WSL, set up the environment there. [Official checkpoint](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base) · [Qwen voice cloning](https://github.com/QwenLM/Qwen3-TTS#voice-clone) · [PyTorch installation](https://pytorch.org/get-started/locally/)

On Windows, run the setup from the episode folder in PowerShell. Install the appropriate PyTorch build into this environment if you need a specific CPU or CUDA build.

```powershell
py -3.11 -m venv .voice-venv
$VoicePython = (Resolve-Path .\.voice-venv\Scripts\python.exe).Path
& $VoicePython -m pip install qwen-tts soundfile huggingface_hub
& .\.voice-venv\Scripts\hf.exe download Qwen/Qwen3-TTS-12Hz-0.6B-Base --local-dir .sss-voice/model
```

## 2. Prepare the speaker WAV and transcript

Use a speech sample cleared for your intended use. The links help identify the recordings. Keep model files, voice samples and personal settings outside the plugin. Identify synthetic narration when sharing the result.

- **Khmara**. Locate the opening narration in Pavel Klushantsev's «Дорога к звёздам» (1957). Use the phrase «Но ни разу ещё не отрывался человек от своей планеты» as the cue. In the copy used to develop this preset, the clip starts at about 01:47.5 and runs for about 4.5 seconds. Check the spoken cue in the available copy, since cuts and title lengths differ. Use a copy that can be downloaded or a local copy. [Film and spoken cue](https://www.youtube.com/watch?v=aowc1hfKNNs) · [Archive listing](https://archive.org/details/road-to-the-stars-1957) · [Downloadable archive MP4](https://archive.org/download/road-to-the-stars-1957/Road%20To%20The%20Stars%20%281957%29%20.mp4)
- **Levitan**. On the Wikimedia file page, download the original OGG. The starting words are «Говорит Москва. Акт о военной капитуляции». Use the exact words heard in the cut. For a different recording or excerpt, transcribe from that recording. [Wikimedia Commons recording](https://commons.wikimedia.org/wiki/File:Levitan_Germany_surrender.ogg) · [Original OGG](https://upload.wikimedia.org/wikipedia/commons/6/6d/Levitan_Germany_surrender.ogg)

Find roughly 3–10 seconds of uninterrupted speech from one narrator. Prefer a clean excerpt. When the source has a score underneath, isolate the dialogue with an installed local separation tool or choose a cleaner excerpt. Listen for bleed, dropouts, clipped syllables and voices from other people. Write the cleaned clip to a mono WAV and verify the full transcript. Use a source recording that the user may use, or a provided recording of the chosen voice when public files are unavailable.

```sh
ffmpeg -ss START -i source.ext -t LENGTH -vn -ac 1 -ar 24000 .sss-voice/khmara.wav
```

Substitute the measured start, duration and filename. For a score under the archive speech, use the local Inworld offline model. Extract into a separate raw file first, then write the cleaned reference.

```sh
python -m pip install inworld-voice-isolation
hf download inworld/voice-isolator denoiser.safetensors --local-dir .sss-voice/isolator
voice-isolate .sss-voice/khmara-raw.wav .sss-voice/khmara.wav \
  --model .sss-voice/isolator/denoiser.safetensors --no-background
```

[Voice Isolator](https://github.com/inworld-ai/voice-isolator) · [Offline weights](https://huggingface.co/inworld/voice-isolator)

Store a short transcript in `.sss-voice/voices.json`. Include only references already prepared. For example, after preparing the two clips:

```json
{
  "model": "model",
  "voices": {
    "khmara": {
      "audio": "khmara.wav",
      "transcript": "Но ни разу ещё не отрывался человек от своей планеты."
    },
    "levitan": {
      "audio": "levitan.wav",
      "transcript": "Говорит Москва. Акт о военной капитуляции."
    }
  }
}
```

Paths inside `voices.json` resolve relative to the config. Adjust the transcripts to exactly match the actual recordings. A clip from the user's own voice can be used with the same workflow.

## 3. Synthesize and render

Resolve the adapter next to `studio.py` in the installed skill. Run one short check, using the Python environment that contains the chosen voice engine.

```sh
python "$SKILL_ROOT/scripts/qwen_mlx.py" --config .sss-voice/voices.json \
  --voice khmara --text "Проследим, куда уходит тепло." --output .sss-voice/check.wav
```

Swap the adapter filename for `qwen_torch.py` on PyTorch. Check that the take contains the complete line in Russian and clean speech. Qwen uses the reference WAV plus its transcript and synthesizes each final shot's text. Set `--voice levitan` for Levitan. Record each final shot into `media/narration` and put its relative path in that shot's `voice_file`, then render the episode. To have `studio.py render` invoke the adapter directly, export its command as a JSON array from the episode directory. Use the Python from the voice environment and the same adapter as the test line.

```sh
export SSS_VOICE_COMMAND="$(python -c 'import json, sys; print(json.dumps([sys.executable, *sys.argv[1:]]))' \
  "$SKILL_ROOT/scripts/qwen_mlx.py" --config "$PWD/.sss-voice/voices.json")"
```

On Windows, set `$SkillRoot` to the actual skill folder containing `SKILL.md`. From the episode folder use the PyTorch environment created above.

```powershell
$Adapter = Join-Path $SkillRoot 'scripts/qwen_torch.py'
$VoiceConfig = (Resolve-Path .\.sss-voice\voices.json).Path
& $VoicePython $Adapter --config $VoiceConfig --voice khmara --text 'Проследим, куда уходит тепло.' --output .sss-voice/check.wav
$env:SSS_VOICE_COMMAND = ConvertTo-Json -Compress -InputObject @($VoicePython, $Adapter, '--config', $VoiceConfig)
```

For a Codex host that needs its approved local voice tool to access Metal, install the `mcp` SDK in the environment where the adapter runs. Resolve both Python and `SKILL_ROOT` to actual paths at registration time. Create the local `.sss-voice/takes` folder, then register the stdio tool through the host:

```sh
python -m pip install 'mcp>=1.10,<2'
PYTHON="$(python -c 'import sys; print(sys.executable)')"
VOICE_DIR="$PWD/.sss-voice"
mkdir -p "$VOICE_DIR/takes"
codex mcp add sss_voice -- "$PYTHON" -I "$SKILL_ROOT/scripts/voice_mcp.py" \
  --output-dir "$VOICE_DIR/takes" --provider \
  "$PYTHON" "$SKILL_ROOT/scripts/qwen_mlx.py" --config "$VOICE_DIR/voices.json"
```

Here `VOICE_DIR` is the actual voice cache selected for the installation. Use the actual backend script for the machine. The synthetic takes are local files. The host may ask to approve the tool call. Use a supported approval for this specific tool and keep the sandbox settings for other tools. A different harness can register the same stdio tool or invoke the adapter directly.

## Check pronunciation before rendering

Keep the chosen narrator, Base checkpoint, reference recording, transcript and recording pipeline unchanged. The optional detector only examines speech. It never generates a voice.

1. Check terms, names and homographs in context. Consult a [pronunciation dictionary](https://gramota.ru/biblioteka/slovari/russkoe-slovesnoe-udarenie/udareniya) for uncertain cases. Use ё and spell out numbers, units and abbreviations. Keep captions and `narration` in normal spelling. Start with plain speech. Do not blanket-mark Qwen input with acute accents.
2. On each risky shot, copy the exact spoken line to `stress_text` and add a combining acute (U+0301) after each target vowel. The renderer sends only `voice_text` or `narration` for synthesis. For example, use `"narration": "Как же биткоин защищает деньги?", "stress_text": "Как же битко́ин защищает деньги?"`. Check repeated words separately by position.
3. Record the full shot. A correct short sample can fail in a paragraph. Check every marked word in the recorded WAV using the command below. With no detector, the same command lists targets and possible retakes. Listen when possible. Speech recognition can find dropped or distorted words but cannot certify stress.
4. Keep a good first take. For a missed target, try up to three further takes, one change at a time. Stop early after a good reading. Keep a record of the text, seed, file and result. Preserve the other shots.
   - Retry plain text with `seed` set to 113 or 203 in `sss_voice.synthesize_shot`, or pass `--seed 113` to the bundled MLX or PyTorch adapter. The ordinary first take uses 62. Repeating the same seed and text may repeat an error. On older MCP hosts that lack this field, use the direct adapter or change the spoken context. Omit the option for providers without seed support.
   - Try the suggested `alternative` in a separate take. It capitalizes only the target vowel, for example «оргАн». Do this selectively. It can fail or change nearby sounds. For repeated errors try natural context, such as a person's full name, or start a short sentence with the ambiguous term. Keep the facts unchanged.
   - Inspect the resulting audio again. Check all marked words, diction, tempo and resemblance to the reference. If all attempts fail, rephrase without losing the meaning, or flag the term and provide the relevant audio. Never silently change to another voice or stress-tuned checkpoint.
5. Keep the chosen text exactly in `voice_text` if it differs from `narration`. Update `stress_text` after rewording. Pass just that take to the renderer. For a retake, supply the final matching manifest via `--take`. The renderer preserves unrelated recordings. If using the direct adapter, keep the checked WAV under a relative `voice_file` path to avoid synthesizing it again.

### Review a marked shot

Run from the skill folder. Without `--take`, the tool inspects existing `voice_file` entries. Omit `--shot` to review all marked shots together. A single shot can be compared with several manifests with matching voice and words. Differences in case are allowed in review. Reworded lines require updated text and a separate review with the matching WAV. All times are seconds from the beginning of each WAV.

```sh
python scripts/stress.py episode.json
python scripts/stress.py episode.json --shot 1 --take first/take.json --take second/take.json --meter PATH_TO_METER --encoder PATH_TO_ENCODER
```

Look for the local voice cache and any already prepared detector near the voice setup or workspace. Use its Python environment. Pass the directories containing `meter2.py` with `head.pt`, and the Russian encoder with `model.safetensors`. The output is JSON. `match` and `mismatch` are detector estimates. Missing words, alignment below 0.70, or a gap below 0.35 between the top two vowels give `uncertain`. Inspect uncertain clips by ear. A manual report without a detector never claims a match. The script does not attach or overwrite takes.

### Optional offline detector for local research

The skill runs without these weights. Reuse an existing installation when available. Keep the detector out of the voice environment and plugin. The [meter2 authors](https://huggingface.co/siriusfreak/qwen3-tts-12hz-1.7b-ru-stress-cf/tree/c16b3af3db3095120efc1ebb73f6522442bcb3b1/meter) describe it as a research tool. Check its terms for the intended use. The adapter verifies the two detector files by SHA-256, loads the encoder locally, and makes no network requests.

For an optional research installation use Python 3.11 in a separate environment. The local test used Torch and TorchAudio 2.8.0 with the forced-alignment API. Use a compatible pair for your platform. Fetch only the detector files and encoder. No alternate TTS model is needed. The last step writes a local SafeTensors copy of the encoder. It needs extra storage during conversion.

```sh
python -m pip install torch==2.8.0 torchaudio==2.8.0 transformers==4.57.6 librosa==0.11.0 soundfile safetensors huggingface_hub
hf download siriusfreak/qwen3-tts-12hz-1.7b-ru-stress-cf meter/meter2.py meter/head.pt --revision c16b3af3db3095120efc1ebb73f6522442bcb3b1 --local-dir .sss-voice/stress
hf download jonatasgrosman/wav2vec2-large-xlsr-53-russian config.json preprocessor_config.json vocab.json pytorch_model.bin --revision 2329100508896c6d9b157019803ab5601e6f3406 --local-dir .sss-voice/stress/encoder
python -c "from transformers import Wav2Vec2ForCTC as C; path='.sss-voice/stress/encoder'; C.from_pretrained(path, local_files_only=True, weights_only=True).save_pretrained(path, safe_serialization=True)"
```

Use `.sss-voice/stress/meter` and `.sss-voice/stress/encoder` as the respective directories. Resolve them against the chosen cache location. Check one marked take before processing a whole film.
