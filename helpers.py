import bpy

scene = bpy.context.scene


# Add an object to the scene, optionally parenting it
def link(ob, parent=None):
    scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


# Set a shader input's value if that input exists
def put(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


# Find the Principled BSDF node of a material
def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


# Create a material with Principled BSDF settings
def new_mat(name, color=None, rough=0.5, metallic=0.0, coat=0.0, coat_rough=0.12):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = bsdf(m)
    if color:
        put(b, "Base Color", (*color, 1))
    put(b, "Roughness", rough)
    put(b, "Metallic", metallic)
    if coat:
        put(b, "Coat Weight", coat)
        put(b, "Coat Roughness", coat_rough)
    return m


# Add a shader node and set its properties
def node(m, kind, **props):
    n = m.node_tree.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


# Connect two node sockets
def wire(m, a, b):
    m.node_tree.links.new(a, b)


# Add a Math node; numbers become values, sockets get wired
def mathn(m, op, a, b=None, clamp=False):
    n = node(m, 'ShaderNodeMath', operation=op)
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            wire(m, v, n.inputs[i])
    return n.outputs[0]


# Turn a bmesh into a smooth-shaded object with a material
def add_mesh(name, bm, mat, parent=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return link(bpy.data.objects.new(name, me), parent)


# Smoothstep remap of a value between two limits
def map_range(m, value, lo, hi):
    n = node(m, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
    wire(m, value, n.inputs['Value'])
    put(n, 'From Min', lo)
    put(n, 'From Max', hi)
    return n.outputs[0]


# Noise texture that returns its Fac output
def noise_fac(m, vec, scale, detail=6.0):
    n = node(m, 'ShaderNodeTexNoise')
    put(n, 'Scale', scale)
    put(n, 'Detail', detail)
    put(n, 'Roughness', 0.65)
    wire(m, vec, n.inputs['Vector'])
    return n.outputs['Fac']


# Blend a to b by factor f using Math nodes
def lerp(m, a, b, f):
    inv = mathn(m, 'SUBTRACT', 1.0, f)
    return mathn(m, 'ADD', mathn(m, 'MULTIPLY', inv, a), mathn(m, 'MULTIPLY', f, b))
