# beat films

Make short, fast films with Claude. Tell it what the film is about. It finds the footage, writes the music, cuts everything to the beat and hands you the video.

![Demo film: bold shapes cutting on the beat, a year counter, a logo wall and a red title slate](assets/demo.gif)

*This demo was made with no footage and no music samples. [Watch it with sound](assets/demo.mp4).*

## Install

You need [Node.js](https://nodejs.org) for this one line:

```bash
npx skills add priyanshuratnakar/beat-films -g
```

That's it. Claude sets up the rest the first time you use it.

<details>
<summary>Other ways to install</summary>

**Claude app:** click **Code → Download ZIP** on this page, then upload the zip as a skill in Claude.

**Claude Code, by hand:**
```bash
git clone https://github.com/priyanshuratnakar/beat-films ~/.claude/skills/beat-films
```
</details>

## Use it

Just ask. For example:

> make a 25 second film about how our company started in a garage. end on "we're just getting started"

> make a hype video for our college fest. fast cuts, 9:16 for reels

> i have 40 clips from our launch in this folder. turn them into a 20 second film

Then watch it and say what feels off, with the time:

> 0:07 feels slow. that face is cropped at 0:12. no crowd noise.

## What you get

- The film in **4:3 and 9:16** (16:9 and 1:1 also work)
- **Original music**, generated in code, so there are no samples to clear
- Cuts that land **on the beat**
- A rolling year counter, short labels, a logo wall and an end slate, if you want them
- A list of whose footage was used, so you can credit them
- A safety check for flashing, sound levels and repeated shots

## Try it without Claude

```bash
git clone https://github.com/priyanshuratnakar/beat-films && cd beat-films
python3 scripts/start.py --demo
```

This renders the demo above in a minute or two. If something is missing, it tells you what to install. To make your own:

```bash
python3 scripts/start.py my-film
```

You get a folder with a template. Every setting is explained in [references/config.md](references/config.md).

## Good to know

- Use footage you're allowed to use. The skill looks for openly licensed sources and keeps a credits list, but check it before you post.
- Claude can't hear the music. Listen to it yourself, and ask for a new tune if you don't like it.
- Check years, names and logos before you publish.

## Licence

MIT for the code. The bundled fonts, [Cal Sans](https://github.com/calcom/sans) and [Anton](https://github.com/googlefonts/AntonFont), are under the SIL Open Font License.

Made by [Priyanshu Ratnakar](https://x.com/0xratnakar).
