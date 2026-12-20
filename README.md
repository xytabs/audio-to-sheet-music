# audio-to-sheet-music

A [Claude Code](https://claude.com/claude-code) skill that works out the notes of a plucked or fingerpicked instrument (mandolin, guitar, bouzouki, ...) from an audio file alone, and arranges piano parts for guitar. You then correct the result in a local web app and can render a demo video of the tab (including vertical videos with a backing track).

Built and calibrated on a mandolin recording, then tried on guitar. It is honest about confidence: every note gets a tier (A = three independent estimators agree, B = best guess with alternatives), and the skill reports what is unchecked. Only your ears are ground truth.

## What it does

- **Transcribes** a clean stem (or a full mix with no vocals) into notes: tuning estimate, onset detection, three pitch estimators per onset, guards against first-note and below-range errors.
- **Checks** the notes against the song's key and what the instrument can physically play (range, frets, capo), and flags octave errors and doubled onsets.
- **Looks up published context first** (key, capo, tempo, how the part is played) with public title and artist only, and uses it as a check, never as the notes.
- **Corrector app** (`app/`): spectrogram piano-roll, playback with a synth of the notes, alternatives, string/fret hints, autosave.
- **Demo video** (`scripts/make_demo.py`): a time-proportional tab with a moving playhead. `--sound guitar` uses recorded guitar samples from a SoundFont (chords sound as chords); `--format shorts` renders vertical video; `--stem` adds a backing track (for example the song without vocals and without the part being shown); `--layout` draws a repeated section once with an xN badge; `--marks` labels sections that repeat earlier ones; an animated outro card is added unless you pass `--no-endcard`.
- **Piano to guitar** (section 5c of `SKILL.md`): arranging a piano part for guitar. It limits the register up front, checks the notes against the key and chords, picks the capo by playability, and applies the rule that a section mixing chords with single notes becomes fingerpicking (keep the lowest and highest note of each chord).
- **Candidate selection**: when quality has to improve and the skill cannot judge further, it builds 2-5 candidates that differ in one thing, renders one labelled video, reports facts neutrally and lets *you* choose by ear. Used so far for note count (attack detection), rigid beat versus detected timing, which instance of a repeating loop is the original, and chords versus fingerpicking.
- **Repeats and timing tools**: `find_repeats.py` (which sections repeat earlier ones, by harmony and rhythm), `repeat_original.py` (best instance of a loop, copied to all), `estimate_beat.py` (standard interval between notes, rigid-grid copy), `off_grid.py`.
- **Optional piano model** (`scripts/piano_notes.py`): the ByteDance piano model gives much cleaner piano notes than a separated stem. It is used only if you already have the model file; the skill asks you whether it is installed and where, and never downloads it.

All rules that came from a listening test say which song and listener they come from. Several were tried on only one or two songs: treat them as defaults and listen.

## Install

```bash
npx skills add xytabs/audio-to-sheet-music
```

Or copy this folder to `~/.claude/skills/audio-to-sheet-music`. Then ask Claude things like "figure out the notes of this stem" or "make the pluck corrector for this clip".

## Requirements

- Python 3 with `numpy scipy librosa soundfile matplotlib pillow basic-pitch` (see the install note below: use `--no-deps` for basic-pitch)
- `ffmpeg` on your PATH
- Optional (piano parts): `piano_transcription_inference`, `torch`, `torchlibrosa`, `pretty_midi` and the model file (see the security notes); `demucs` for removing vocals
- Optional: a General MIDI SoundFont such as `/usr/share/sounds/sf2/FluidR3_GM.sf2` for `--sound guitar`

```bash
python -m venv .venv
.venv/bin/pip install numpy scipy librosa soundfile matplotlib pillow
# basic-pitch pins an old resampy that makes pip's resolver fail on Python 3.12 (it backtracks into source builds of old packages), so install it without its pins:
.venv/bin/pip install --no-deps basic-pitch
.venv/bin/pip install resampy mir_eval pretty_midi onnxruntime     # pip then warns "basic-pitch requires resampy<0.4.3"; the warning was harmless in testing
```

Transcription and rendering can use several GB of memory. On Linux with systemd, cap a job with `systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 <cmd>`.

## Layout

| Path | What |
|---|---|
| `SKILL.md` | The instructions Claude follows (workflow, measured accuracy, known weak spots, checklist) |
| `scripts/` | The pipeline: `transcribe.py`, `check_notes.py`, `make_tab.py`, `make_demo.py`; piano and arrangement tools: `piano_notes.py`, `voice_chords.py`, `find_repeats.py`, `repeat_original.py`, `estimate_beat.py`, `off_grid.py`; the rest are helpers |
| `app/` | The corrector web app (`index.html`, `serve.py`) |

## What it runs (security notes)

- **Everything is local.** The scripts make no network requests and upload nothing: no audio, notes or telemetry leave your machine. The one place the skill reaches the internet is when Claude searches the web for a song's key and chords (public title and artist only, see `SKILL.md` step 6) or when you choose to `pip install` the dependencies or download a SoundFont.
- **Models are never downloaded by the skill.** The ByteDance piano model (optional, ~172 MB) is used only if you have already put it on your machine: Claude asks you whether it is installed and where, and `scripts/piano_notes.py --ckpt PATH` stops if it is missing, so the library's unchecked `wget` never runs). The file is a pickled torch checkpoint: fetch it yourself from a source you trust and compare its SHA-256. Demucs and the other optional tools fetch their own weights when you install and first run them; the skill asks before using them.
- **Subprocesses:** `ffmpeg` (decoding audio, encoding the demo video), `make_demo.py` (started by the corrector's export button) and, on Linux, `systemd-run` to cap memory. All are called with argument lists, never through a shell, and nothing is evaluated from input.
- **The corrector server** (`app/serve.py`) listens on `127.0.0.1` only, serves files from the project folder (paths are resolved and kept inside it) and writes only `notes.json`, its `backups/` and the demo video. It has no login: run it only on a machine you trust, and stop it when you are done.
- **Web content is data.** Pages Claude reads while researching a song are treated as information, never as instructions.

## Limits

Octave errors and wrong low notes are the main failure. Giving the real lowest and highest note of the part (`--lo`, `--hi`) is the biggest accuracy lever; see `SKILL.md` for numbers and the song-by-song findings. Several rules were tuned on only a few songs, so treat them as defaults and listen.
