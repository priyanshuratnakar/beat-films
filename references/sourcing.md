# Finding footage you're allowed to use

## Where to look

| Need | Source | Licence to check |
|---|---|---|
| Archive film, newsreels | Internet Archive (Prelinger and public-domain collections), Wikimedia Commons, national archives | per item |
| Space, science | NASA, ESA, national agencies' own pages | usually open with a credit; each has its own terms |
| Government events, launches | official channels that publish under an open licence, or their copies on Commons | per item |
| Cities, factories, hands, faces | Pexels, Pixabay, Coverr, Mixkit | free licence, no credit needed but polite |
| Photos of inventions, machines, documents | Wikimedia Commons, museum open-access pages | per item |
| Logos | Wikimedia Commons, Simple Icons, SVG Logos, or the company's press kit | trademark still applies: show it unaltered and don't imply endorsement |
| Fonts | two are bundled; `scripts/get_font.py` fetches others | mostly OFL |

"I found it on YouTube" is not a source. If the only copy of a moment is on someone's channel, ask the person whether they have a file or permission, or find another picture of the same event.

Footage the person hands you is theirs to vouch for. If it is another creator's edit, say once that it needs a credit, then use it as they asked.

## Keep `credits.md` as you go

```
| File | What it shows | Source page | Author | Licence | Used at |
```
Fill it in when you download. It becomes the reply under the post.

## Choosing shots

- Watch for watermarks, burnt-in subtitles and channel logos. Crop with `trim` or drop the clip.
- Prefer movement: a hand, a train, a launch. A still photo works for an object (`push` 0.06 to 0.1), not for a crowd.
- Gather about twice as many clips as the film has shots, from different places, ages and people. Ten skyline drones make a tourism ad.
- Stock clips look too clean beside archive film. Set `"mute": true` to take their colour down slightly so they sit together.
- For old, small or interlaced footage, deinterlace first: `ffmpeg -i in.mpg -vf bwdif -crf 14 out.mp4`.

## Truth

- A year on screen is a claim. Match it to the footage, or to when the thing happened, and check it.
- A stock clip of a city "in 2014" is an illustration. Say so in the handover if someone might take it as archive.
- With company lists, check the definition (is it really a unicorn, was it founded there?) and expect replies about whoever is missing. Name the gaps before you post.
- Label people only when the source names them.
