# audio-to-sheet-music

A [Claude Code](https://claude.com/claude-code) skill that works out the notes of a plucked or fingerpicked instrument (mandolin, guitar, bouzouki, ...) from an audio file alone. You then correct the result in a local web app and can render a demo video of the tab.

Built and calibrated on a mandolin recording, then tried on guitar. It is honest about confidence: every note gets a tier (A = three independent estimators agree, B = best guess with alternatives), and the skill reports what is unchecked. Only your ears are ground truth.

## What it does

- **Transcribes** a clean stem (or a full mix with no vocals) into notes: tuning estimate, onset detection, three pitch estimators per onset, guards against first-note and below-range errors.
- **Checks** the notes against the song's key and what the instrument can physically play (range, frets, capo), and flags octave errors and doubled onsets.
- **Corrector app** (`app/`): spectrogram piano-roll, playback with a synth of the notes, alternatives, string/fret hints, autosave.
- **Demo video** (`scripts/make_demo.py`): a time-proportional tab with a moving playhead; the real recording plays on the left channel and the notes on the right, so a wrong note is audible. `--sound guitar` uses recorded guitar samples from a SoundFont; `--format shorts` renders vertical video.
- **Piano to guitar**: arranging a piano part for guitar (see section 5c of `SKILL.md`).

## Install

```bash
npx skills add xytabs/audio-to-sheet-music
```

Or copy this folder to `~/.claude/skills/audio-to-sheet-music`. Then ask Claude things like "figure out the notes of this stem" or "make the pluck corrector for this clip".

## Requirements

- Python 3 with `numpy scipy librosa soundfile matplotlib pillow basic-pitch`
- `ffmpeg` on your PATH
- Optional: a General MIDI SoundFont such as `/usr/share/sounds/sf2/FluidR3_GM.sf2` for `--sound guitar`

```bash
python -m venv .venv && .venv/bin/pip install numpy scipy librosa soundfile matplotlib pillow basic-pitch
```

Transcription and rendering can use several GB of memory. On Linux with systemd, cap a job with `systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 <cmd>`.

## Layout

| Path | What |
|---|---|
| `SKILL.md` | The instructions Claude follows (workflow, measured accuracy, known weak spots, checklist) |
| `scripts/` | The pipeline: `transcribe.py`, `check_notes.py`, `make_tab.py`, `make_demo.py`, ... |
| `app/` | The corrector web app (`index.html`, `serve.py`) |

## Limits

Octave errors and wrong low notes are the main failure. Giving the real lowest and highest note of the part (`--lo`, `--hi`) is the biggest accuracy lever; see `SKILL.md` for numbers and the song-by-song findings. Several rules were tuned on only a few songs, so treat them as defaults and listen.
