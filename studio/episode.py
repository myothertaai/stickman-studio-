"""Loading, checking and fixing episode files.

Errors are written in plain language so a free AI model can fix its own files.
"""
import difflib
import glob
import json
import math
import os
import re

from . import catalog as C

DEFAULT_EPISODE = {
    "title": "Untitled",
    "target_minutes": 10,
    "format": "16:9",
    "voice": "am_michael",
    "voice_speed": 1.0,
    "captions": True,
    "music": True,
    "fps": 24,
    "hud": True,
    "tag": "",
    "characters": {},
}


class EpisodeError(Exception):
    pass


def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s[:48] or "episode"


def _suggest(value, options):
    m = difflib.get_close_matches(str(value), list(options), n=1, cutoff=0.5)
    return f" Did you mean '{m[0]}'?" if m else ""


def _one_of(value, options, what, errs, where):
    if value not in options:
        errs.append(f"{where}: '{value}' is not a valid {what}.{_suggest(value, options)} "
                    f"Valid: {', '.join(options)}")
        return False
    return True


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise EpisodeError(f"{os.path.basename(path)} is not valid JSON (line {e.lineno}, column {e.colno}): {e.msg}. "
                           "Check for a missing comma, a trailing comma, or an unclosed quote/bracket.")


def load_episode(folder):
    path = os.path.join(folder, "episode.json")
    if not os.path.exists(path):
        raise EpisodeError(f"No episode.json in {folder}. Create one with:  python studio/make.py new \"Your title\"")
    ep = dict(DEFAULT_EPISODE)
    ep.update(load_json(path))
    errs = []
    if ep["format"] not in ("16:9", "9:16"):
        errs.append("episode.json: format must be \"16:9\" (YouTube) or \"9:16\" (Shorts/TikTok/Reels).")
    if not isinstance(ep["characters"], dict) or not ep["characters"]:
        errs.append("episode.json: 'characters' must list at least one character, e.g. "
                    "{\"Max\": {\"accessories\": [\"red_bandana\", \"orange_backpack\"]}}")
    else:
        for name, spec in ep["characters"].items():
            for a in spec.get("accessories", []):
                a2 = str(a).lower()
                if "beanie" in a2:
                    errs.append(f"episode.json: character {name}: no beanies — keep the character original. "
                                "Use a cap, hoodie, bandana, hat or headphones instead.")
                    continue
                item = a2.split("_", 1)[1] if "_" in a2 and a2.split("_", 1)[0] in C.COLORS else a2
                if item not in C.ACCESSORY_ITEMS:
                    errs.append(f"episode.json: character {name}: unknown accessory '{a}'.{_suggest(item, C.ACCESSORY_ITEMS)} "
                                f"Write color_item, items: {', '.join(C.ACCESSORY_ITEMS)}; colors: {', '.join(C.COLORS)}")
            if len(spec.get("accessories", [])) > 4:
                errs.append(f"episode.json: character {name}: use at most 4 accessories so they stay readable.")
    try:
        ep["target_minutes"] = float(ep["target_minutes"])
    except (TypeError, ValueError):
        errs.append("episode.json: target_minutes must be a number, e.g. 10")
    if errs:
        raise EpisodeError("\n".join(errs))
    ep["W"], ep["H"] = (1920, 1080) if ep["format"] == "16:9" else (1080, 1920)
    ep["folder"] = folder
    ep["slug"] = os.path.basename(os.path.normpath(folder))
    return ep


def chapter_files(folder):
    return sorted(glob.glob(os.path.join(folder, "chapter_*.json")))


def normalize_scene(sc, ep, where, errs, warns):
    if not isinstance(sc, dict):
        errs.append(f"{where}: each scene must be an object {{...}}")
        return None
    out = {}
    narr = sc.get("narration", "")
    if not isinstance(narr, str):
        errs.append(f"{where}: 'narration' must be text")
        narr = ""
    out["narration"] = narr.strip()
    nw = len(out["narration"].split())
    if nw > 40:
        errs.append(f"{where}: narration has {nw} words. Keep each scene under 35 words — split it into two scenes.")
    elif nw > 30:
        warns.append(f"{where}: narration has {nw} words; 12–28 words per scene keeps the visuals moving.")
    if nw == 0 and not sc.get("hold"):
        errs.append(f"{where}: narration is empty. Add narration, or add \"hold\": 2 for a silent beat.")
    out["place"] = sc.get("place", "")
    _one_of(out["place"], list(C.PLACES), "place", errs, where)
    out["time"] = sc.get("time", "night")
    _one_of(out["time"], C.TIMES, "time", errs, where)
    out["weather"] = sc.get("weather", "clear")
    _one_of(out["weather"], C.WEATHER, "weather", errs, where)
    out["fire"] = bool(sc.get("fire", False))
    out["camera"] = sc.get("camera", "wide")
    _one_of(out["camera"], list(C.CAMERAS), "camera", errs, where)
    cast = sc.get("cast", []) or []
    if not isinstance(cast, list):
        errs.append(f"{where}: 'cast' must be a list [...]")
        cast = []
    if len(cast) > 4:
        errs.append(f"{where}: at most 4 characters per scene.")
    out["cast"] = []
    for k, c in enumerate(cast):
        w2 = f"{where} cast #{k + 1}"
        if not isinstance(c, dict):
            errs.append(f"{w2}: must be an object like {{\"who\": \"Max\", \"action\": \"idle\"}}")
            continue
        who = c.get("who", "")
        if who not in ep["characters"]:
            errs.append(f"{w2}: '{who}' is not in episode.json characters.{_suggest(who, ep['characters'])} "
                        f"Characters: {', '.join(ep['characters'])}")
        action = c.get("action", "idle")
        _one_of(action, list(C.ACTIONS), "action", errs, w2)
        face = c.get("face", "neutral")
        _one_of(face, C.FACES, "face", errs, w2)
        facing = c.get("facing", "right")
        _one_of(facing, ["left", "right"], "facing", errs, w2)
        try:
            x = float(c.get("x", 0.45))
        except (TypeError, ValueError):
            errs.append(f"{w2}: x must be a number between 0.05 (left) and 0.95 (right)")
            x = 0.45
        out["cast"].append(dict(who=who, action=action, face=face, facing=facing, x=min(0.95, max(0.05, x))))
    z = sc.get("zombies")
    if z:
        if not isinstance(z, dict):
            errs.append(f"{where}: 'zombies' must be an object like {{\"count\": 3, \"action\": \"shamble\"}} or null")
        else:
            zz = {}
            try:
                zz["count"] = max(0, min(30, int(z.get("count", 3))))
            except (TypeError, ValueError):
                errs.append(f"{where}: zombies count must be a whole number")
                zz["count"] = 0
            zz["action"] = z.get("action", "shamble")
            _one_of(zz["action"], list(C.ZOMBIE_ACTIONS), "zombie action", errs, where)
            zz["side"] = z.get("side", "right")
            _one_of(zz["side"], C.ZOMBIE_SIDES, "zombie side", errs, where)
            zz["distance"] = z.get("distance", "near")
            _one_of(zz["distance"], C.ZOMBIE_DISTANCE, "zombie distance", errs, where)
            out["zombies"] = zz if zz["count"] else None
    else:
        out["zombies"] = None
    focus = sc.get("focus")
    if focus and focus not in [c["who"] for c in out["cast"]]:
        warns.append(f"{where}: focus '{focus}' is not in this scene's cast; using the first character.")
        focus = None
    out["focus"] = focus
    sfx = sc.get("sfx", []) or []
    if isinstance(sfx, str):
        sfx = [sfx]
    out["sfx"] = []
    for s in sfx:
        name, at = (s.get("name"), s.get("at", 0.1)) if isinstance(s, dict) else (s, 0.1)
        if _one_of(name, list(C.SFX), "sound effect", errs, where):
            try:
                out["sfx"].append({"name": name, "at": max(0.0, float(at))})
            except (TypeError, ValueError):
                errs.append(f"{where}: sfx 'at' must be seconds, e.g. 1.5")
    text = sc.get("text")
    if text:
        text = str(text)
        if len(text) > 32:
            errs.append(f"{where}: on-screen 'text' is {len(text)} characters; keep it under 32 (e.g. \"DAY 30\").")
    out["text"] = text or None
    day = sc.get("day")
    if day is not None:
        try:
            day = int(day)
        except (TypeError, ValueError):
            errs.append(f"{where}: 'day' must be a whole number, e.g. 12")
            day = None
    out["day"] = day
    try:
        out["pause_after"] = max(0.0, min(3.0, float(sc.get("pause_after", 0.35))))
        out["hold"] = max(0.0, min(10.0, float(sc.get("hold", 0))))
    except (TypeError, ValueError):
        errs.append(f"{where}: pause_after and hold must be numbers (seconds)")
        out["pause_after"], out["hold"] = 0.35, 0.0
    if out["camera"] in ("close_up", "extreme_close_up") and not out["cast"]:
        warns.append(f"{where}: {out['camera']} works best with a character in the cast.")
    unknown = set(sc) - {"narration", "place", "time", "weather", "fire", "camera", "cast", "zombies",
                         "focus", "sfx", "text", "pause_after", "hold", "note", "day"}
    if unknown:
        warns.append(f"{where}: ignoring unknown field(s): {', '.join(sorted(unknown))}")
    return out


def load_chapter(path, ep):
    data = load_json(path)
    name = os.path.basename(path)
    errs, warns = [], []
    if isinstance(data, list):
        data = {"scenes": data}
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise EpisodeError(f"{name}: needs a \"scenes\": [ ... ] list with at least one scene.")
    out = []
    day = data.get("day")
    for i, sc in enumerate(scenes):
        n = normalize_scene(sc, ep, f"{name} scene {i + 1}", errs, warns)
        if n:
            if n["day"] is None:
                n["day"] = day  # the day counter carries forward
            day = n["day"]
            out.append(n)
    cams = [s["camera"] for s in out]
    for i in range(2, len(cams)):
        if cams[i] == cams[i - 1] == cams[i - 2]:
            warns.append(f"{name} scenes {i - 1}-{i + 1}: same camera '{cams[i]}' three times in a row — vary it.")
    if errs:
        raise EpisodeError("\n".join(errs))
    return {"title": data.get("title", ""), "scenes": out, "warnings": warns, "path": path}


def words(ch):
    return sum(len(s["narration"].split()) for s in ch["scenes"])


def scaffold(root, title, minutes=10, fmt="16:9", voice="am_michael"):
    slug = slugify(title)
    folder = os.path.join(root, "episodes", slug)
    os.makedirs(folder, exist_ok=True)
    ep = dict(DEFAULT_EPISODE)
    ep.update({"title": title, "target_minutes": minutes, "format": fmt, "voice": voice,
               "characters": {"HERO_NAME": {"accessories": ["red_bandana", "orange_backpack"]}}})
    with open(os.path.join(folder, "episode.json"), "w", encoding="utf-8") as f:
        json.dump(ep, f, indent=2)
    n_ch = max(1, math.ceil(minutes / 2))
    return folder, n_ch
