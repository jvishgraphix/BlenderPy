import math

import bmesh
from mathutils import Matrix, Vector, noise as mnoise

from config import CM


# Curved backdrop: a floor that sweeps up into a wall
def backdrop_bm():
    bm = bmesh.new()
    profile = [(-150.0, 0.0), (40.0, 0.0)]
    profile += [(40.0 + 45 * math.sin(math.pi / 2 * i / 12), 45 - 45 * math.cos(math.pi / 2 * i / 12))
                for i in range(1, 13)]
    profile.append((85.0, 220.0))
    rows = [(bm.verts.new((-300 * CM, y * CM, z * CM)), bm.verts.new((300 * CM, y * CM, z * CM)))
            for y, z in profile]
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0]))
    return bm


# Spin a (radius, height) profile around the Z axis into a mesh
def lathe_bm(profile_cm, segs=192):
    bm = bmesh.new()
    rings = [[bm.verts.new((rad * CM * math.cos(2 * math.pi * s / segs),
                            rad * CM * math.sin(2 * math.pi * s / segs),
                            z * CM)) for s in range(segs)] for rad, z in profile_cm]
    for a, b in zip(rings, rings[1:]):
        for s in range(segs):
            n = (s + 1) % segs
            bm.faces.new((a[s], a[n], b[n], b[s]))
    return bm


# Profile points that ease smoothly between two radii
def ease_profile(r0, z0, r1, z1, n):
    return [(r0 + (r1 - r0) * (1 - math.cos(math.pi * i / n)) / 2, z0 + (z1 - z0) * i / n)
            for i in range(n + 1)]


# Ring-shaped mesh used for the can's top rim
def torus_bm(major, minor, z, segs=192, ring_segs=16):
    bm = bmesh.new()
    grid = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        grid.append([bm.verts.new(((major + minor * math.cos(t)) * math.cos(a),
                                   (major + minor * math.cos(t)) * math.sin(a),
                                   z + minor * math.sin(t)))
                     for t in (2 * math.pi * j / ring_segs for j in range(ring_segs))])
    for i in range(segs):
        ni = (i + 1) % segs
        for j in range(ring_segs):
            nj = (j + 1) % ring_segs
            bm.faces.new((grid[i][j], grid[ni][j], grid[ni][nj], grid[i][nj]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


# Flat oval disc used for the pull tab and rivet
def disc_tab_bm(cx, cy_, z, rad, thick, sx, sy, segs=40):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=rad * CM, radius2=rad * CM, depth=thick * CM,
                          matrix=Matrix.Translation((cx * CM, cy_ * CM, z * CM)) @ Matrix.Diagonal((sx, sy, 1.0, 1.0)))
    return bm


# Rounded cube displaced with noise to look like ice
def ice_cube_bm(seed, cuts=64, bevel=0.22):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    offset = Vector((seed * 3.17, seed * 1.73, seed * 5.41))
    k = 1.0 - bevel
    for vt in bm.verts:
        inner = Vector([max(-k, min(k, c)) for c in vt.co])
        nrm = (vt.co - inner).normalized()
        p = inner + nrm * bevel
        axis = sorted(abs(c) for c in p)
        edge = max(0.0, min(1.0, (axis[1] - 0.55) / 0.40))
        lump = mnoise.noise(p * 1.2 + offset) * 0.085
        ripple = mnoise.noise(p * 4.0 + offset) * 0.028
        grain = mnoise.noise(p * 11.0 + offset) * 0.008
        chip = max(0.0, mnoise.noise(p * 2.6 - offset) - 0.15) * 0.28 * edge
        pit = max(0.0, mnoise.noise(p * 6.5 - offset) - 0.35) * 0.09
        dish = (1.0 - edge) * 0.045
        vt.co = p + nrm * (lump + ripple + grain - chip - pit - dish)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


# Small irregular fan of triangles used as an ice crack
def crack_bm(r, points=14):
    bm = bmesh.new()
    centre = bm.verts.new((0.0, 0.0, 0.0))
    ring = []
    for i in range(points):
        a = math.tau * i / points
        d = r.uniform(0.35, 1.0)
        ring.append(bm.verts.new((d * math.cos(a), d * math.sin(a), r.uniform(-0.10, 0.10))))
    for i in range(points):
        bm.faces.new((centre, ring[i], ring[(i + 1) % points]))
    return bm
