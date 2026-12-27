---
name: beat-films
description: Makes a short, fast, music-driven film end to end - archive and stock footage hard-cut to the beat, an original track written in code, a rolling year counter, a wall of logos, and a title slate, delivered in 4:3 and 9:16. Use this whenever someone wants a hype film, montage, launch or manifesto video, "history of X" or "founders of X" edit, a sizzle reel, or says "make a video like this one" about a fast-cut reference, even if they never say the word montage. Also use it to measure how a reference video is paced, or to fix a cut that feels slow, sloppy or off the beat. Not for talking-head edits, screen recordings, tutorials or subtitling an existing video.
---

# Beat films

A 15 to 50 second film that makes people feel something and share it. The method: write the story in beats, find real footage, write music to the same beat grid, cut hard on it, then check the result with numbers and with your eyes.

Everything is placed in **beats, not seconds**. The track and the picture are generated from the same numbers, so they stay locked however often you change the edit.

## Before you start

Commands below use `$SKILL` for the folder this file is in. Use the full path if your shell forgets variables between commands. Do the setup yourself instead of asking the person to:

```bash
SKILL=/path/to/beat-films
python3 $SKILL/scripts/start.py my-film     # checks ffmpeg and Python packages, then makes the project folder
```
If something is missing, the script prints the exact install command. Run it, then run the script again. `start.py --demo` renders a small film from shapes drawn in code; use it if you want to see the tools work before you have footage.

Agree on three things, in one message, then get on with it: what the film should make people feel, who should share it, and the words on the last frame. If the person has no strong view, propose all three and start. Don't ask them to choose clips: people who want this film want to be shown a cut, not handed homework. Choose the footage yourself and let them react. If they already have footage, use that first.

## Steps

### 1. Measure a reference, if there is one
If the person shares a video whose pace they like, measure it. If not, use the numbers in `references/story.md` and skip this step.
```bash
python3 $SKILL/scripts/analyze_pacing.py reference.mp4 --board pacing.png --json pacing.json
```
Look at frames too (`python3 $SKILL/scripts/contact_sheet.py reference.mp4 ref.jpg`). Write down the length, cuts per second, cuts in the first three seconds, where it slows down, and what the last frame does. Borrow the *structure and pace*, not the shots, the music or the wording.

### 2. Write the story in beats
Read `references/story.md`. It has the arc that works and a beat map to start from. Decide what each stretch of the film says before looking for footage; otherwise you end up with a nice pile of clips and no film.

### 3. Find footage and keep a credits list
Read `references/sourcing.md` before downloading anything. Log every source in `credits.md` as you go, because rebuilding it later is miserable.

Pick in-points by looking, never by guessing:
```bash
python3 $SKILL/scripts/contact_sheet.py clips/factory.mp4 sheet.jpg --count 48
```

### 4. Write the track
```bash
python3 $SKILL/scripts/make_track.py track.json track.wav
```
Sections in `track.json` must add up to the same beats as the film. Change `seed` for a new melody. `references/config.md` lists the sections and fields. You can't hear the result, so say so and ask the person to listen once.

### 5. Look before you render
```bash
python3 $SKILL/scripts/render_film.py film.json --board board.jpg
python3 $SKILL/scripts/render_film.py film.json --shape 9x16 --board board_tall.jpg
```
The board shows one frame per shot in seconds of work; a render takes minutes. Go through it asking: is there a face early? Does any shot repeat, or nearly repeat? Is a face cropped in the tall version (set `cx_tall`)? Is any shot blurry, smeared or blank? Does the year match what's on screen? Fix, and look again.

### 6. Render both shapes
```bash
python3 $SKILL/scripts/render_film.py film.json --shape 4x3 --audio track.wav --out film_4x3.mp4
python3 $SKILL/scripts/render_film.py film.json --shape 9x16 --audio track.wav --out film_9x16.mp4
```
If only the sound changes, use `--remux` and skip the render.

### 7. Check it
```bash
python3 $SKILL/scripts/check_film.py film_4x3.mp4 --bpm 129 --film film.json
```
Run it on both shapes. It fails if anything flashes more than three times in a second. That one is not a matter of taste: it can trigger seizures. Then pull a few frames from the finished files and look at them.

### 8. Hand over one film
Send one film in two shapes, named so it's obvious which is which. If you made several versions along the way, say which one to post and why, once. A folder of near-identical files leaves the person asking "which one do I use?", and changing your recommendation every time they ask is worse.

Tell them honestly what you couldn't check (how the music feels, names or dates you took from memory, logos that may be out of date) and whose footage needs a credit.

## What makes it good

These come from real rounds of feedback, including versions that got rejected.

- **A face in the first second.** People stop scrolling for people.
- **Hard cuts only.** No dissolves, no slides, no light leaks. The energy comes from the cut landing on the drum.
- **Change of pace is the feeling.** Constant speed goes numb. Slow start, build, a true stop, then the drop. A cut made only of fast shots tests well on paper and reads as "no soul".
- **Never use a shot twice.** Viewers notice at once and it looks cheap. A bookend is the one exception: opening and closing on the same person.
- **Show people doing things.** Hands, factories, launches, crowds. Avoid slates of text standing in for footage you couldn't find.
- **One typeface through the film**, big and white. The end slate may have its own.
- **Real logos, untouched.** Typing company names on coloured tiles looks like a placeholder.
- **No fake nostalgia.** Burns, polaroid frames and added scratches fight with real archive footage, which already has its own texture.
- **Keep real crowd sound out from under the music.** Applause and room noise mixed low sound like a fault. If you use a real recording, use one line, in the clear, during the silence.
- **When someone says "it feels off", ask which second.** Then fix that shot. Don't rebuild a film they mostly love.

## Things not to do

- Don't rip videos from YouTube or social media, and don't lift a reference film's music or shots. If the person gives you someone else's edit to use, tell them to credit it.
- Don't name or identify a person from their face. Use footage where the source says who it is.
- Don't put words in a real person's mouth, or cut real footage to show something that didn't happen.
- Check every year and claim that appears on screen against a source. A wrong date is what the replies will be about.
