"""Everything the AI agent is allowed to use in an episode file.

Run `python studio/make.py catalog` to print this list.
"""

PLACES = {
    "street": "City street with dark buildings, street lamps, abandoned cars",
    "rooftop": "Building rooftop above the city skyline (water tank, ledge)",
    "apartment": "Inside an apartment: window with city view, couch, door on the right",
    "hallway": "Apartment/office hallway with doors and a flickering light, door on the left",
    "stairwell": "Concrete stairwell with railings, dim light",
    "supermarket": "Inside an abandoned supermarket with shelves",
    "forest": "Dark forest with layered trees and mist",
    "highway": "Gridlocked highway full of abandoned cars, city in the distance",
    "bunker": "Concrete bunker with a heavy round door and one hanging bulb",
    "hospital": "Hospital corridor, green light, gurney, door on the left",
    "subway": "Subway platform with a stopped train",
    "gas_station": "Gas station at the edge of town with pumps and a glowing store",
    "school_gym": "School gym with bleachers and barricaded doors on the right",
    "black": "Almost-black empty space with drifting fog (for title cards and big moments)",
}

# Places that have a door the zombies can bang on (zombies action "bang").
DOOR_PLACES = {"apartment", "hallway", "bunker", "hospital", "school_gym"}

TIMES = ["night", "dusk", "day"]
WEATHER = ["clear", "fog", "rain", "storm", "smoke"]

ACTIONS = {
    "idle": "Stand still, breathing",
    "walk": "Walk in the facing direction",
    "run": "Run in the facing direction",
    "sneak": "Crouched slow walk",
    "crouch": "Crouch low and stay still",
    "hide": "Crouch with arms over the head, shaking",
    "look_around": "Stand and look left and right",
    "point": "Point forward",
    "panic": "Wave arms in panic",
    "knock": "Knock on something in front",
    "push": "Push hard against something (door, barricade)",
    "carry": "Carry a box",
    "wave": "Wave one arm",
    "talk": "Talk with small hand gestures",
    "shiver": "Hug yourself and shiver (cold or scared)",
    "sit": "Sit on the floor hugging knees",
    "lie": "Lie on the floor",
    "fall": "Fall down backwards",
    "wake_up": "Lie down, then sit up suddenly",
    "turn": "Turn around halfway through the scene",
}

ZOMBIE_ACTIONS = {
    "shamble": "Slow limping walk toward the center",
    "sway": "Stand in place swaying",
    "bang": "Bang on the door / wall (door shakes if the place has one)",
    "chase": "Run fast toward the center",
    "reach": "Reach forward with both arms",
}

ZOMBIE_SIDES = ["left", "right", "both", "behind"]
ZOMBIE_DISTANCE = ["far", "near"]

FACES = ["neutral", "scared", "shocked", "determined", "sad", "relieved", "whisper"]

CAMERAS = {
    "wide": "Wide shot, very slow drift (establishing shots)",
    "push_in": "Slowly move closer (tension building)",
    "pull_out": "Slowly move back (reveal)",
    "pan_left": "Slide camera to the left",
    "pan_right": "Slide camera to the right",
    "close_up": "Close-up on the main character's face and upper body",
    "extreme_close_up": "Very tight on the face (fear, shock, big realization)",
    "shake": "Shaking camera (impact, banging, explosions)",
    "handheld": "Nervous handheld sway",
    "crash_zoom": "Fast zoom in at the start (sudden shock)",
    "tilt_up": "Start low and tilt up to reveal the sky / skyline",
}

SFX = {
    "heartbeat": "Slow heavy heartbeat",
    "wind": "Cold wind",
    "rain": "Rain (auto when weather is rain/storm)",
    "thunder": "Thunder crack",
    "door_bang": "Heavy bang on a door (auto when zombies bang)",
    "knock": "Three knocks on a door",
    "growl": "Single zombie growl",
    "groans": "Crowd of distant zombie groans (auto when zombies are present)",
    "footsteps": "Walking footsteps",
    "running": "Running footsteps",
    "glass_break": "Glass shattering",
    "radio_static": "Radio static",
    "siren": "Distant siren",
    "stinger": "Deep cinematic boom (big reveal, twist)",
    "whoosh": "Fast whoosh (scene change, sudden move)",
    "breath": "Heavy scared breathing",
    "metal_creak": "Metal creaking",
    "phone_alert": "Emergency phone alert buzz",
}

ACCESSORY_ITEMS = {
    "bandana": "Band tied across the forehead",
    "cap": "Baseball cap",
    "hoodie": "Hood around the head + colored body",
    "jacket": "Colored jacket on the body and arms",
    "backpack": "Backpack on the back",
    "scarf": "Scarf around the neck",
    "glasses": "Round glasses (no color needed)",
    "headphones": "Headphones",
    "hat": "Wide-brim hat",
    "flashlight": "Flashlight in hand with a light beam in dark places (no color needed)",
    "long_hair": "Long hair (no color needed)",
    "bun": "Hair bun (no color needed)",
}

COLORS = {
    "red": (214, 48, 49),
    "blue": (52, 120, 230),
    "green": (46, 170, 90),
    "orange": (240, 130, 30),
    "yellow": (244, 200, 40),
    "purple": (150, 80, 200),
    "pink": (236, 110, 160),
    "teal": (30, 170, 170),
    "white": (235, 235, 235),
    "black": (30, 30, 34),
    "gray": (130, 130, 136),
    "brown": (140, 90, 50),
}

# Free Kokoro voices that suit dark narration. Any Kokoro English voice id works.
VOICES = {
    "am_michael": "US male, calm and deep (default)",
    "am_adam": "US male, younger",
    "am_onyx": "US male, low and serious",
    "bm_george": "British male, storyteller",
    "bm_lewis": "British male, darker",
    "af_heart": "US female, warm",
    "af_bella": "US female, clear",
    "bf_emma": "British female",
}

WORDS_PER_MINUTE = 150  # Kokoro at speed 1.0 narrates roughly this fast


def describe():
    lines = []

    def block(title, d):
        lines.append(f"\n{title}")
        if isinstance(d, dict):
            for k, v in d.items():
                lines.append(f"  {k:<18} {v}")
        else:
            lines.append("  " + ", ".join(d))

    block("PLACES (scene 'place')", PLACES)
    lines.append("  Places with a door zombies can bang on: " + ", ".join(sorted(DOOR_PLACES)))
    block("TIMES (scene 'time')", TIMES)
    block("WEATHER (scene 'weather')", WEATHER)
    block("CHARACTER ACTIONS (cast 'action')", ACTIONS)
    block("FACES (cast 'face')", FACES)
    block("ZOMBIE ACTIONS (zombies 'action')", ZOMBIE_ACTIONS)
    block("ZOMBIE SIDES (zombies 'side')", ZOMBIE_SIDES)
    block("ZOMBIE DISTANCE (zombies 'distance')", ZOMBIE_DISTANCE)
    block("CAMERAS (scene 'camera')", CAMERAS)
    block("SOUND EFFECTS (scene 'sfx')", SFX)
    block("ACCESSORY ITEMS (write as color_item, e.g. red_bandana)", ACCESSORY_ITEMS)
    block("COLORS", list(COLORS.keys()))
    block("VOICES (episode 'voice')", VOICES)
    return "\n".join(lines)
