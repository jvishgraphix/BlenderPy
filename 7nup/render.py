import os

import bpy
import numpy as np

import config
from helpers import scene


# Make sure the output folder exists and the label image is there
def check_paths():
    os.makedirs(config.OUT_DIR, exist_ok=True)
    if not os.path.isfile(config.LABEL_PATH):
        raise FileNotFoundError(f"Label not found: {config.LABEL_PATH}")


# Remove leftovers from the previous run
def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for blk in list(coll):
            if blk.users == 0:
                coll.remove(blk)
    for im in list(bpy.data.images):
        if im.name in ("Graded", os.path.basename(config.OUT_PATH), os.path.basename(config.LABEL_PATH)):
            bpy.data.images.remove(im)


# Switch Cycles to the OptiX GPU
def use_optix():
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    optix = [d for d in prefs.devices if d.type == 'OPTIX']
    if not optix:
        raise RuntimeError("No OptiX device found. Check the NVIDIA driver / RTX 3050 Ti.")
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    scene.cycles.device = 'GPU'
    print("Rendering on OptiX:", ", ".join(d.name for d in optix))


# Use the AgX view transform with a high-contrast look
def set_look():
    scene.view_settings.view_transform = 'AgX'
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            scene.view_settings.look = look
            return
        except TypeError:
            continue


# Set resolution, Cycles quality and exposure
def setup_render():
    r = scene.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1440, 2560, config.RES_PERCENT
    r.filepath = config.OUT_PATH
    r.image_settings.file_format = 'PNG'
    r.use_motion_blur = False

    cy = scene.cycles
    cy.samples = config.SAMPLES
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03 if config.PREVIEW else 0.01
    cy.use_denoising = True
    cy.denoiser = 'OPTIX'
    cy.max_bounces = 8 if config.PREVIEW else 12
    cy.glossy_bounces = 8
    cy.transmission_bounces = 12 if config.PREVIEW else 16
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    scene.view_settings.exposure = config.EXPOSURE

    use_optix()
    set_look()


# Create the dark world background
def setup_world():
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.003, 0.001, 0.002, 1)


# Render the image to disk
def render_still():
    assert scene.cycles.device == 'GPU' and scene.cycles.denoiser == 'OPTIX', "OptiX GPU is required"
    scene.frame_set(1)
    bpy.ops.render.render(write_still=True)


# Apply exposure, saturation, contrast and a vignette to the render, then save it
def grade_image():
    img = bpy.data.images.load(config.OUT_PATH, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    rgb = px[:, :3] * config.GRADE_EXPOSURE
    luma = (rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[:, None]
    rgb = luma + (rgb - luma) * config.GRADE_SATURATION
    rgb = np.clip((rgb - 0.5) * config.GRADE_CONTRAST + 0.5, 0, 1)
    ys = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xs = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    t = np.clip((np.sqrt(xs * xs + ys * ys) / 1.4142 - 0.55) / 0.45, 0.0, 1.0)
    vig = (1.0 - config.VIGNETTE * t * t * (3.0 - 2.0 * t)).reshape(-1, 1)
    px[:, :3] = rgb * vig
    px[:, 3] = 1.0
    out = bpy.data.images.new("Graded", w, h)
    out.colorspace_settings.name = 'Non-Color'
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw = config.OUT_PATH
    out.file_format = 'PNG'
    out.save()
    print("Saved:", config.OUT_PATH)
