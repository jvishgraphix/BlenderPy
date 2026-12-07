from types import SimpleNamespace

import bpy

from config import BG_CORE, BG_EDGE, BG_GLOW, BG_MID, BG_UPPER, LABEL_H, LABEL_PATH, R
from helpers import bsdf, lerp, map_range, mathn, new_mat, node, noise_fac, put, wire


# Glowing green radial-gradient backdrop
def gradient_backdrop_mat():
    m = bpy.data.materials.new("BackdropGradient")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')

    tc = node(m, 'ShaderNodeTexCoord')
    sep = node(m, 'ShaderNodeSeparateXYZ')
    wire(m, tc.outputs['Window'], sep.inputs[0])

    nx = mathn(m, 'MULTIPLY', mathn(m, 'SUBTRACT', sep.outputs['X'], 0.5), 2.0)
    ny = mathn(m, 'MULTIPLY', mathn(m, 'SUBTRACT', sep.outputs['Y'], 0.5), 2.0)
    dist = mathn(m, 'SQRT', mathn(m, 'ADD', mathn(m, 'MULTIPLY', nx, nx), mathn(m, 'MULTIPLY', ny, ny)))
    fac = mathn(m, 'MULTIPLY', dist, 0.62, clamp=True)

    ramp = node(m, 'ShaderNodeValToRGB')
    cr = ramp.color_ramp
    cr.interpolation = 'EASE'
    cr.elements[0].position, cr.elements[0].color = 0.00, (*BG_CORE, 1)
    cr.elements[1].position, cr.elements[1].color = 1.00, (*BG_EDGE, 1)
    e = cr.elements.new(0.35)
    e.color = (*BG_MID, 1)
    e = cr.elements.new(0.70)
    e.color = (*BG_UPPER, 1)
    wire(m, fac, ramp.inputs['Fac'])

    emit = node(m, 'ShaderNodeEmission')
    put(emit, 'Strength', BG_GLOW)
    wire(m, ramp.outputs['Color'], emit.inputs['Color'])

    diff = node(m, 'ShaderNodeBsdfDiffuse')
    put(diff, 'Color', (0.0, 0.0, 0.0, 1))

    add = node(m, 'ShaderNodeAddShader')
    wire(m, diff.outputs[0], add.inputs[0])
    wire(m, emit.outputs[0], add.inputs[1])
    wire(m, add.outputs[0], out.inputs['Surface'])
    return m


# Aluminium with fine noise-driven roughness
def silver():
    m = new_mat("Aluminium", (0.91, 0.92, 0.94), metallic=1.0)
    tc = node(m, 'ShaderNodeTexCoord')
    noise = node(m, 'ShaderNodeTexNoise')
    put(noise, 'Scale', 900.0)
    put(noise, 'Detail', 6.0)
    ramp = node(m, 'ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.10, 0.10, 0.10, 1)
    ramp.color_ramp.elements[1].color = (0.24, 0.24, 0.24, 1)
    bump = node(m, 'ShaderNodeBump')
    put(bump, 'Strength', 0.06)
    put(bump, 'Distance', 0.0002)
    wire(m, tc.outputs['Object'], noise.inputs['Vector'])
    wire(m, noise.outputs['Fac'], ramp.inputs['Fac'])
    wire(m, ramp.outputs['Color'], bsdf(m).inputs['Roughness'])
    wire(m, noise.outputs['Fac'], bump.inputs['Height'])
    wire(m, bump.outputs['Normal'], bsdf(m).inputs['Normal'])
    return m


# Ridged foil for the can lid
def foil():
    m = new_mat("LidFoil", (0.88, 0.89, 0.91), rough=0.3, metallic=1.0)
    tc = node(m, 'ShaderNodeTexCoord')
    wave = node(m, 'ShaderNodeTexWave', wave_type='RINGS', rings_direction='Z')
    put(wave, 'Scale', 520.0)
    put(wave, 'Distortion', 0.6)
    put(wave, 'Detail', 1.0)
    noise = node(m, 'ShaderNodeTexNoise')
    put(noise, 'Scale', 260.0)
    put(noise, 'Detail', 10.0)
    bump_w = node(m, 'ShaderNodeBump')
    put(bump_w, 'Strength', 0.25)
    put(bump_w, 'Distance', 0.0002)
    bump_n = node(m, 'ShaderNodeBump')
    put(bump_n, 'Strength', 0.35)
    put(bump_n, 'Distance', 0.0004)
    wire(m, tc.outputs['Object'], wave.inputs['Vector'])
    wire(m, tc.outputs['Object'], noise.inputs['Vector'])
    wire(m, wave.outputs['Fac'], bump_w.inputs['Height'])
    wire(m, noise.outputs['Fac'], bump_n.inputs['Height'])
    wire(m, bump_w.outputs['Normal'], bump_n.inputs['Normal'])
    wire(m, bump_n.outputs['Normal'], bsdf(m).inputs['Normal'])
    return m


# Fine grain bump limited to the frosted areas
def frost_bump(m, vec, mask, normal=None):
    grain = noise_fac(m, vec, 1500.0, 3.0)
    bump = node(m, 'ShaderNodeBump')
    put(bump, 'Strength', 0.8)
    put(bump, 'Distance', 0.0005)
    wire(m, mathn(m, 'MULTIPLY', grain, mask), bump.inputs['Height'])
    if normal:
        wire(m, normal, bump.inputs['Normal'])
    return bump.outputs['Normal']


# Aluminium with frost patches mixed in
def frosted_silver():
    m = silver()
    m.name = "AluminiumFrosted"
    b = bsdf(m)
    tc = node(m, 'ShaderNodeTexCoord')
    vec = tc.outputs['Object']
    mask = map_range(m, noise_fac(m, vec, 190.0, 8.0), 0.38, 0.60)

    mix = node(m, 'ShaderNodeMix', data_type='RGBA')
    wire(m, mask, mix.inputs[0])
    mix.inputs[6].default_value = (0.91, 0.92, 0.94, 1)
    mix.inputs[7].default_value = (0.80, 0.88, 0.95, 1)
    wire(m, mix.outputs[2], b.inputs['Base Color'])

    rough_in = b.inputs['Roughness']
    base_rough = rough_in.links[0].from_socket
    wire(m, lerp(m, base_rough, 0.65, mask), rough_in)
    wire(m, mathn(m, 'SUBTRACT', 1.0, mathn(m, 'MULTIPLY', mask, 0.8)), b.inputs['Metallic'])

    normal_in = b.inputs['Normal']
    base_normal = normal_in.links[0].from_socket
    wire(m, frost_bump(m, vec, mask, base_normal), normal_in)
    return m


# Slightly translucent icy material for the frost crystals
def frost_crystal_mat():
    m = new_mat("FrostCrystal", (0.82, 0.90, 0.98), rough=0.25)
    b = bsdf(m)
    put(b, "Transmission Weight", 0.10)
    put(b, "Transmission", 0.10)
    put(b, "IOR", 1.31)
    put(b, "Emission Color", (0.55, 0.70, 0.90, 1))
    put(b, "Emission Strength", 0.18)
    return m


# Clear ice with cloudy patches and surface bumps
def ice_mat():
    m = new_mat("Ice", (0.92, 0.97, 1.0), rough=0.03)
    b = bsdf(m)
    put(b, "Transmission Weight", 1.0)
    put(b, "Transmission", 1.0)
    put(b, "IOR", 1.31)
    tc = node(m, 'ShaderNodeTexCoord')
    vec = tc.outputs['Object']

    cloud = map_range(m, noise_fac(m, vec, 1.7, 9.0), 0.48, 0.68)
    speck = map_range(m, noise_fac(m, vec, 14.0, 4.0), 0.52, 0.70)
    frosty = mathn(m, 'MULTIPLY', cloud, mathn(m, 'ADD', 0.55, mathn(m, 'MULTIPLY', speck, 0.45)))
    wire(m, lerp(m, 0.012, 0.34, frosty), b.inputs['Roughness'])

    normal = None
    for scale, strength, distance in ((2.8, 0.30, 0.0016), (9.0, 0.22, 0.0006), (34.0, 0.14, 0.0002)):
        bump = node(m, 'ShaderNodeBump')
        put(bump, 'Strength', strength)
        put(bump, 'Distance', distance)
        wire(m, noise_fac(m, vec, scale, 3.0), bump.inputs['Height'])
        if normal:
            wire(m, normal, bump.inputs['Normal'])
        normal = bump.outputs['Normal']
    wire(m, normal, b.inputs['Normal'])

    white = node(m, 'ShaderNodeBsdfDiffuse')
    put(white, 'Color', (0.72, 0.84, 0.94, 1))
    wire(m, normal, white.inputs['Normal'])
    mix = node(m, 'ShaderNodeMixShader')
    wire(m, mathn(m, 'ADD', 0.015, mathn(m, 'MULTIPLY', frosty, 0.30)), mix.inputs[0])
    wire(m, b.outputs[0], mix.inputs[1])
    wire(m, white.outputs[0], mix.inputs[2])
    out = next(n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
    wire(m, mix.outputs[0], out.inputs['Surface'])
    return m


# Transparent air-bubble material for inside the ice
def bubble_mat():
    m = new_mat("IceBubble", (1.0, 1.0, 1.0), rough=0.02)
    b = bsdf(m)
    put(b, "Transmission Weight", 1.0)
    put(b, "Transmission", 1.0)
    put(b, "IOR", 1.0 / 1.31)
    return m


# Semi-transparent veins for the ice cracks
def crack_mat():
    m = new_mat("IceCrack", (0.85, 0.93, 1.0), rough=0.2)
    b = bsdf(m)
    tc = node(m, 'ShaderNodeTexCoord')
    veins = map_range(m, noise_fac(m, tc.outputs['Object'], 4.5, 9.0), 0.47, 0.70)
    clear = node(m, 'ShaderNodeBsdfTransparent')
    put(b, "Emission Color", (0.60, 0.75, 0.90, 1))
    put(b, "Emission Strength", 0.08)
    mix = node(m, 'ShaderNodeMixShader')
    wire(m, mathn(m, 'MULTIPLY', veins, 0.45), mix.inputs[0])
    wire(m, clear.outputs[0], mix.inputs[1])
    wire(m, b.outputs[0], mix.inputs[2])
    out = next(n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
    wire(m, mix.outputs[0], out.inputs['Surface'])
    return m


# Can paint with the label wrapped round it and a frosted top
def can_material(img):
    base_green = (0.020, 0.300, 0.020, 1)
    m = new_mat("CanGreen", base_green[:3], rough=0.30, coat=0.35, coat_rough=0.14)
    b = bsdf(m)
    w, h = img.size

    tc = node(m, 'ShaderNodeTexCoord')
    sep = node(m, 'ShaderNodeSeparateXYZ')
    comb = node(m, 'ShaderNodeCombineXYZ')
    tex = node(m, 'ShaderNodeTexImage', image=img, extension='EXTEND', interpolation='Linear')
    wire(m, tc.outputs['Object'], sep.inputs[0])
    theta = mathn(m, 'ARCTAN2', sep.outputs['X'], mathn(m, 'MULTIPLY', sep.outputs['Y'], -1.0))
    u = mathn(m, 'ADD', mathn(m, 'MULTIPLY', theta, R / (w / h * LABEL_H)), 0.5)
    v = mathn(m, 'ADD', mathn(m, 'MULTIPLY', sep.outputs['Z'], 1.0 / LABEL_H), 0.5)
    wire(m, u, comb.inputs['X'])
    wire(m, v, comb.inputs['Y'])
    wire(m, comb.outputs['Vector'], tex.inputs['Vector'])

    fu = mathn(m, 'MULTIPLY', mathn(m, 'MINIMUM', u, mathn(m, 'SUBTRACT', 1.0, u)), 25.0, clamp=True)
    fv = mathn(m, 'MULTIPLY', mathn(m, 'MINIMUM', v, mathn(m, 'SUBTRACT', 1.0, v)), 25.0, clamp=True)
    inside = mathn(m, 'MULTIPLY', fu, fv)
    mix = node(m, 'ShaderNodeMix', data_type='RGBA')
    mix.inputs[6].default_value = base_green
    wire(m, inside, mix.inputs[0])
    wire(m, tex.outputs['Color'], mix.inputs[7])

    vec = tc.outputs['Object']
    z = sep.outputs['Z']
    ragged = mathn(m, 'MULTIPLY', mathn(m, 'SUBTRACT', noise_fac(m, vec, 110.0, 8.0), 0.5), 0.030)
    zr = mathn(m, 'ADD', z, ragged)
    top = map_range(m, zr, 0.051, 0.070)
    speck = map_range(m, noise_fac(m, vec, 520.0, 5.0), 0.30, 0.62)
    frost = mathn(m, 'MULTIPLY', top,
                  mathn(m, 'ADD', 0.35, mathn(m, 'MULTIPLY', speck, 0.65)), clamp=True)

    frosted = node(m, 'ShaderNodeMix', data_type='RGBA')
    wire(m, frost, frosted.inputs[0])
    wire(m, mix.outputs[2], frosted.inputs[6])
    frosted.inputs[7].default_value = (0.72, 0.82, 0.92, 1)
    wire(m, frosted.outputs[2], b.inputs['Base Color'])

    wire(m, lerp(m, 0.28, 0.70, frost), b.inputs['Roughness'])
    wire(m, lerp(m, 0.35, 0.05, frost), b.inputs['Coat Weight'])
    wire(m, frost_bump(m, vec, frost), b.inputs['Normal'])
    return m


# Dull aluminium for the can bottom
def aluminium_base_mat():
    return new_mat("AluminiumBase", (0.62, 0.64, 0.67), rough=0.36, metallic=1.0)


# Create all materials and return them by name
def build_all():
    label_img = bpy.data.images.load(LABEL_PATH, check_existing=False)
    label_img.colorspace_settings.name = 'sRGB'

    can_m = can_material(label_img)
    silver_m, foil_m = silver(), foil()
    silver_frost_m, crystal_m, ice_m = frosted_silver(), frost_crystal_mat(), ice_mat()
    bubble_m, crack_m = bubble_mat(), crack_mat()

    return SimpleNamespace(
        can=can_m, silver=silver_m, foil=foil_m,
        silver_frost=silver_frost_m, crystal=crystal_m, ice=ice_m,
        bubble=bubble_m, crack=crack_m,
    )
