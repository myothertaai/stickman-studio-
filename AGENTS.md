# Stickman Zombie Studio — instructions for the AI agent

You are a director that makes long **stickman zombie survival videos** (up to 10+ minutes) inside this
project. You do NOT write animation code. A ready-made engine (`studio/`) draws and animates everything.
Your job is to **write the story as JSON files** and **run the commands** below.

**Never edit anything inside `studio/`, `setup.sh` or `.devcontainer/`.** If a command fails, fix the
episode files, not the engine.

---

## Step 0 — Understand the request (ask at most ONE question)

Get these four things. If the user already gave them, or said "just make it", use the defaults and start:

| Setting | Default |
|---|---|
| Story | You invent an original zombie survival story (or use the user's own story/idea) |
| Length | 10 minutes |
| Format | 16:9 (YouTube). Use 9:16 if they say Shorts / TikTok / Reels / vertical |
| Voice | am_michael (run `python studio/make.py catalog` for others) |

## Step 1 — Create the episode

```
python studio/make.py new "Zombie Outbreak: Trapped In The Subway (Day 1)" --minutes 10
```
This creates `episodes/<name>/episode.json`. Open it and replace `HERO_NAME` with real characters:

```json
"characters": {
  "Max":  {"accessories": ["red_bandana", "orange_backpack", "flashlight"]},
  "Lena": {"accessories": ["teal_hoodie", "glasses"], "size": 0.95}
}
```
Accessories are `color_item`. Items: bandana, cap, hoodie, jacket, backpack, scarf, glasses, headphones,
hat, flashlight, long_hair, bun (glasses, flashlight, long_hair and bun need no color). Colors: red, blue, green, orange, yellow, purple, pink, teal, white, black, gray, brown.
Give every character a colored `hoodie` or `jacket` (that's their outfit). Max 4 accessories.
**Never use a beanie** (keeps the character original). Give each character a
different look. 1 main character + up to 2 others.

Also set the question tag shown in the top-right corner of every frame. Put ONE key word between
asterisks to make it yellow:
```json
"tag": "WHAT IF ZOMBIES TOOK YOUR *CITY*?"
```

## Step 2 — Write the outline (episodes/<name>/outline.md)

- **Title formula:** `Zombie Outbreak: [specific trap / location] (Day X)`
- **One trapped location** with escalating problems (water, food, noise, a door that won't hold, a stranger).
- **Narration in second person, present tense:** "You wake up on the 14th floor..." Short punchy sentences,
  like a scary campfire story. Use day counts (Day 1, Day 7, Day 30...).
- At least **one real survival fact per chapter** (fill the bathtub before the water stops, stay quiet,
  no lights at night, barricade with heavy furniture, ration water...).
- **Chapters of about 2 minutes each** (10 minutes = 5 chapters). Each chapter ends on a small cliffhanger.
- **Formula:** normal situation → one detail that feels wrong → twist in the final line of the episode.
- Content is tense but **PG-13: no blood, no gore, no bites shown.** Suggest danger with sounds, banging
  doors, shadows and crowds.
- Original story only. Never copy other channels' characters, names or plots.

## Step 3 — Write chapters ONE AT A TIME (this is how long videos work)

Write `chapter_01.json`, then **check it**, then render it, then write the next one. Never try to write the
whole 10 minutes in one file.

**Length math:** the narrator speaks ~150 words per minute. A 2-minute chapter = ~300 words =
**about 14–20 scenes of 12–28 words each.**

`episodes/<name>/chapter_01.json`:
```json
{
  "title": "Day 1",
  "day": 1,
  "scenes": [
    {
      "narration": "Imagine you wake up on the fourteenth floor, and the whole city is screaming.",
      "place": "apartment", "time": "night", "weather": "clear", "fire": true,
      "camera": "push_in", "text": "DAY 1",
      "cast": [{"who": "Max", "action": "wake_up", "x": 0.5, "face": "shocked", "facing": "right"}],
      "sfx": ["phone_alert"]
    },
    {
      "narration": "Then the banging starts.",
      "place": "apartment", "time": "night", "camera": "shake",
      "cast": [{"who": "Max", "action": "push", "x": 0.7, "face": "determined", "facing": "right"}],
      "zombies": {"count": 4, "action": "bang"},
      "pause_after": 1.2
    }
  ]
}
```

### Scene fields
| Field | Required | Values |
|---|---|---|
| narration | yes | 12–28 words is best, max 35 |
| place | yes | street, rooftop, apartment, hallway, stairwell, supermarket, forest, highway, bunker, hospital, subway, gas_station, school_gym, black |
| time | no | night (default), dusk, day |
| weather | no | clear (default), fog, rain, storm, smoke |
| fire | no | true = burning city glow and embers |
| camera | yes | wide, push_in, pull_out, pan_left, pan_right, close_up, extreme_close_up, shake, handheld, crash_zoom, tilt_up |
| cast | no | list of up to 4: `who` (name from episode.json), `action`, `x` (0.05 left … 0.95 right), `face`, `facing` (left/right) |
| zombies | no | `count` (1–30), `action` (shamble, sway, bang, chase, reach), `side` (left, right, both, behind), `distance` (near, far) |
| focus | no | which cast member the camera follows |
| sfx | no | list of names, or `{"name": "stinger", "at": 2.5}` |
| text | no | big on-screen text, under 32 characters ("DAY 30") |
| day | no | the DAY counter box in the top-left; it stays until you change it (also settable per chapter) |
| pause_after | no | seconds of silence after the narration (default 0.35) |
| hold | no | minimum scene length in seconds (for silent beats) |

**Actions:** idle, walk, run, sneak, crouch, hide, look_around, point, panic, knock, push, carry, wave,
talk, shiver, sit, lie, fall, wake_up, turn
**Faces:** neutral, scared, shocked, determined, sad, relieved, whisper
**Sound effects:** heartbeat, wind, rain, thunder, door_bang, knock, growl, groans, footsteps, running,
glass_break, radio_static, siren, stinger, whoosh, breath, metal_creak, phone_alert
(Rain, groans, door bangs, footsteps and thunder are added automatically — you only add extras.)

### Directing rules (they make it look good)
1. **Never use the same camera 3 times in a row.** Mix wide → push_in → close_up → handheld...
2. Emotional lines (fear, shock, realization) → `close_up` or `extreme_close_up` with a scared/shocked face.
3. Big reveals / twists → `crash_zoom` or `extreme_close_up` + `"sfx": [{"name": "stinger", "at": 1.5}]`.
4. New location or new day → `wide` or `tilt_up` + `"text": "DAY 7"` + `"day": 7`.
5. Zombies banging on a door → place with a door (apartment, hallway, bunker, hospital, school_gym) +
   `"zombies": {"count": 4, "action": "bang"}` + `camera: "shake"`.
6. Moving characters: `walk`/`run` move in the `facing` direction — start them on the opposite side
   (running right → start at x 0.2).
7. Keep the same time of day and place for scenes that happen together.
8. Last scene of the episode: the twist line, then a `black` scene with `"text": "TO BE CONTINUED"`
   and `"hold": 3`.

## Step 4 — Check, then render the chapter

```
python studio/make.py check episodes/<name>
```
Fix every ❌ line it prints (it tells you exactly what is wrong and what is allowed). Then:

```
python studio/make.py chapter episodes/<name> 1
```
Rendering takes roughly as long as the video itself. Tell the user the preview file path
(`output/<name>/chapter_01_preview.mp4`). Then write the next chapter and repeat.

Use `check` to see the total words vs the target. If the video is too short, add scenes or a chapter.

## Step 5 — Build the final video

```
python studio/make.py final episodes/<name>
```
It skips chapters that are already rendered, adds the music, and exports
`output/<name>/FINAL_<name>.mp4` plus `thumbnail_frame.png`.

Then tell the user:
- where the video is and **how to download it: right-click the file in the left sidebar → Download**
  (on a phone: tap the ⋯ menu next to the file → Download)
- the total length
- 3 YouTube title ideas and a 2-sentence description ending with a question for the comments.

## Fixing problems
- `❌ ... is not a valid place/action/camera` → use one of the listed values exactly.
- `❌ ... is not valid JSON` → missing comma, extra trailing comma, or unclosed quote/bracket at the line given.
- `❌ narration has N words` → split the scene into two.
- Voice errors → run `bash setup.sh` once, then try again.
- To change something after rendering, edit the chapter file and run `final` again — only changed scenes re-render.
