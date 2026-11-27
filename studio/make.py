#!/usr/bin/env python3
"""Stickman Studio — make long stickman zombie videos for free.

Commands (run from the project folder):
  python studio/make.py catalog                      list places, actions, cameras, sounds...
  python studio/make.py new "Title" --minutes 10     start a new episode
  python studio/make.py check episodes/<name>        check every chapter file for mistakes
  python studio/make.py chapter episodes/<name> 1    render chapter 1 (with a preview video)
  python studio/make.py final episodes/<name>        render what's missing and build the final video
  python studio/make.py still episodes/<name> 1 3    save a picture of chapter 1, scene 3
  python studio/make.py status episodes/<name>       show progress
  python studio/make.py demo                         render the included demo episode
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import numpy as np  # noqa: E402

from studio import audio as A  # noqa: E402
from studio import catalog as C  # noqa: E402
from studio import episode as E  # noqa: E402
from studio.backgrounds import INDOOR  # noqa: E402
from studio.render import bang_times, fixed_seed, render_scene, storm_flashes  # noqa: E402

VOICE_START = 0.15
STYLE_VERSION = 2
CACHE = os.path.join(ROOT, ".cache")


def say(msg):
    print(msg, flush=True)


def fail(msg):
    print("\n❌ " + msg.replace("\n", "\n❌ "), flush=True)
    sys.exit(1)


def out_dir(ep, draft=False):
    d = os.path.join(ROOT, "output", ep["slug"] + ("-draft" if draft else ""))
    os.makedirs(d, exist_ok=True)
    return d


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        fail("ffmpeg failed:\n" + r.stderr[-1500:])
    return r


def concat(files, out):
    lst = out + ".txt"
    with open(lst, "w") as f:
        for p in files:
            f.write(f"file '{os.path.abspath(p)}'\n")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])
    os.remove(lst)


def fmt_time(s):
    return f"{int(s // 60)}:{int(s % 60):02d}"


# ------------------------------------------------------------- loading

def load_all(folder):
    try:
        ep = E.load_episode(folder)
    except E.EpisodeError as e:
        fail(str(e))
    files = E.chapter_files(folder)
    return ep, files


def load_ch(path, ep):
    try:
        return E.load_chapter(path, ep)
    except E.EpisodeError as e:
        fail(str(e))


# ------------------------------------------------------------ chapter

def scene_audio_plan(sc, dur, seed):
    """Auto + requested sound effects for one scene: list of (name, at, length, gain, muffle)."""
    plan = []
    outdoor = sc["place"] not in INDOOR and sc["place"] != "black"
    w = sc["weather"]
    if w in ("rain", "storm"):
        plan.append(("rain", 0.0, dur, 1.0 if outdoor else 0.45, not outdoor))
    elif outdoor:
        plan.append(("wind", 0.0, dur, 0.8, False))
    if w == "storm":
        for ft in storm_flashes(dur, seed):
            plan.append(("thunder", ft + 0.25, None, 1.0, not outdoor))
    z = sc.get("zombies")
    if z:
        behind = z["action"] == "bang" and sc["place"] in C.DOOR_PLACES
        far = z["distance"] == "far"
        plan.append(("groans", 0.0, dur, 0.6 if far else 1.0, behind or far))
        if z["action"] == "bang":
            for bt in bang_times(dur):
                plan.append(("door_bang", bt - 0.02, None, 1.0, False))
        if z["action"] == "chase":
            plan.append(("running", 0.0, dur, 0.5, True))
    acts = {c["action"] for c in sc["cast"]}
    if acts & {"walk", "sneak", "carry"}:
        plan.append(("footsteps", 0.0, dur, 0.8 if "sneak" not in acts else 0.5, False))
    if "run" in acts:
        plan.append(("running", 0.0, dur, 1.0, False))
    if "knock" in acts:
        plan.append(("knock", 0.3, None, 1.0, False))
    if "fall" in acts:
        plan.append(("door_bang", 0.5, None, 0.5, True))
    for s in sc["sfx"]:
        plan.append((s["name"], s["at"], max(0.5, dur - s["at"]), 1.0, False))
    return plan


def mix_scene_fx(sc, dur, seed):
    n = A.secs(dur)
    fx = np.zeros(n, np.float32)
    for k, (name, at, length, gain, muffle) in enumerate(scene_audio_plan(sc, dur, seed)):
        clip = A.make_sfx(name, seed + k * 13, length)
        if muffle:
            clip = A.lp(clip, 600) * 0.8
        clip = clip * A.SFX_GAIN.get(name, 0.4) * gain
        f = min(len(clip), A.secs(0.03))
        if f > 0:
            clip[:f] *= np.linspace(0, 1, f)
            clip[-f:] *= np.linspace(1, 0, f)
        i = A.secs(at)
        if i >= n:
            continue
        m = min(len(clip), n - i)
        fx[i:i + m] += clip[:m]
    return fx


def chapter_hash(ep, ch):
    keys = {k: ep.get(k) for k in ("voice", "voice_speed", "captions", "fps", "characters", "format", "hud", "tag")}
    keys["style"] = STYLE_VERSION
    return hashlib.sha1(json.dumps([keys, ch["scenes"]], sort_keys=True).encode()).hexdigest()[:12]


def render_chapter(ep, path, index, draft=False, quiet=False):
    ch = load_ch(path, ep)
    for w in ch["warnings"]:
        say("⚠️  " + w)
    od = out_dir(ep, draft)
    cdir = os.path.join(od, f"ch{index:02d}")
    os.makedirs(cdir, exist_ok=True)
    W, H, fps = ep["W"], ep["H"], ep["fps"]
    if draft:
        W, H, fps = W // 2, H // 2, 12
    h = chapter_hash(ep, ch) + ("d" if draft else "")
    meta_path = os.path.join(cdir, "meta.json")
    if os.path.exists(meta_path):
        meta = json.load(open(meta_path))
        if meta.get("hash") == h and os.path.exists(meta.get("video", "")):
            say(f"✅ Chapter {index} is already rendered and unchanged — skipping.")
            return meta

    t0 = time.time()
    say(f"\n🎙️  Chapter {index}: recording narration for {len(ch['scenes'])} scenes...")
    vcache = os.path.join(CACHE, "voice")
    voices, durs = [], []
    for i, sc in enumerate(ch["scenes"]):
        v = A.speak(sc["narration"], ep["voice"], ep["voice_speed"], vcache) if sc["narration"] else np.zeros(0, np.float32)
        voices.append(v)
        dur = max(sc["hold"], VOICE_START + len(v) / A.SR + sc["pause_after"], 1.6)
        frames = int(round(dur * fps))
        durs.append(frames)
        if not quiet:
            print(f"   scene {i + 1}/{len(ch['scenes'])}  {frames / fps:4.1f}s", end="\r", flush=True)
    total = sum(durs) / fps
    say(f"   narration done — chapter length {fmt_time(total)}            ")

    say(f"🎬 Animating {len(ch['scenes'])} scenes on {os.cpu_count()} CPU cores...")
    jobs, outs = [], []
    for i, sc in enumerate(ch["scenes"]):
        seed = fixed_seed(f"{ep['slug']}-{index}-{i}")
        jh = hashlib.sha1(json.dumps([sc, ep["characters"], W, H, fps, durs[i], ep["captions"], ep.get("hud"),
                                      ep.get("tag"), STYLE_VERSION], sort_keys=True).encode()).hexdigest()[:10]
        out = os.path.join(cdir, f"scene_{i + 1:03d}_{jh}.mp4")
        outs.append(out)
        if os.path.exists(out) and os.path.getsize(out) > 1000:
            continue
        jobs.append(dict(scene=sc, roster=ep["characters"], W=W, H=H, fps=fps, frames=durs[i], out=out,
                         seed=seed, captions=ep["captions"], voice_start=VOICE_START,
                         voice_len=len(voices[i]) / A.SR, threads=2, hud=ep.get("hud", True),
                         tag=ep.get("tag", "")))
    # clean old scene files from earlier versions
    keep = set(outs)
    for fn in os.listdir(cdir):
        p = os.path.join(cdir, fn)
        if fn.startswith("scene_") and p not in keep:
            os.remove(p)
    if jobs:
        done = 0
        with Pool(max(1, os.cpu_count() or 1)) as pool:
            for _ in pool.imap_unordered(render_scene, jobs):
                done += 1
                print(f"   {done}/{len(jobs)} scenes animated", end="\r", flush=True)
        say("")

    say("🔊 Mixing sound effects...")
    voice_track = np.zeros(int(round(total * A.SR)) + A.SR, np.float32)
    fx_track = np.zeros_like(voice_track)
    pos = 0.0
    for i, sc in enumerate(ch["scenes"]):
        d = durs[i] / fps
        a = A.secs(pos)
        v = voices[i]
        s = a + A.secs(VOICE_START)
        voice_track[s:s + len(v)] += v[: max(0, len(voice_track) - s)]
        fx = mix_scene_fx(sc, d, fixed_seed(f"{ep['slug']}-{index}-{i}") + 5)
        fx_track[a:a + len(fx)] += fx[: max(0, len(fx_track) - a)]
        pos += d
    n = A.secs(total)
    voice_track, fx_track = voice_track[:n], fx_track[:n]
    vpath = os.path.join(cdir, "voice.wav")
    fpath = os.path.join(cdir, "fx.wav")
    A.save_wav(vpath, voice_track)
    A.save_wav(fpath, fx_track)

    video = os.path.join(cdir, "video.mp4")
    concat(outs, video)
    preview = os.path.join(od, f"chapter_{index:02d}_preview.mp4")
    mixp = os.path.join(cdir, "preview_mix.wav")
    A.save_wav(mixp, voice_track + fx_track)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-i", mixp, "-c:v", "copy", "-c:a", "aac",
         "-b:a", "160k", "-shortest", preview])
    meta = dict(hash=h, video=video, voice=vpath, fx=fpath, seconds=total, preview=preview,
                scenes=len(ch["scenes"]), words=E.words(ch))
    json.dump(meta, open(meta_path, "w"), indent=2)
    say(f"✅ Chapter {index} done in {fmt_time(time.time() - t0)} — {fmt_time(total)} of video.")
    say(f"   Preview: {os.path.relpath(preview, ROOT)}")
    return meta


# -------------------------------------------------------------- final

def build_final(ep, files, draft=False):
    if not files:
        fail(f"No chapter files in {ep['folder']}. Write chapter_01.json first.")
    t0 = time.time()
    metas = []
    for i, p in enumerate(files, start=1):
        metas.append(render_chapter(ep, p, i, draft))
    od = out_dir(ep, draft)
    say("\n🎞️  Joining chapters...")
    video_all = os.path.join(od, "_video_all.mp4")
    concat([m["video"] for m in metas], video_all)
    voice = np.concatenate([A.load_wav(m["voice"]) for m in metas])
    fx = np.concatenate([A.load_wav(m["fx"]) for m in metas])
    total = len(voice) / A.SR
    mix = voice + fx
    if ep.get("music", True):
        say("🎵 Composing the background music...")
        music = A.make_music(total, seed=fixed_seed(ep["slug"]))
        music = A.duck(music[: len(voice)], voice, 0.65)
        mix[: len(music)] += music * 0.22
    mpath = os.path.join(od, "_mix.wav")
    A.save_wav(mpath, mix * 0.8)
    final = os.path.join(od, f"FINAL_{ep['slug']}.mp4")
    say("📦 Exporting the final video...")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", video_all, "-i", mpath, "-c:v", "copy",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-movflags", "+faststart", "-shortest", final])
    os.remove(video_all)
    os.remove(mpath)
    thumb = save_thumbnail_frame(ep, files, od)
    size = os.path.getsize(final) / 1e6
    say("\n" + "=" * 60)
    say(f"🎉 DONE! Your video is {fmt_time(total)} long ({size:.0f} MB).")
    say(f"   Video:      {os.path.relpath(final, ROOT)}")
    if thumb:
        say(f"   Thumb idea: {os.path.relpath(thumb, ROOT)}")
    say(f"   Total time: {fmt_time(time.time() - t0)}")
    say("   To download: right-click the file in the left sidebar → Download")
    say("   (on a phone: tap the file, then the ⋯ menu → Download)")
    say("=" * 60)


def save_thumbnail_frame(ep, files, od):
    best = None
    for ci, p in enumerate(files, start=1):
        ch = load_ch(p, ep)
        for si, sc in enumerate(ch["scenes"]):
            score = 0
            if sc["camera"] in ("close_up", "extreme_close_up"):
                score += 2
            if any(c["face"] in ("scared", "shocked") for c in sc["cast"]):
                score += 2
            if sc.get("zombies"):
                score += 1
            if best is None or score > best[0]:
                best = (score, ci, si, sc)
    if not best:
        return None
    _, ci, si, sc = best
    out = os.path.join(od, "thumbnail_frame.png")
    render_scene(dict(scene=sc, roster=ep["characters"], W=ep["W"], H=ep["H"], fps=ep["fps"], frames=48,
                      out=out, seed=fixed_seed(f"{ep['slug']}-{ci}-{si}"), captions=False,
                      voice_start=0, voice_len=1, still_at=1.0, hud=False))
    return out


# --------------------------------------------------------------- cli

def cmd_check(folder):
    ep, files = load_all(folder)
    say(f"📋 {ep['title']}  ({ep['format']}, voice {ep['voice']}, target {ep['target_minutes']:g} min)")
    if not files:
        say("   No chapter files yet (chapter_01.json, chapter_02.json, ...).")
        return
    total_w = 0
    problems = 0
    n_target = max(1, math.ceil(ep["target_minutes"] / 2))
    per_ch = ep["target_minutes"] * C.WORDS_PER_MINUTE / max(len(files), n_target)
    for p in files:
        try:
            ch = E.load_chapter(p, ep)
        except E.EpisodeError as e:
            problems += 1
            say(f"\n❌ {os.path.basename(p)}:")
            for line in str(e).split("\n"):
                say("   " + line)
            continue
        w = E.words(ch)
        total_w += w
        mins = w / C.WORDS_PER_MINUTE
        flag = ""
        if w < per_ch * 0.75:
            flag = f"  ← short: aim for ~{int(per_ch)} words"
        say(f"✅ {os.path.basename(p)}: {len(ch['scenes'])} scenes, {w} words ≈ {mins:.1f} min{flag}")
        for wmsg in ch["warnings"]:
            say("   ⚠️  " + wmsg)
    est = total_w / C.WORDS_PER_MINUTE
    say(f"\nTotal: {total_w} words ≈ {est:.1f} minutes (target {ep['target_minutes']:g}).")
    if est < ep["target_minutes"] * 0.85:
        need = int((ep["target_minutes"] - est) * C.WORDS_PER_MINUTE)
        say(f"➡️  Add about {need} more words (more scenes or another chapter) to reach the target.")
    if problems:
        fail(f"{problems} chapter file(s) need fixing — see the messages above.")
    say("👍 Everything checks out.")


def cmd_status(folder):
    ep, files = load_all(folder)
    od = os.path.join(ROOT, "output", ep["slug"])
    say(f"📺 {ep['title']}")
    for i, p in enumerate(files, start=1):
        meta = os.path.join(od, f"ch{i:02d}", "meta.json")
        state = "not rendered"
        if os.path.exists(meta):
            m = json.load(open(meta))
            state = f"rendered ({fmt_time(m['seconds'])})"
        say(f"   {os.path.basename(p)}: {state}")
    final = os.path.join(od, f"FINAL_{ep['slug']}.mp4")
    say(f"   Final video: {'ready → ' + os.path.relpath(final, ROOT) if os.path.exists(final) else 'not built yet'}")


def main():
    ap = argparse.ArgumentParser(description="Stickman Studio", formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("catalog")
    n = sub.add_parser("new")
    n.add_argument("title")
    n.add_argument("--minutes", type=float, default=10)
    n.add_argument("--format", default="16:9", choices=["16:9", "9:16"])
    n.add_argument("--voice", default="am_michael")
    for name in ("check", "status"):
        s = sub.add_parser(name)
        s.add_argument("episode")
    c = sub.add_parser("chapter")
    c.add_argument("episode")
    c.add_argument("number", type=int)
    c.add_argument("--draft", action="store_true", help="fast low-res test render")
    f = sub.add_parser("final")
    f.add_argument("episode")
    f.add_argument("--draft", action="store_true")
    s = sub.add_parser("still")
    s.add_argument("episode")
    s.add_argument("chapter", type=int)
    s.add_argument("scene", type=int)
    sub.add_parser("demo")
    sub.add_parser("voices", help="save a short sample of each recommended voice")
    a = ap.parse_args()

    if a.cmd == "catalog":
        print(C.describe())
    elif a.cmd == "new":
        folder, n_ch = E.scaffold(ROOT, a.title, a.minutes, a.format, a.voice)
        say(f"✅ Created {os.path.relpath(folder, ROOT)}/episode.json")
        say(f"   Plan {n_ch} chapters of about 2 minutes (~{int(a.minutes * C.WORDS_PER_MINUTE / n_ch)} words each).")
        say("   Next: edit characters in episode.json, write outline.md, then chapter_01.json ...")
    elif a.cmd == "check":
        cmd_check(a.episode)
    elif a.cmd == "status":
        cmd_status(a.episode)
    elif a.cmd == "chapter":
        ep, files = load_all(a.episode)
        target = os.path.join(a.episode, f"chapter_{a.number:02d}.json")
        if not os.path.exists(target):
            fail(f"{target} does not exist yet.")
        render_chapter(ep, target, a.number, a.draft)
    elif a.cmd == "final":
        ep, files = load_all(a.episode)
        build_final(ep, files, a.draft)
    elif a.cmd == "still":
        ep, files = load_all(a.episode)
        p = os.path.join(a.episode, f"chapter_{a.chapter:02d}.json")
        ch = load_ch(p, ep)
        if not 1 <= a.scene <= len(ch["scenes"]):
            fail(f"Chapter {a.chapter} has {len(ch['scenes'])} scenes.")
        sc = ch["scenes"][a.scene - 1]
        out = os.path.join(out_dir(ep), f"still_ch{a.chapter:02d}_scene{a.scene:02d}.png")
        render_scene(dict(scene=sc, roster=ep["characters"], W=ep["W"], H=ep["H"], fps=ep["fps"], frames=72,
                          out=out, seed=fixed_seed(f"{ep['slug']}-{a.chapter}-{a.scene - 1}"),
                          captions=ep["captions"], voice_start=0.15, voice_len=2.5, still_at=1.5,
                          hud=ep.get("hud", True), tag=ep.get("tag", "")))
        say(f"🖼️  Saved {os.path.relpath(out, ROOT)}")
    elif a.cmd == "demo":
        src = os.path.join(ROOT, "examples", "demo")
        dst = os.path.join(ROOT, "episodes", "demo")
        if not os.path.exists(dst):
            shutil.copytree(src, dst)
        ep, files = load_all(dst)
        build_final(ep, files)
    elif a.cmd == "voices":
        d = os.path.join(ROOT, "output", "voice_samples")
        os.makedirs(d, exist_ok=True)
        line = "Day thirty. The water is almost gone, and something is scratching at the door."
        for v, desc in C.VOICES.items():
            A.save_wav(os.path.join(d, f"{v}.wav"), A.speak(line, v, 1.0))
            say(f"🔈 {v:<12} {desc}")
        say(f"Saved samples in {os.path.relpath(d, ROOT)} — play them and set \"voice\" in episode.json.")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
