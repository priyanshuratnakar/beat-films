# Config reference

Beats are quarter notes. At 129 BPM one beat is 0.465 s. Cuts can land on halves and quarters of a beat.

## film.json

```json
{
  "bpm": 129,
  "counter": {"from": 4, "to": 44, "stops": [[0, 1950], [8, 1978], [16, 2001], [28, 2023], [40, 2026]]},
  "labels": [[8, 10, "the first machine"]],
  "quotes": [[25.5, 28, "“It worked.”"]],
  "shots": [ ... ]
}
```

- Paths are relative to `film.json`.
- `counter.stops`: `[beat, year]`. `labels` and `quotes`: `[from beat, to beat, text]`.
- Shots follow one another, so `beats` is enough. Add `beat` only to double-check a position; the renderer stops if there's a gap or an overlap.
- `fonts` is optional: `{"title": "...", "slate": "...", "credit": "..."}`. Without it the bundled Cal Sans and Anton are used. They cover Latin letters only, so give your own for Hindi, Arabic, Japanese and so on.
- `grain` (default 1): film grain for the whole film, 0 for none.
- `tail` (default 0.15): extra seconds after the last beat.

### Shots

**Clip or photo** (`"type"` can be left out)

| Field | Default | Meaning |
|---|---|---|
| `src`, `in` | -, 0 | file, and where to start in seconds |
| `beats` | - | length |
| `cx`, `cy` | 0.5 | centre of the crop, 0 to 1 |
| `cx_to` | - | pan to this `cx` over the shot |
| `cx_tall`, `cy_tall`, `zoom_tall` | same as wide | framing for vertical |
| `zoom` | 1 | extra zoom |
| `push` | 0.035 | slow zoom over the shot |
| `punch` | 0.055 | small kick of zoom on the cut; 0 for a calm shot |
| `speed` | 1 | 0.5 is slow motion |
| `trim` | none | `[left, top, right, bottom]` fractions to cut off, for logos and rounded film gates. Black bars are found on their own |
| `bw`, `mute` | false | black and white; slightly less colour for stock clips |
| `exposure`, `levels` | 1, - | brightness; `[black, white]` points, such as `[6, 205]` for washed-out footage |
| `grain` | 1 | film grain, 0 for none |

**`inset`**: same fields plus `size` (0.42). A small picture on black that grows.

**`black`**: only `beats`.

**`wall`**: `folder` of logo pictures (PNG with transparency is best; convert SVG first), `noun` for the count ("startups"), `total` if the count should reach a number other than the tile count, `rest` (1) beats held at the end, `start_zoom` (2.6). Tiles land in file-name order from the centre out, so name files `01_...`, `02_...` to choose the order.

**`slate`**: `lines` (all set to one width), `credit`, `color`, `word_beats` (one per word; default starts 1.5 beats in, every half beat).

## track.json

```json
{
  "bpm": 129, "seed": 7, "key": "D", "lead": "sitar", "drums": "dhol",
  "sections": [{"type": "prologue", "beats": 4}, {"type": "intro", "beats": 12}, {"type": "build", "beats": 8},
               {"type": "silence", "beats": 4}, {"type": "drop", "beats": 4}, {"type": "wall", "beats": 8},
               {"type": "lift", "beats": 4}, {"type": "end", "beats": 8}],
  "pops": [{"beat": 32, "beats": 7, "count": 48}],
  "overlays": [{"file": "speech.wav", "in": 45.0, "out": 46.8, "end_beat": 27.6, "gain": 0.42}]
}
```

| Section | Sounds like | Use for |
|---|---|---|
| `prologue` | single big hits, drums walking under | cold open |
| `intro` | melody nearly alone, pulse arrives half way | where it started |
| `groove` | light beat | first progress |
| `hold` | everything stops but a slow line | the doubt |
| `build` | drums, opening synths, snare roll | work (multiples of 4) |
| `silence` | one low thud, then nothing | the line, the breath |
| `drop` | full band | payoff (multiples of 4) |
| `wall` | stripped back, then stacking up | logo wall (multiples of 4) |
| `lift` | the drop, a tone higher | now (multiples of 4) |
| `end` | one hit, then the melody alone | slate |

- `lead`: `sitar`, `bell` or `synth`. `drums`: `dhol` or `kit`. Match them to the subject. `drone`: false removes the held low string.
- `seed` writes a new melody. `hook` replaces it with your own: four bars of eight MIDI notes, written in D (the `key` moves them). `chords` works the same way: four lists of five notes.
- `level` on a section turns its melody up or down. `loudness` (1.95) drives the master: higher is louder and flatter.
- `pops` must match the wall: same `beat`, `beats` equal to the wall's `beats` minus `rest`, `count` equal to the number of tiles.
- `overlays` takes `beat` (start) or `end_beat` (finish). Use a clean recording with no crowd behind it.
