import bpy, importlib, os, random, sys, types

# Hi! Everything loads from the folder where you saved this .blend file (the extracted project folder)
here = os.path.dirname(bpy.data.filepath)

# Quick check: every project file and the label image must be in this folder, or we stop and tell you what's missing
needed = [
    "helpers.py",
    "geometry.py",
    "materials.py",
    "scene_parts.py",
    "render.py",
    "7nup_label.png",
]
missing = [f for f in needed if not os.path.isfile(os.path.join(here, f))]
if missing:
    raise RuntimeError(f"Missing files: {', '.join(missing)}. Save this .blend inside the project folder, then run again.")

# Set True for a fast low-quality preview, or False for the final full-quality render
PREVIEW = False

# Your finished image is saved in this same folder, so keep the label image here too
OUT_DIR = here
OUT_PATH = os.path.join(OUT_DIR, "7nup_Can_preview.png" if PREVIEW else "7nup_Can.png")
LABEL_PATH = os.path.join(OUT_DIR, "7nup_label.png")
SAMPLES = 128 if PREVIEW else 512
RES_PERCENT = 50 if PREVIEW else 100
EXPOSURE = -1.0
GRADE_EXPOSURE, GRADE_CONTRAST, GRADE_SATURATION = 0.93, 1.15, 1.15
CM, R_CM = 0.01, 2.93
R, H = R_CM * CM, 14.6 * CM
LABEL_H = 13.0 * CM
BG_GLOW = 3.0
BG_CORE = (0.004, 0.240, 0.012)
BG_MID = (0.002, 0.130, 0.006)
BG_UPPER = (0.001, 0.070, 0.003)
BG_EDGE = (0.000, 0.028, 0.001)
VIGNETTE = 0.18
ICE_CUBES = [
    (-5.6,   3.0, 25.5, 2.7),
    ( 5.4,   8.0, 27.0, 2.1),
    ( 6.3,  -2.0, 20.5, 1.9),
    (-6.8,   6.0, 17.0, 2.3),
    ( 6.1,   4.0, 11.5, 2.6),
    (-5.2,  -5.0,  9.0, 2.2),
    (-9.0,  22.0, 21.5, 2.0),
    ( 9.5,  24.0, 17.0, 2.4),
    ( 3.8, -14.0, 26.5, 1.1),
    (-4.8, -10.0, 21.5, 0.8),
    ( 4.0,  -4.0,  6.8, 1.7),
    (-1.5,  14.0, 28.5, 1.8),
]
ICE_SEED = 7
RIM_CRYSTALS, SHOULDER_CRYSTALS = 1700, 650

# Here we share every UPPERCASE setting above with the other files as "config"
sys.modules["config"] = types.SimpleNamespace(**{k: v for k, v in list(globals().items()) if k.isupper()})

# Now we let Blender find the other project files in that same folder
if here not in sys.path:
    sys.path.insert(0, here)

import helpers, geometry, materials, scene_parts, render

# We re-read the files on every run, so any edits you make show up without restarting Blender
for module in (helpers, geometry, materials, scene_parts, render):
    importlib.reload(module)

# Let's check the output folder and label image, then reset the scene
render.check_paths()
render.clear_scene()

# Next up: Cycles, OptiX GPU, resolution and the dark world
render.setup_render()
render.setup_world()

# Then the backdrop and materials
scene_parts.add_backdrop()
mats = materials.build_all()

# Now we build the can itself
can, body = scene_parts.add_can(mats)

# Using the same seed gives you the same frost and ice every time
rng = random.Random(ICE_SEED)
scene_parts.add_frost(can, mats, rng)
scene_parts.add_ice(mats, rng)

# Time for the camera and lights
scene_parts.add_camera(body)
scene_parts.add_lights()

# Finally we render (the slow part), then colour grade and save
render.render_still()
render.grade_image()
