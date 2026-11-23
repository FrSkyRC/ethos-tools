# Ethos Tools

A collection of tools and utilities built around [FrSky Ethos](https://www.frsky-rc.com/), covering areas such as simulation, audio, translations, and more.

## Contents

- [`simulation/`](simulation/README.md) — tooling to run the Ethos WebAssembly simulator build from the command line (see [`run_wasm.js`](simulation/run_wasm.js)), useful for scripted testing, macros, and CI. Its `--serve` mode allows interactive control, and the folder is also the `ethos` Claude Code plugin, which lets Claude navigate the radio UI.

- [`audio/`](audio/) — tooling to generate the Ethos voice prompt packs (A-law, 16 kHz, mono WAV files) from per-language CSV files using text-to-speech. [`build_audio_pack.py`](audio/build_audio_pack.py) synthesizes each prompt with Google Cloud Text-to-Speech, trims silence and encodes it with SoX; [`audio_packs.json`](audio/audio_packs.json) defines the available packs (language/variant, voice, speed, silence trimming).

  Requirements: Python 3, SoX, `pip install sox google-cloud-texttospeech`, and Google Cloud credentials (`GOOGLE_APPLICATION_CREDENTIALS`). Run it from the `audio/` folder:

  ```text
  python build_audio_pack.py -p fr/femme            # one pack
  python build_audio_pack.py -p en/us -p de/default # several packs
  python build_audio_pack.py -p ALL                 # every pack
  ```

  Each pack reads its prompts from `<lang>/<lang>.csv` (columns: file path, text, options, description) and writes the WAV files under `<lang>/<variant>/`. Synthesized prompts are cached in `/var/cache/ethos`; use `--recreate-cache` to force regeneration.

### Claude Code plugins

This repository is a [Claude Code](https://claude.com/claude-code) plugin marketplace:

```text
/plugin marketplace add FrSkyRC/ethos-tools
/plugin install ethos@ethos-tools
```

More tools (translation/localization helpers, etc.) will be added here over time, each in its own subdirectory with a dedicated README.

## License

Proprietary and confidential — see individual files for copyright notices.
