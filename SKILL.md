---
name: pluck-transcribe
description: Work out the notes of a plucked/fingerpicked instrument (mandolin, guitar, bouzouki...) from an audio file alone, then correct them in a local web "pluck corrector" (spectrogram piano-roll, playback with a synth of the notes, alternatives, string/fret hints, autosave). Use when the user asks to "figure out the notes", transcribe a stem/clip, make or update the pluck corrector, check that the notes fit the song's key and can really be played on the instrument, fix suspicious notes (too high, out of key, octave errors), or make a demo video of the result.
---

# pluck-transcribe

Audio-only note transcription for plucked strings, with honest confidence tiers and a review app. Built and calibrated on a mandolin recording, then tried on a guitar recording. Everything is in this folder: `scripts/` (pipeline), `app/` (web app template).

## 0. Before you start (ask / check, don't assume)

1. **Which instrument and tuning?** Ask; do not assume. Range is a hard constraint (notes below the lowest string are impossible): mandolin = G3 D4 A4 E5 (lowest note G3 = MIDI 55, frets ~0-17 used here). Pass `--lo` accordingly (guitar standard: 40).
2. **Best input = a clean stem of the instrument** (the isolated plucked part), from any source-separation tool you are allowed to use. In testing, a general 6-stem model's guitar stem *dropped most of the fingerpicking*, so compare a stem against the source before trusting it; if no clean stem exists and the section has no vocals, transcribe the full mix. Never score against a derived stem you suspect is incomplete.
3. **Ignore earlier tabs if the user says so** ("without using earlier notes"): start from the audio, don't copy numbers from old tab/JSON files. A tab's `source: human` flag is set on ANY edit (even a timing drag), so it never proves the pitch was checked.
4. **Python 3 plus** `numpy scipy librosa soundfile matplotlib pillow basic-pitch`, and `ffmpeg` on PATH (e.g. `python -m venv .venv && .venv/bin/pip install numpy scipy librosa soundfile matplotlib pillow basic-pitch`). `check_notes.py`, `repeat_check.py`, `merge_doubles.py`, `make_tab.py` need only numpy. Run the scripts WITHOUT `-I` (it hides sibling modules); use `-I` only for untrusted code. Below, `python` means the interpreter of that environment.
5. **Memory:** transcription and demo rendering can use several GB. On Linux with systemd, cap a job with `systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 <cmd>` so a runaway process cannot take the whole session down.

## 1. Transcribe

```bash
cd scripts      # this folder, wherever the skill is installed
python transcribe.py /path/stem.mp3 /path/appdir --lo 55          # mandolin; tuning auto-estimated
# optional memory cap: systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0 -q python transcribe.py ...
```
Writes `appdir/notes.json` (+ `notes_auto.json`, `mono.wav`). What it does:
- **Tuning** from a weighted histogram of spectral peaks (`tuning.py`). Don't use `librosa.estimate_tuning`: on the test recording it said +27 cents when the peak histogram gave +12.
- **Onsets** = log-spectral-flux peaks (100% recall on clean synth, ~8 ms early, corrected).
- **Three independent pitch estimators per onset** on the "new energy" spectrum (frame at +60 ms minus 0.6 x frame at -100 ms): harmonic-support scorer (`hs.py`), flat-template NNLS, basic-pitch. Candidates are limited to `[--lo, --hi]`.
- **Tiers:** A = all 3 agree on the exact pitch; B = best vote, alternatives listed.

### Calibrated accuracy (synthetic plucks of known pitch, 3 timbres) - quote these, don't invent better ones
| claim | exact right |
|---|---|
| tier A (all 3 agree) | **~97%** |
| exactly 2 agree | only **36%** (do NOT treat as confirmed) |
| tier B (best-vote fallback) | **~56%** exact, ~79% right pitch class; true pitch is among candidates 97% |
Real recordings are worse than clean synth: treat these as upper bounds. Re-measure with `PT_LO=55 PT_TUN=0.12 python calibrate.py`.

## 2. Known weak spots (say so to the user)
- **Octave errors.** Isolated stems have little energy below ~300 Hz; low notes appear only as overtones. A strong high peak is often a harmonic: peaks in a 2:3:4 ratio (e.g. 662/996/1335 Hz) = a lower note (E4) with a weak fundamental, not E5+B5.
- Plucked-string timbres have strong 2nd-4th harmonics, so naive "strongest peak" or template-with-steep-decay NNLS picks overtones (+12 / +19 semitones). The harmonic-support scorer counts 6 partials, gives out-of-range ones 0.3, and takes the lowest pitch within 0.04 of the best.
- Repeated plucks of a still-ringing pitch merge; notes outside the key stay suspect.
- Agreement between estimators is not proof; only the user's ears are ground truth.
- Validate any new scorer on a synth render of known pitches first. (A salience scorer that scored 2% on a synthetic control would have wrongly blamed a correct transcription.)
- **Blind fixes beat blind re-runs.** Re-running the whole analysis with a changed range reshuffled good guesses (G#4 -> A5). When a constraint changes, fix only the notes that violate it (impossible notes -> octave up, mark B?, keep the old pitch as an alternative).

## 3. Review the notes
0. **Run the automatic checks first:** `python3 scripts/check_notes.py APPDIR/notes.json [--section 0 13.5]` (plain python3 + numpy; reads `instrument` from notes.json, defaults to a mandolin; use `--open`/`--maxfret` for others, `--key E` or `--key F#m` to force a key). It only reports, it never edits. It covers both checks the user cares about:
   - **Key.** Estimates the key from a weighted pitch-class histogram (tier A / confirmed notes count double; Krumhansl profiles), prints the share of notes inside the scale and the runner-up, and flags every out-of-key note with in-key alternatives from `alts` and the semitone neighbours. Tier-A / confirmed out-of-key notes are labelled "could be a real passing note" - they are not auto-wrong. A key is a guess from the notes, and relative major/minor share the same scale, so the tonic is the weaker part. State which key you used and where it came from (the notes, not a claim about the song).
   - **Playability on the instrument.** `IMPOSSIBLE` = no string/fret within `maxfret` gives that pitch (suggests the octave that does). `outlier high/low` = 10+ / 12+ semitones from the surrounding notes (this is how overtones mistaken for very high notes get caught). `very high` = every position is fret 12+. `hard reach` = on the minimum-travel fingering, near-simultaneous notes need more than a 4-fret stretch or a hop of 6+ frets in under 0.3 s. `double detection?` = same pitch under 100 ms after itself (one pluck or a tremolo; e.g. two B4 81 ms apart). The reach check is a heuristic on one fingering, not proof; a note can be playable and still wrong (a very high note can be playable and still be an overtone).
   - **Repeats (`scripts/repeat_check.py`, also run by `check_notes.py` as `repeat disagrees`).** Fingerpicked parts repeat a short figure. If a note differs from the other occurrences of the same figure (same other notes, onset gaps within 0.06 s, figure length 4), the repeats' pitch is suggested. Users often spot this by eye ("the notes after it follow the same structure"); this makes it systematic. Never auto-applied. Calibrated on synthetic repeated figures with random corruption (`calibrate_repeats.py`): suggestions labelled `strong` (3+ repeats agree, the note was a guess) were ~95% right when the repeats are exact, ~82% with 5% genuine variation, ~61% with 15%; `weak` (only 2 repeats agree) are about a coin flip: listen first. It catches only ~15-30% of the wrong notes (it needs 3+ clean repeats), and a genuine variation in a repeat looks like an error, so treat it as a lead for the ear, not a verdict. Limits: exact-index alignment (one missed or extra note inside a figure hides that figure), exact pitches only, no transposed repeats. On one real mandolin recording it flagged two notes, both also in the note's own alternatives list; neither was verified by ear.
1. **Range:** anything below the instrument's lowest note -> move up an octave (in testing this hit 5 notes, one of which all three estimators had agreed on, so agreement alone is not safe).
2. **High notes:** `review_high.py mono.wav notes.json --min 80 --tuning-cents 12`. For each: is the energy really the 2nd-5th harmonic of a lower in-key candidate with a strong fundamental? Out-of-key (A#, F, G, C in E major)? Check the surrounding melodic figure. Typical fix: move the note down one or two octaves to the in-key pitch whose harmonic it really is.
3. **Structure:** fingerpicked parts repeat a figure (e.g. four descending melody notes plus a low bass note). Use the user's observations about structure as evidence, together with partial analysis.
4. Mandolin feasibility: a note near the top of the range (e.g. fret 11 on the E string) can be playable yet implausible; notes below G3 are impossible. Hand reach is only checked heuristically by `check_notes.py`.

## 4. The corrector app
```bash
python build_app.py APPDIR stem.mp3 APPDIR/mono.wav    # spec.png, stem.mp3, index.html, serve.py
cd APPDIR && python3 serve.py 8767        # http://127.0.0.1:8767  (no-store headers, so a plain refresh shows updates)
```
Features: pitch-row spectrogram with notes (green A, amber B?, blue = pitch confirmed by the user, red outline = out of key), red band below the instrument's range, play stem / notes / both / stem-left-notes-right, speed down to 1/4, loop selected note, drag notes in time+pitch, double-click to add, arrows (semitone/octave, 5/25 ms nudge), Enter = confirm and jump to next unconfirmed, `[` `]` navigate, `P` hear note, undo, string/fret positions, alternatives buttons, filters, download JSON/text. Autosaves to `notes.json` with timestamped backups in `backups/`. A timing drag does not mark the pitch as confirmed (only pitch change or Enter does).
`notes.json` carries `instrument` (names, open-string MIDI, maxfret, min_pitch) so the same app works for other tunings.

**Editing files while the app is open:** the open page autosaves from its own state and will overwrite your edit. Back up `notes.json` to `backups/`, apply the edit, and tell the user to RELOAD before editing. Preserve notes with `checked`/`tEdited`/`added`, and keep deleted notes deleted. `notes_auto.json` is the "reset to automatic" source: keep it consistent with range fixes.

## 5. Typical session flow
transcribe -> report tiers honestly (+ render a real-left/synth-right wav if useful) -> user listens -> user reports spots ("5th note too high") -> check against audio + figure structure, suggest, apply with backup -> review high/out-of-range notes -> note new facts for the project. Keep answers short: what changed, the evidence, what is still uncertain.

## 5b. Clean doubled onsets, then make the tab
- `scripts/merge_doubles.py notes.json mono.wav notes_merged.json` merges same-pitch notes closer than 0.12 s (not possible to pluck that fast) and keeps the onset with the biggest loudness jump. Writes a new file. On one guitar stem it cut 65 -> 49 notes (16 pairs); on a mandolin clip there were almost none, so check_notes' `double detection?` count tells you whether you need it. Not ear-verified.
- `scripts/make_tab.py notes.json out.txt --compare` compares capos 0-9; then `--capo N` writes the tab (guitar by default; `--open/--names` for other instruments). `transcribe.py --instrument guitar --lo 40 --hi 88` for guitar.
- check_notes' `outlier high` flag fires on real octave leaps inside arpeggios (an octave leap inside a repeating arpeggio): look at the repeating figure before moving such a note.

## 6. Demo of the result
`python scripts/make_demo.py APPDIR/notes.json demo.mp4 --section 0 13.5 --stem stem.mp3`
Renders an mp4: a time-proportional tab (spacing = real timing) with a moving playhead, each note flashing as it sounds, the current note name/string/fret top right, and colours for sure / guess (?) / out of key (!). Audio is a synth of the notes (Karplus-Strong at 4x oversampling, tuning offset taken from notes.json, so the pitches are right); with `--stem` the real recording is on the left channel and the synth on the right, so the user can hear any wrong note immediately. Defaults to mandolin; for guitar use `--open 40,45,50,55,59,64 --names E,A,D,G,B,e --capo N`. Notes that cannot be played on the chosen instrument/capo are listed as a warning and drawn as grey `x`.
Verified: the first audio onset lands at lead-in + first note time in the file (measured), and frames were checked by eye. Not verified: a full playback by a person.
Guitar note: transposing a part down n semitones gives the same shapes as raising the capo by n, so "play it in D" and "capo 3 instead of 5" are the same fingering. Compare capos with highest fret, open-string notes and hand travel, not just one cost number. Keep the faithful full-part tab as the default and offer simplifications (bass up an octave, melody only) only as options.

## Files
`scripts/`: `ptcfg.py` (env config PT_LO/PT_HI/PT_TUN), `tx.py` (STFT, onsets, attack spectrum, NNLS templates), `hs.py` (harmonic-support scorer), `cons.py` (3 estimators + tiers), `tuning.py`, `transcribe.py`, `calibrate.py`, `review_high.py`, `build_app.py`, `check_notes.py` (key + playability + repeats report), `repeat_check.py` (repeat-based suggestions), `calibrate_repeats.py` (synthetic test of it), `make_demo.py` (tab + synth video). `app/`: `index.html`, `serve.py`.
