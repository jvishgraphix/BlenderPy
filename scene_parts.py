import math

import bmesh
import bpy
from mathutils import Vector, noise as mnoise

from config import CM, ICE_CUBES, ICE_SEED, RIM_CRYSTALS, R_CM, SHOULDER_CRYSTALS
from geometry import (backdrop_bm, crack_bm, disc_tab_bm, ease_profile,
                      ice_cube_bm, lathe_bm, torus_bm)
from helpers import add_mesh, link, scene
from materials import aluminium_base_mat, gradient_backdrop_mat


# Add the green gradient wall behind the can
def add_backdrop():
    add_mesh("Backdrop", backdrop_bm(), gradient_backdrop_mat())


# Build the can and return it together with its body
def add_can(mats):
    can = link(bpy.data.objects.new("Can", None))
    can.location = (0, 0, 16 * CM)
    can.rotation_mode = 'ZYX'
    can.rotation_euler = (math.radians(-7), math.radians(-14), math.radians(6))

    body_profile = (ease_profile(2.55, -6.75, R_CM, -6.15, 8)
                    + [(R_CM, 5.7)]
                    + ease_profile(R_CM, 5.7, 2.52, 6.85, 12)[1:]
                    + [(2.50, 7.0)])
    body = add_mesh("CanBody", lathe_bm(body_profile, segs=192), mats.can, can)

    bottom_profile = [(0.0, -6.45), (0.7, -6.47), (1.3, -6.55), (1.75, -6.72), (2.0, -6.98),
                      (2.12, -7.22), (2.2, -7.30), (2.3, -7.27), (2.38, -7.15), (2.45, -6.98),
                      (2.52, -6.84), (2.55, -6.75)]
    base_m = aluminium_base_mat()
    add_mesh("BottomBase", lathe_bm(bottom_profile), base_m, can)

    add_mesh("TopNeck", lathe_bm([(2.50, 7.0), (2.50, 7.12)]), mats.silver_frost, can)
    add_mesh("TopRim", torus_bm(2.58 * CM, 0.13 * CM, 7.2 * CM), mats.silver_frost, can)
    lid_profile = [(0.0, 6.97), (1.0, 6.97), (2.2, 6.97), (2.32, 7.0), (2.42, 7.07), (2.48, 7.12)]
    add_mesh("TopLid", lathe_bm(lid_profile), mats.foil, can)
    add_mesh("PullTab", disc_tab_bm(0.35, 0.0, 7.03, 0.9, 0.05, 1.15, 0.7), mats.silver, can)
    add_mesh("Rivet", disc_tab_bm(0.0, 0.0, 7.04, 0.22, 0.06, 1.0, 1.0, segs=24), mats.silver, can)

    return can, body


# Scatter frost crystals around the rim and shoulder
def add_frost(can, mats, rng):
    crystal_me = bpy.data.meshes.new("FrostCrystalMesh")
    _bm = bmesh.new()
    bmesh.ops.create_icosphere(_bm, subdivisions=1, radius=1.0)
    for vt in _bm.verts:
        vt.co *= rng.uniform(0.55, 1.45)
    _bm.to_mesh(crystal_me)
    _bm.free()
    crystal_me.materials.append(mats.crystal)


    # Place one randomly sized and rotated crystal
    def add_crystal(radius_cm, angle, z_cm, size_cm):
        ob = link(bpy.data.objects.new("Frost", crystal_me), can)
        ob.location = (radius_cm * CM * math.cos(angle), radius_cm * CM * math.sin(angle), z_cm * CM)
        ob.scale = tuple(size_cm * CM * rng.uniform(0.6, 1.4) for _ in range(3))
        ob.rotation_euler = tuple(rng.uniform(0, math.tau) for _ in range(3))


    # Noise value used to cluster the crystals
    def clump(angle, z_cm):
        return mnoise.noise(Vector((math.cos(angle) * 3.5, math.sin(angle) * 3.5, z_cm * 2.0)))


    placed = 0
    while placed < RIM_CRYSTALS:
        a, t = rng.uniform(0, math.tau), rng.uniform(-0.8, 2.6)
        if clump(a, t) < rng.uniform(-0.45, 0.15):
            continue
        add_crystal(2.58 + 0.135 * math.cos(t), a, 7.2 + 0.135 * math.sin(t), rng.uniform(0.012, 0.034))
        placed += 1

    placed = 0
    while placed < SHOULDER_CRYSTALS:
        a = rng.uniform(0, math.tau)
        z = 6.85 - 1.15 * rng.random() ** 2
        if clump(a, z) < rng.uniform(-0.35, 0.25):
            continue
        f = (z - 5.7) / 1.15
        rad = R_CM + (2.52 - R_CM) * (1 - math.cos(math.pi * f)) / 2
        add_crystal(rad + 0.008, a, z, rng.uniform(0.008, 0.024))
        placed += 1


# Create the ice cubes with air bubbles and cracks inside
def add_ice(mats, rng):
    bubble_me = bpy.data.meshes.new("BubbleMesh")
    _bm = bmesh.new()
    bmesh.ops.create_icosphere(_bm, subdivisions=2, radius=1.0)
    _bm.to_mesh(bubble_me)
    _bm.free()
    bubble_me.materials.append(mats.bubble)
    bubble_me.polygons.foreach_set("use_smooth", [True] * len(bubble_me.polygons))

    for i, (ix, iy, iz, edge_cm) in enumerate(ICE_CUBES):
        ob = add_mesh(f"Ice_{i + 1:02d}", ice_cube_bm(ICE_SEED + i), mats.ice)
        ob.location = (ix * CM, iy * CM, iz * CM)
        half = edge_cm * CM / 2
        ob.scale = (half * rng.uniform(0.92, 1.08), half * rng.uniform(0.92, 1.08), half * rng.uniform(0.92, 1.08))
        ob.rotation_euler = tuple(rng.uniform(-math.pi, math.pi) for _ in range(3))
        ob.visible_shadow = False

        core = Vector([rng.uniform(-0.2, 0.2) for _ in range(3)])
        for j in range(70):
            bub = link(bpy.data.objects.new(f"Bubble_{i + 1:02d}", bubble_me), ob)
            if j < 55:
                pos = core + Vector([rng.gauss(0, 0.17) for _ in range(3)])
            else:
                pos = Vector([rng.uniform(-0.6, 0.6) for _ in range(3)])
            bub.location = [max(-0.62, min(0.62, c)) for c in pos]
            size = 0.010 + 0.055 * rng.random() ** 3
            bub.scale = (size, size, size * rng.uniform(1.0, 2.2))
            bub.visible_shadow = False

        for j in range(4):
            crack = add_mesh(f"Crack_{i + 1:02d}", crack_bm(rng), mats.crack, ob)
            crack.location = core + Vector([rng.uniform(-0.18, 0.18) for _ in range(3)])
            size = rng.uniform(0.22, 0.46)
            crack.scale = (size, size, size)
            crack.rotation_euler = [rng.uniform(-math.pi, math.pi) for _ in range(3)]
            crack.visible_shadow = False


# Add the camera, aimed at the can and focused on its body
def add_camera(body):
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens, cam_data.clip_start, cam_data.clip_end = 85, 0.01, 50
    cam = link(bpy.data.objects.new("Camera", cam_data))
    cam.location = (0, -62 * CM, 15 * CM)
    cam_target = link(bpy.data.objects.new("CamTarget", None))
    cam_target.location = (0, 0, 16 * CM)
    con = cam.constraints.new('TRACK_TO')
    con.target, con.track_axis, con.up_axis = cam_target, 'TRACK_NEGATIVE_Z', 'UP_Y'
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = body
    cam_data.dof.aperture_fstop = 11.0
    scene.camera = cam


# Add the target markers and all the studio lights
def add_lights():
    light_target = link(bpy.data.objects.new("LightTarget", None))
    light_target.location = (0, 0, 16 * CM)
    wall_target = link(bpy.data.objects.new("WallTarget", None))
    wall_target.location = (-14 * CM, 85 * CM, 42 * CM)
    floor_target = link(bpy.data.objects.new("FloorTarget", None))
    floor_target.location = (0, -5 * CM, 0)


    # Create one light that tracks its target
    def add_light(name, kind, loc, energy, color=(1, 1, 1), size=0.4, size_y=None, target=None):
        ld = bpy.data.lights.new(name, kind)
        ld.energy, ld.color = energy, color
        if kind == 'AREA':
            ld.size = size
            if size_y:
                ld.shape, ld.size_y = 'RECTANGLE', size_y
        else:
            ld.spot_size, ld.spot_blend, ld.shadow_soft_size = math.radians(50), 0.9, 0.05
        lo = link(bpy.data.objects.new(name, ld))
        lo.location = Vector(loc) * CM
        c = lo.constraints.new('TRACK_TO')
        c.target, c.track_axis, c.up_axis = (target or light_target), 'TRACK_NEGATIVE_Z', 'UP_Y'


    add_light("Key", 'AREA', (-50, -60, 70), 10, (0.95, 0.97, 1.0), size=0.45)
    add_light("Rim", 'AREA', (55, 45, 55), 7, (0.62, 0.80, 1.0), size=0.30)
    add_light("Kick", 'AREA', (40, -50, 20), 1.2, (0.90, 0.95, 1.0), size=0.15)
    add_light("StripL", 'AREA', (-38, -40, 26), 1.6, (0.94, 0.97, 1.0), size=0.05, size_y=0.40)
    add_light("StripR", 'AREA', (42, -35, 24), 1.2, (0.85, 0.92, 1.0), size=0.04, size_y=0.40)
    add_light("TopCard", 'AREA', (5, -18, 72), 3.5, (0.88, 0.94, 1.0), size=0.30, size_y=0.06)
    add_light("IceBackL", 'AREA', (-34, 32, 32), 8, (0.65, 0.82, 1.0), size=0.12, size_y=0.45)
    add_light("IceBackR", 'AREA', (34, 30, 14), 6, (0.75, 0.88, 1.0), size=0.10, size_y=0.40)
    add_light("CoolRimL", 'AREA', (-30, 50, 45), 6, (0.55, 0.75, 1.0), size=0.10, size_y=0.60)
    add_light("CoolRimR", 'AREA', (32, 48, 30), 5, (0.60, 0.80, 1.0), size=0.10, size_y=0.60)
    add_light("GreenGlow", 'AREA', (-45, 40, 75), 2, (0.05, 1.0, 0.08), size=0.5, target=wall_target)
    add_light("GreenFloor", 'SPOT', (-5, -25, 60), 0.4, (0.08, 1.0, 0.10), target=floor_target)
