"""Town 3D kit: blocky people with real hair, real cloth and a painted sky, built by code in Blender 5.2.
Used by scenes like look_test.py. Nothing downloaded, nothing borrowed: every shape, surface and face is made here.
1 unit = 1 stud. Z is up. People face -Y (towards the camera)."""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler
HERE = os.path.dirname(os.path.abspath(__file__))
FACES = os.path.join(HERE, "faces")


def lerp(a, b, u): return a + (b - a) * u


def rgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


# ---------------------------------------------------------------- surfaces
class Nodes:
    """Tiny helper so a material reads like a formula."""
    def __init__(s, tree): s.t = tree; s.n = tree.nodes; s.l = tree.links
    def add(s, kind, **kw):
        n = s.n.new(kind)
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def put(s, sock, v):
        if hasattr(v, "node") or isinstance(v, bpy.types.NodeSocket): s.l.new(v, sock)
        else: sock.default_value = v
    def m(s, op, a, b=0.0, c=None, clamp=False):
        n = s.add("ShaderNodeMath", operation=op, use_clamp=clamp); s.put(n.inputs[0], a); s.put(n.inputs[1], b)
        if c is not None: s.put(n.inputs[2], c)
        return n.outputs[0]
    def mix(s, f, a, b, blend="MIX"):
        n = s.add("ShaderNodeMix", data_type="RGBA", blend_type=blend); s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def noise(s, scale, vec=None, detail=4.0, rough=.55):
        n = s.add("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
        if vec is not None: s.l.new(vec, n.inputs["Vector"])
        return n.outputs[0]
    def ramp(s, f, stops, interp="LINEAR"):
        n = s.add("ShaderNodeValToRGB"); s.l.new(f, n.inputs[0]); r = n.color_ramp; r.interpolation = interp
        while len(r.elements) < len(stops): r.elements.new(.5)
        for e, (p, c) in zip(r.elements, stops): e.position = p; e.color = c
        return n.outputs[0]


_mats = {}
def mat(kind, color="#ffffff", color2="#ffffff", k=1.0, **o):
    key = (kind, color, color2, k, tuple(sorted(o.items())))
    if key in _mats: return _mats[key]
    M = bpy.data.materials.new(kind); M.use_nodes = True; N = Nodes(M.node_tree); B = N.n["Principled BSDF"]
    a, b = rgb(color), rgb(color2); co = N.add("ShaderNodeAttribute", attribute_name="oc").outputs["Vector"]      # own coordinates, saved by melt()
    sx = N.add("ShaderNodeSeparateXYZ"); N.l.new(co, sx.inputs[0]); x, y, z = sx.outputs; side = N.m("ADD", x, y)
    col, height, rough, dist = a, None, .6, .03
    dirt = N.ramp(N.noise(1.6, co), [(.3, (.80, .80, .84, 1)), (.7, (1.06, 1.04, 1.0, 1))])
    if kind == "knit":                                  # little V stitches in rows
        u = N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", N.m("MULTIPLY", side, 9 * k)), .5))
        v = N.m("FRACT", N.m("ADD", N.m("MULTIPLY", z, 12 * k), N.m("MULTIPLY", u, 1.5)))
        height = N.m("SUBTRACT", 1, N.m("ABSOLUTE", N.m("SUBTRACT", N.m("MULTIPLY", v, 2), 1)))
        base = N.mix(N.m("GREATER_THAN", N.m("FRACT", N.m("MULTIPLY", z, o.get("bands", 0) or 1)), .5), a, b) if o.get("bands") else a
        col = N.mix(N.m("MULTIPLY", N.m("SUBTRACT", 1, height), .55), base, tuple(c * .45 for c in a[:3]) + (1,)); rough, dist = .9, .024
    elif kind == "denim":
        s = N.add("ShaderNodeMapping"); s.inputs["Scale"].default_value = (26, 26, 7); N.l.new(co, s.inputs[0]); n = N.noise(4, s.outputs[0])
        height = n; col = N.mix(N.ramp(n, [(.35, (0, 0, 0, 1)), (.68, (1, 1, 1, 1))]), a, tuple(min(1, c * 1.9 + .02) for c in a[:3]) + (1,)); rough, dist = .85, .01
    elif kind == "dots":
        f = lambda s_: N.m("SUBTRACT", N.m("FRACT", N.m("MULTIPLY", s_, 2.6 * k)), .5)
        d2 = N.m("ADD", N.m("POWER", f(side), 2), N.m("POWER", f(z), 2)); col = N.mix(N.m("LESS_THAN", d2, .075), a, b); height = N.noise(60, co); rough, dist = .85, .006
    elif kind == "puffer":                              # quilted winter jacket
        q = N.m("ABSOLUTE", N.m("SINE", N.m("MULTIPLY", z, 7.4 * k))); height = N.m("POWER", q, .45); col = N.mix(N.m("SUBTRACT", 1, height), a, tuple(c * .4 for c in a[:3]) + (1,)); rough, dist = .38, .16
    elif kind == "stain":                               # white shirt that tears have turned blue, from the shoulders down. k = how far (0 to 1)
        m_ = N.m("ADD", z, N.m("MULTIPLY", N.m("SUBTRACT", N.noise(2.2, co, 3), .5), 1.1)); f = N.m("MULTIPLY", N.m("SUBTRACT", m_, 1.05 - 2.3 * k), 5.0, clamp=True); deep = N.mix(N.noise(3.2, co), rgb("#1f6fe0"), rgb("#4fb4ff"))
        col = N.mix(f, a, deep); height = N.noise(60, co); rough, dist = .8, .006; N.l.new(deep, B.inputs["Emission Color"]); N.l.new(N.m("MULTIPLY", f, .55), B.inputs["Emission Strength"])
    elif kind == "stripes":
        col = N.mix(N.m("GREATER_THAN", N.m("FRACT", N.m("MULTIPLY", z, 2.2 * k)), .5), a, b); height = N.noise(60, co); rough, dist = .85, .008
    elif kind == "plaid":
        f = lambda s_, w: N.m("LESS_THAN", N.m("FRACT", N.m("MULTIPLY", s_, 1.9 * k)), w)
        col = N.mix(N.m("MULTIPLY", N.m("ADD", f(side, .4), f(z, .4)), .5), a, b); height = N.noise(60, co); rough, dist = .85, .008
    elif kind == "cobble":
        w = N.add("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE"); w.inputs["Scale"].default_value = .95 * k; N.l.new(co, w.inputs["Vector"])
        c = N.add("ShaderNodeTexVoronoi"); c.inputs["Scale"].default_value = .95 * k; N.l.new(co, c.inputs["Vector"])
        sc = N.add("ShaderNodeSeparateColor"); N.l.new(c.outputs["Color"], sc.inputs[0]); stone = N.mix(sc.outputs[0], a, b)
        gap = N.ramp(w.outputs[0], [(.02, (0, 0, 0, 1)), (.09, (1, 1, 1, 1))]); col = N.mix(gap, tuple(q * .28 for q in a[:3]) + (1,), stone)
        height = N.m("ADD", N.ramp(w.outputs[0], [(0, (0, 0, 0, 1)), (.16, (1, 1, 1, 1))]), N.m("MULTIPLY", N.noise(9, co), .35)); rough, dist = .7, .09
    elif kind in ("brick", "shingle", "planks"):
        w = N.add("ShaderNodeTexBrick"); v = N.add("ShaderNodeCombineXYZ"); N.l.new(side, v.inputs[0]); N.l.new(z, v.inputs[1]); N.l.new(v.outputs[0], w.inputs["Vector"])
        w.inputs["Color1"].default_value = a; w.inputs["Color2"].default_value = b; w.inputs["Mortar"].default_value = tuple(c * .4 for c in a[:3]) + (1,)
        w.inputs["Scale"].default_value = {"brick": 1.1, "shingle": 1.0, "planks": .8}[kind] * k; w.inputs["Mortar Size"].default_value = .02
        if kind == "planks": w.inputs["Brick Width"].default_value = 9; w.inputs["Row Height"].default_value = .55
        col = w.outputs[0]; height = N.m("SUBTRACT", N.m("MULTIPLY", N.noise(8, co), .3), w.outputs[1]); rough, dist = .8, .06
    elif kind == "plaster": height = N.noise(5, co, 8); rough, dist = .85, .05
    elif kind == "grass":
        n = N.noise(3, co, 8); col = N.mix(n, a, b); height = N.noise(22, co, 6); rough, dist = .95, .14
    elif kind == "wood":
        s = N.add("ShaderNodeMapping"); s.inputs["Scale"].default_value = (7, 7, .8); N.l.new(co, s.inputs[0]); n = N.noise(2.4, s.outputs[0], 6)
        col = N.mix(N.ramp(n, [(.35, (0, 0, 0, 1)), (.65, (1, 1, 1, 1))]), a, b); height = n; rough, dist = .6, .02
    elif kind == "frosting": height = N.noise(1.3, co, 2); rough, dist = .38, .12; B.inputs["Coat Weight"].default_value = .3
    elif kind == "hair":
        s = N.add("ShaderNodeMapping"); s.inputs["Scale"].default_value = (14, 14, 3); N.l.new(co, s.inputs[0]); n = N.noise(3, s.outputs[0]); col = N.mix(n, tuple(c * .55 for c in a[:3]) + (1,), tuple(min(1, c * 1.7 + .01) for c in a[:3]) + (1,)); height = n; rough, dist = .42, .02
    elif kind == "glow":
        B.inputs["Emission Color"].default_value = a; B.inputs["Emission Strength"].default_value = o.get("power", 4)
    elif kind == "checker":
        f = lambda s_: N.m("GREATER_THAN", N.m("FRACT", N.m("MULTIPLY", s_, .5 * k)), .5)
        col = N.mix(N.m("ABSOLUTE", N.m("SUBTRACT", f(x), f(y))), a, b); rough = .35
    elif kind == "image":                               # a picture on the front of a flat box, w x h studs
        img = N.add("ShaderNodeTexImage", extension="EXTEND"); img.image = bpy.data.images.load(o["img"], check_existing=True); v = N.add("ShaderNodeCombineXYZ")
        N.l.new(N.m("ADD", N.m("DIVIDE", x, o["w"]), .5), v.inputs[0]); N.l.new(N.m("ADD", N.m("DIVIDE", z, o["h"]), .5), v.inputs[1]); N.l.new(v.outputs[0], img.inputs[0]); col = img.outputs[0]; rough = .4
        if o.get("glow"): N.l.new(col, B.inputs["Emission Color"]); B.inputs["Emission Strength"].default_value = o["glow"]
    elif kind == "face":                                # sticker on the front of the head
        img = N.add("ShaderNodeTexImage", extension="CLIP"); img.image = bpy.data.images.load(os.path.join(FACES, o["img"]), check_existing=True)
        if not img.image.packed_file: img.image.pack()                     # stays in memory: reading it again from disk failed now and then (black faces)
        v = N.add("ShaderNodeCombineXYZ"); N.l.new(N.m("ADD", N.m("MULTIPLY", x, .82), .5), v.inputs[0]); N.l.new(N.m("ADD", N.m("MULTIPLY", z, .82), .53), v.inputs[1]); N.l.new(v.outputs[0], img.inputs[0])
        col = N.mix(N.m("MULTIPLY", img.outputs[1], N.m("LESS_THAN", y, -.1)), a, img.outputs[0]); rough = .45
    if kind not in ("face", "glow", "frosting", "hair", "image"): col = N.mix(1.0, col, dirt, "MULTIPLY")
    if kind in ("grass", "shingle", "cobble", "planks", "brick", "plaster"):      # snow lies on everything that looks up; season("snow") switches it on
        up = N.add("ShaderNodeSeparateXYZ"); N.l.new(N.add("ShaderNodeNewGeometry").outputs["True Normal"], up.inputs[0]); lies = N.m("MULTIPLY", N.m("SUBTRACT", N.m("ADD", up.outputs[2], N.m("MULTIPLY", N.noise(1.1, co), .3)), .62), 7.0, clamp=True)
        f = N.add("ShaderNodeMath", operation="MULTIPLY", name="SNOW"); f.inputs[1].default_value = 0; N.l.new(lies, f.inputs[0]); col = N.mix(f.outputs[0], col, (.60, .68, .84, 1))
    N.put(B.inputs["Base Color"], col); B.inputs["Roughness"].default_value = o.get("rough", rough); B.inputs["Metallic"].default_value = o.get("metal", 0)
    if height is not None:
        bp = N.add("ShaderNodeBump"); bp.inputs["Distance"].default_value = dist; bp.inputs["Strength"].default_value = .9; N.l.new(height, bp.inputs["Height"]); N.l.new(bp.outputs[0], B.inputs["Normal"])
    _mats[key] = M; return M


# ---------------------------------------------------------------- shapes
def obj(name, bm, m, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    if m: me.materials.append(m)
    ob.parent = parent; ob.location = loc; ob.rotation_euler = [math.radians(r) for r in rot]
    if bevel:
        b = ob.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 4; b.limit_method = "ANGLE"; b.harden_normals = True
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return ob
def box(name, size, loc, m, parent=None, rot=(0, 0, 0), bevel=.06):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts); return obj(name, bm, m, parent, loc, rot, bevel)
def cyl(name, r1, r2, h, loc, m, parent=None, rot=(0, 0, 0), bevel=.05, seg=40):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h); return obj(name, bm, m, parent, loc, rot, bevel)
# A worker owns the prototypes. Return an independent mesh to obj(), which frees it.
# All material, transform and parenting decisions remain per object.
from functools import lru_cache

@lru_cache(maxsize=96)
def _sphere(r, scale, lumpy, seed, sub):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    if lumpy:
        rnd = random.Random(seed)
        ph = [rnd.uniform(0, 6) for _ in range(6)]
        for v in bm.verts:
            n = v.co.normalized()
            f = 1 + lumpy * (math.sin(n.x * 5 + ph[0]) * math.sin(n.y * 5 + ph[1]) + .6 * math.sin(n.z * 9 + ph[2]) * math.sin(n.x * 9 + ph[3]))
            v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) * f
    else:
        for v in bm.verts:
            v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return bm

def ball(name, r, loc, m, parent=None, scale=(1, 1, 1), lumpy=0, seed=0, sub=4):
    bm = _sphere(r,tuple(scale),lumpy,seed if lumpy else 0,sub).copy()
    return obj(name, bm, m, parent, loc)
@lru_cache(maxsize=32)
def _ring(R,r,scale):
    bm = bmesh.new(); A, C = 40, 12; g = [[bm.verts.new(((R + r * math.cos(c * math.tau / C)) * math.cos(a * math.tau / A) * scale[0], (R + r * math.cos(c * math.tau / C)) * math.sin(a * math.tau / A) * scale[1], r * math.sin(c * math.tau / C) * scale[2])) for c in range(C)] for a in range(A)]
    for a in range(A):
        for c in range(C): bm.faces.new((g[a][c], g[(a + 1) % A][c], g[(a + 1) % A][(c + 1) % C], g[a][(c + 1) % C]))
    return bm

def ring(name, R, r, loc, m, parent=None, rot=(0, 0, 0), scale=(1, 1, 1)):
    return obj(name, _ring(R,r,tuple(scale)).copy(), m, parent, loc, rot)
FAT = "C:/Windows/Fonts/ARLRDBD.TTF"
if not __import__("os").path.exists(FAT): FAT = "C:/Windows/Fonts/seguibl.ttf"      # the round font comes with Office, not with Windows
def words(text, size, loc, m, parent=None, rot=(90, 0, 0), depth=.03, fat=False, grow=0):
    c = bpy.data.curves.new(text, "FONT"); c.offset = grow
    if fat: c.font = bpy.data.fonts.load(FAT, check_existing=True)
    c.body = text; c.size = size; c.extrude = depth; c.align_x = "CENTER"; c.align_y = "CENTER"; o = bpy.data.objects.new(text, c); bpy.context.collection.objects.link(o)
    c.materials.append(m); o.parent = parent; o.location = loc; o.rotation_euler = [math.radians(r) for r in rot]; return o
def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e); e.location = loc; e.rotation_euler = [math.radians(r) for r in rot]; e.parent = parent; return e


def lock(bm, start, path, width, flat=.45, seg=9, nrm=None):
    """One tapered strand of hair through the points of a bent path."""
    prev = None; p0, p1, p2 = (Vector(start) + Vector(q) for q in path); n = Vector(nrm or start).normalized()
    for i in range(seg + 1):
        s = i / seg; c = p0 * (1 - s) ** 2 + p1 * 2 * s * (1 - s) + p2 * s * s; t = ((p1 - p0) * (1 - s) + (p2 - p1) * s).normalized()
        side = t.cross(n).normalized() if t.cross(n).length > .01 else Vector((1, 0, 0)); up = side.cross(t).normalized(); w = width * (.55 + 1.5 * s * (1 - s)) * (1 - s ** 3) + .004
        r = [bm.verts.new(c + side * math.cos(k * math.tau / 6) * w + up * math.sin(k * math.tau / 6) * w * flat) for k in range(6)]
        if prev:
            for k in range(6): bm.faces.new((prev[k], prev[(k + 1) % 6], r[(k + 1) % 6], r[k]))
        prev = r


def hair(head, style, color, seed=1, hat=False):
    """Hair is made of 90-170 strands over a cap, never of boxes."""
    rnd = random.Random(seed); m = mat("hair", color); bm = bmesh.new(); R = Vector((.66, .64, .60)); n = 170
    for i in range(n):
        z = 1 - 1.25 * (i + .5) / n; a = i * 2.39996; r = math.sqrt(max(0, 1 - z * z)); d = Vector((r * math.cos(a), r * math.sin(a), z)); front = -d.y
        if front > .35 and d.z < .40: continue
        if d.z < -.12 and style != "long": continue
        if hat and d.z > .34: continue                  # nothing sticks through a hat
        sq = ((d.x * d.x + d.y * d.y) ** 2 + d.z ** 4) ** -.25; st = Vector((d.x * R.x * sq, d.y * R.y * sq, d.z * R.z * sq + .04)); j = lambda q: rnd.uniform(-q, q)
        if style == "swoop":                            # messy, thrown to one side, fringe over the brow
            if front > .3: p = ((0, 0, 0), (.04 + j(.08), -.15, .10 + j(.04)), (.13 + j(.16), -.16 + j(.04), -.13 + j(.07)))
            elif d.z > .55: p = ((0, 0, 0), (d.x * .25 + .1, d.y * .2, .24 + j(.08)), (.38 + d.x * .3 + j(.1), d.y * .4 + j(.1), .12 + j(.12)))
            else: p = ((0, 0, 0), (d.x * .2, d.y * .2, -.05), (d.x * .16 + j(.06), d.y * .16 + j(.05), -.36 + j(.08)))
            w = .115
        elif style == "spiky": p = ((0, 0, 0), (d.x * .2, d.y * .2, .12 + j(.05)), (d.x * .5 + j(.15), d.y * .45 - .1 + j(.15), .30 + j(.12) - (.45 if d.z < .3 else 0))); w = .11
        elif style == "thin":                           # grandpa: only a soft ring above the ears
            if d.z > .5: continue
            p = ((0, 0, 0), (d.x * .16, d.y * .16, .03), (d.x * .2 + j(.05), d.y * .2 + j(.05), -.2 + j(.05))); w = .13
        else:                                           # long / bun
            L = 1.25 if style == "long" and front < .2 else (.12 if front > .3 else .3)
            p = ((0, 0, 0), (d.x * .22, d.y * .22, -.02), (d.x * .28 + j(.05), d.y * .25 + j(.05), -L + j(.12))); w = .13
        lock(bm, st, p, w * rnd.uniform(.8, 1.25))
    obj("hair", bm, m, head)
    if style != "thin":
        cap = bmesh.new(); bmesh.ops.create_icosphere(cap, subdivisions=4, radius=1); 
        for v in cap.verts: q = ((v.co.x ** 2 + v.co.y ** 2) ** 2 + v.co.z ** 4) ** -.25; v.co = Vector((v.co.x * q * .650, v.co.y * q * .650, v.co.z * q * .625))      # same rounded shape as the head
        bmesh.ops.delete(cap, geom=[v for v in cap.verts if (v.co.y < -.18 and v.co.z < .36) or v.co.z < -.05], context="VERTS"); obj("cap", cap, m, head, (0, 0, .012))
    if style == "bun": ball("bun", .34, (0, .12, .82), m, head, lumpy=.05); ring("band", .24, .05, (0, .1, .62), mat("plain", "#e0607a"), head)


def moustache(head, style="brush", color="#6b3d1f", sides=(-1, 1), tilt=0, bow=False, seed=3):
    """A huge one, wider than the head. Returns its pivot under the nose: scale it for the pop, turn it for a wiggle."""
    g = empty("stache", (0, -.60, -.215), (0, tilt, 0), head); bm = bmesh.new(); rnd = random.Random(seed); n = dict(brush=30, handlebar=20, curl=18, pencil=9, horseshoe=26)[style]
    for s in sides:
        for i in range(n):
            u = i / (n - 1); j = lambda q: rnd.uniform(-q, q); st = (s * (.01 + .10 * u), -.02 - .05 * rnd.random(), .05 - .10 * rnd.random())
            if style == "brush": p = ((0, 0, 0), (s * (.22 + .12 * u), -.13 + j(.02), .07 + j(.05)), (s * (.42 + .26 * u) + j(.04), -.02 + j(.03), -.17 + j(.08))); w = .085
            elif style == "handlebar": p = ((0, 0, 0), (s * (.50 + j(.05)), -.12 + j(.02), -.14 + j(.05)), (s * (.84 + j(.04)), -.04, .28 + j(.04))); w = .072
            elif style == "curl": p = ((0, 0, 0), (s * (.36 + j(.04)), -.12 + j(.02), -.05 + j(.04)), (s * (.72 + j(.02)), -.04, -.03 + j(.03))); w = .066
            elif style == "pencil": p = ((0, 0, 0), (s * .28, -.07, .03 + j(.01)), (s * .56, -.02, -.05 + j(.01))); w = .03
            else: p = ((0, 0, 0), (s * (.30 + j(.04)), -.12, .10 + j(.03)), (s * (.36 + j(.05)), -.05, -.66 + j(.06))); w = .075
            lock(bm, st, p, w * rnd.uniform(.85, 1.2), nrm=(0, -1, .2))
    m = mat("hair", color); obj("stache_hair", bm, m, g)
    if style == "curl":
        for s in sides: ring("curl", .13, .055, (s * .80, -.06, .10), m, g, (90, 0, 0))
    if bow:
        pk = mat("plain", "#ff6fa5", rough=.6); ball("knot", .08, (0, -.17, .05), pk, g, sub=2)
        for s in (-1, 1): cyl("bow", .17, .04, .22, (s * .14, -.17, .06), pk, g, (0, s * -90, 0), .02, 16)
    return g


# ---------------------------------------------------------------- people
def person(name, loc, yaw=0, scale=1.0, skin="#f2c39b", face="happy.png", hairstyle="swoop", haircolor="#6b3d1f", shirt=("knit", "#f0761d"), pants="#2f4f86",
           shoes="#f3f3f0", extras=(), pose=None, seed=1):
    """pose: degrees. ra/la = arms (forward, out), rl/ll = legs forward, lean, turn, nod, tilt, hop (studs)."""
    P = dict(ra=(0, 4), la=(0, 4), rl=0, ll=0, lean=0, turn=0, nod=0, tilt=0, hop=0); P.update(pose or {})
    root = empty(name, loc, (0, 0, yaw)); root.scale = (scale,) * 3; body = empty(name + "_body", (0, 0, 2), (0, 0, 0), root); sk = mat("skin", skin, rough=.5); top = mat(*shirt) if isinstance(shirt, tuple) else shirt
    box("torso", (2, 1, 2), (0, 0, 1), top, body, bevel=.10); box("hem", (2.06, 1.06, .22), (0, 0, .12), top, body, bevel=.07)
    parts = dict(root=root, body=body)
    for s, k in ((-1, "ra"), (1, "la")):
        sh = empty(k, (s * 1.02, 0, 1.86), (0, 0, 0), body); sh2 = empty(k + "2", (0, 0, 0), (0, 0, 0), sh); parts[k] = (sh, sh2)
        box("sleeve", (.96, .96, 1.52), (s * .5, 0, -.62), top, sh2, bevel=.10); box("cuff", (1.0, 1.0, .16), (s * .5, 0, -1.34), top, sh2, bevel=.06); box("hand", (.88, .88, .52), (s * .5, 0, -1.64), sk, sh2, bevel=.12)
    jeans = mat("denim", pants)
    for s, k in ((-1, "rl"), (1, "ll")):
        hip = parts[k] = empty(k, (s * .5, 0, 0), (0, 0, 0), body); box("leg", (.97, .97, 1.62), (0, 0, -.80), jeans, hip, bevel=.07); box("roll", (1.03, 1.03, .16), (0, 0, -1.50), mat("denim", "#9db7d8"), hip, bevel=.05)
        box("shoe", (1.0, 1.22, .32), (0, -.12, -1.76), mat("plain", shoes), hip, bevel=.10); box("sole", (1.05, 1.28, .12), (0, -.12, -1.94), mat("plain", "#ffffff"), hip, bevel=.04); box("tread", (.96, 1.18, .05), (0, -.12, -1.99), mat("plain", "#e3ddd4"), hip, bevel=.02); [box("pad", (w_, h_, .04), (0, y_, -2.01), mat("plain", "#bdb4aa"), hip, bevel=.015) for w_, h_, y_ in ((.72, .56, -.36), (.62, .30, .24))]      # toe pad and heel pad: four grooves looked like a radiator
    neck = parts["neck"] = empty(name + "_neck", (0, 0, 2.0), (0, 0, 0), body)
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=.62, radius2=.62, depth=1.2); head = obj("head", bm, mat("face", skin, img=face), neck, (0, 0, .62), bevel=.24); parts["head"] = head
    if hairstyle: hair(head, hairstyle, haircolor, seed, any((e if isinstance(e, str) else e[0]) in ("beanie", "nightcap", "cap", "tophat", "chefhat") for e in extras))
    for e in extras:
        if e == "hood":
            ring("hood", .62, .22, (0, .22, 1.98), top, body, (-16, 0, 0), (1.12, .86, .8)); box("pocket", (1.24, .1, .56), (0, -.53, .58), top, body, bevel=.05)
            for s in (-1, 1): cyl("string", .035, .035, .62, (s * .22, -.56, 1.56), mat("plain", "#fff6e8"), body, bevel=0, seg=10); ball("tip", .06, (s * .22, -.56, 1.24), mat("plain", "#fff6e8"), body, sub=2)
        if e == "badge": cyl("badge", .27, .27, .05, (.55, -.54, 1.50), mat("plain", "#fff6e8"), body, (90, 0, 0), .02); words("B", .40, (.55, -.58, 1.50), mat("plain", "#d5401f"), body)
        if e == "cardigan":
            box("panel", (.62, .06, 1.9), (0, -.50, 1), mat("plain", "#f1eadb"), body, bevel=.02)
            for i in range(3): ball("button", .07, (.42, -.53, .5 + i * .5), mat("plain", "#e6c878"), body, sub=2)
        if e == "glasses":
            for s in (-1, 1): ring("lens", .21, .028, (s * .245, -.64, .10), mat("plain", "#3a2a20", rough=.3), head, (90, 0, 0))
            box("bridge", (.12, .04, .04), (0, -.66, .13), mat("plain", "#3a2a20"), head, bevel=.01)
        if e == "moustache":
            b2 = bmesh.new()
            for s in (-1, 1):
                for i in range(7): lock(b2, (s * .04, -.62, -.17), ((0, 0, 0), (s * (.12 + .02 * i), -.10, .03 - .012 * i), (s * (.30 - .03 * i), -.03, -.10 - .015 * i)), .07)
            obj("moustache", b2, mat("hair", "#f1f1f4"), head)
        if e == "apron": m_ = mat("dots", "#fff4ee", "#f3a0b0"); box("apron", (1.6, .05, 1.25), (0, -.50, .72), m_, body, bevel=.02); box("bib", (1.0, .05, .72), (0, -.50, 1.66), m_, body, bevel=.02); box("tie", (2.05, 1.05, .14), (0, 0, 1.30), mat("plain", "#f3a0b0"), body, bevel=.04)
        if isinstance(e, tuple) and e[0] == "beanie":
            w_ = mat("knit", e[1]); b4 = bmesh.new(); bmesh.ops.create_icosphere(b4, subdivisions=4, radius=1); bmesh.ops.scale(b4, vec=(.75, .75, .62), verts=b4.verts); bmesh.ops.delete(b4, geom=[v for v in b4.verts if v.co.z < -.02], context="VERTS"); obj("beanie", b4, w_, head, (0, .02, .34)); ring("bband", .70, .11, (0, .02, .36), w_, head, scale=(1, 1, 1.5)); ball("pom", .22, (0, .02, 1.04), mat("knit", e[2] if len(e) > 2 else "#ffffff", k=1.4), head, lumpy=.12, sub=3)
        if isinstance(e, tuple) and e[0] == "nightcap":
            w_ = mat("stripes", e[1], "#ffffff", 1.8); b4 = bmesh.new(); prev = None
            for i in range(15):
                u = i / 14; c = Vector((.95 * u * u * 1.05, .1 * u, .34 + 1.15 * math.sin(u * 2.2) * .9)); r_ = .74 * (1 - u) ** .8 + .05; rr = [b4.verts.new(c + Vector((math.cos(k * math.tau / 24) * r_, math.sin(k * math.tau / 24) * r_, 0))) for k in range(24)]
                if prev: [b4.faces.new((prev[k], prev[(k + 1) % 24], rr[(k + 1) % 24], rr[k])) for k in range(24)]
                prev = rr
            obj("ncap", b4, w_, head); ring("nband", .72, .12, (0, 0, .36), mat("knit", "#ffffff"), head); ball("npom", .2, (1.02, .1, 1.18), mat("knit", "#ffffff"), head, lumpy=.1, sub=3)
        if isinstance(e, tuple) and e[0] == "cap":
            w_ = mat("denim", e[1]); b4 = bmesh.new(); bmesh.ops.create_icosphere(b4, subdivisions=4, radius=1); bmesh.ops.scale(b4, vec=(.73, .73, .46), verts=b4.verts); bmesh.ops.delete(b4, geom=[v for v in b4.verts if v.co.z < -.02], context="VERTS"); obj("cap", b4, w_, head, (0, 0, .36)); o_ = cyl("brim", .62, .62, .08, (0, -.52, .38), w_, head, bevel=.03); o_.scale = (1, 1.1, 1)
        if isinstance(e, tuple) and e[0] == "beard":
            b4 = bmesh.new(); r4 = random.Random(5)
            for i in range(46):
                a_ = math.radians(-96 + 192 * i / 45); st = (.63 * math.sin(a_), -.63 * math.cos(a_), -.20 - .22 * math.cos(a_) ** 2 + r4.uniform(-.05, .05)); lock(b4, st, ((0, 0, 0), (.10 * math.sin(a_), -.12 * math.cos(a_), -.10), (.04 * math.sin(a_) + r4.uniform(-.04, .04), -.05 * math.cos(a_), -.40 + r4.uniform(-.06, .06))), .10)
            obj("beard", b4, mat("hair", e[1]), head)
        if isinstance(e, tuple) and e[0] == "tie": w_ = mat("plain", e[1], rough=.5); box("collar", (.9, .1, .3), (0, -.52, 1.9), mat("plain", "#ffffff"), body, bevel=.03); box("tie", (.34, .08, 1.3), (0, -.55, 1.2), w_, body, bevel=.05); box("knot", (.3, .12, .26), (0, -.57, 1.86), w_, body, bevel=.06)
        if isinstance(e, tuple) and e[0] == "cuffs":
            for s_, k_ in ((-1, "ra"), (1, "la")): box("dcuff", (1.05, 1.05, .62), (s_ * .5, 0, -1.12), mat("glow", e[1], power=.35), parts[k_][1], bevel=.08)
        if e == "zip": w_ = mat("plain", "#d9dde6", rough=.25); box("zip", (.09, .07, 1.8), (0, -.53, 1.02), w_, body, bevel=.01); box("pull", (.16, .08, .28), (.02, -.57, 1.74), w_, body, bevel=.03); ring("coll", .58, .20, (0, 0, 2.02), top, body, scale=(1.05, .95, 1.2))
        if e == "veil": w_ = mat("plaster", "#ffffff"); box("veil", (1.7, .12, 2.7), (0, .72, -.75), w_, head, (8, 0, 0), .05); ring("crown", .5, .1, (0, 0, .62), mat("plain", "#ffd9e6"), head)
        if e == "tophat": dk = mat("plain", "#26242e", rough=.35); cyl("tbrim", 1.0, 1.0, .08, (0, 0, .56), dk, head, bevel=.03); cyl("tcrown", .62, .70, 1.05, (0, 0, 1.08), dk, head, bevel=.05); cyl("tband", .645, .655, .2, (0, 0, .72), mat("plain", "#d5483f"), head, bevel=.01)
        if isinstance(e, tuple) and e[0] == "sash": o_ = box("sash", (.42, 1.08, 2.55), (0, 0, 1.0), mat("plain", e[1], rough=.4), body, (0, 38, 0), .04); box("medal", (.4, .1, .4), (.55, -.56, .35), mat("plain", "#e8bf4d", rough=.2), body, (0, 45, 0), .05)
        if isinstance(e, tuple) and e[0] == "scarf": w_ = mat("knit", e[1], e[2] if len(e) > 2 else e[1], bands=2.2); ring("scarf", .60, .2, (0, -.02, 2.02), w_, body, (0, 0, 0), (1, 1, .9)); box("stail", (.42, .16, 1.1), (.42, -.58, 1.42), w_, body, (0, 6, 0), .06)
        if e == "chefhat": cyl("hatband", .66, .66, .34, (0, 0, .62), mat("plain", "#ffffff"), head, bevel=.05); ball("puff", .82, (0, 0, 1.10), mat("plain", "#ffffff"), head, (1, 1, .62), .09, 3)
        if isinstance(e, tuple) and e[0] == "skirt":
            b3 = bmesh.new(); A = 72; rows = [[b3.verts.new(((1.04 + .62 * h) * math.cos(a * math.tau / A) * (1 + .07 * h * math.sin(a * math.tau / A * 11)), (.60 + .52 * h) * math.sin(a * math.tau / A) * (1 + .07 * h * math.sin(a * math.tau / A * 11)), .15 - 1.15 * h)) for a in range(A)] for h in (0, .25, .5, .75, 1)]
            for i in range(4):
                for a in range(A): b3.faces.new((rows[i][a], rows[i + 1][a], rows[i + 1][(a + 1) % A], rows[i][(a + 1) % A]))
            obj("skirt", b3, mat(*e[1:]), body)
    pose_now(parts, P); return parts


# ---------------------------------------------------------------- movement: every pose is a function of time
def pose_now(parts, P):
    P = {**dict(ra=(0, 4), la=(0, 4), rl=0, ll=0, lean=0, roll=0, turn=0, nod=0, tilt=0, hop=0), **P}; d = math.radians
    parts["body"].location.z = 2 + P["hop"]; parts["body"].rotation_euler = (d(P["lean"]), d(P["roll"]), 0); parts["neck"].rotation_euler = (d(P["nod"]), d(P["tilt"]), d(P["turn"]))
    for s, k in ((-1, "ra"), (1, "la")): parts[k][0].rotation_euler = (d(-P[k][0]), 0, 0); parts[k][1].rotation_euler = (0, d(-s * P[k][1]), 0)
    parts["rl"].rotation_euler = (d(-P["rl"]), 0, 0); parts["ll"].rotation_euler = (d(-P["ll"]), 0, 0)
def ease(x, kind="io"):
    x = max(0, min(1, x))
    if kind == "back": c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2      # shoots past and settles
    if kind == "in": return x * x
    if kind == "out": return 1 - (1 - x) ** 2
    return .5 - .5 * math.cos(math.pi * x)
def key(t, *ks):
    """key(t, (0, 5), (.4, 90, "back")) -> value at t. Values may be numbers or tuples."""
    if t <= ks[0][0]: return ks[0][1]
    for a, b in zip(ks, ks[1:]):
        if t <= b[0]:
            f = ease((t - a[0]) / (b[0] - a[0]), b[2] if len(b) > 2 else "io"); A, B = a[1], b[1]
            return tuple(p + (q - p) * f for p, q in zip(A, B)) if isinstance(A, tuple) else A + (B - A) * f
    return ks[-1][1]
RUN = 6.4                                                # studs of ground per full run cycle (two steps)
def run_pose(dist, amount=1.0):
    """Legs follow the ground covered, never the clock. Two moments per cycle with both feet in the air."""
    a = dist / RUN * math.tau; k = amount
    return dict(rl=46 * k * math.sin(a), ll=-46 * k * math.sin(a), ra=(-52 * k * math.sin(a - .3), 6), la=(52 * k * math.sin(a - .3), 6), lean=11 * k, roll=3 * k * math.sin(a), hop=.34 * k * abs(math.sin(a)), nod=-6 * k, turn=-4 * k * math.sin(a))
def blend(A, B, f):
    D = dict(ra=(0, 4), la=(0, 4)); out = {}
    for k in set(A) | set(B):
        a, b = A.get(k, D.get(k, 0)), B.get(k, D.get(k, 0)); out[k] = tuple(p + (q - p) * f for p, q in zip(a, b)) if isinstance(a, tuple) else a + (b - a) * f
    return out
def mood(parts, img, skin="#f2c39b"): parts["head"].data.materials[0] = mat("face", skin, img=img)


# ---------------------------------------------------------------- places
def season(snow=0.0):
    for M in _mats.values():
        n = M.node_tree.nodes.get("SNOW")
        if n: n.inputs[1].default_value = snow
def power(name, k=1.0, color="#ffcf7a"):
    """Light in the windows of one house (or a screen, a lamp): 0 = off, 1 = normal, more = blazing."""
    powers({name:k}, color, force=True)

from ctypes import c_float as _float32

def powers(levels, color="#ffcf7a", force=False):
    """Resolve all requested windows in one pass. New and renamed materials stay visible."""
    wanted = {"glow_" + name:k for name, k in levels.items()}
    for M in _mats.values():
        key = M.name.partition(".")[0]
        if key not in wanted: continue
        k = wanted[key]
        inputs = M.node_tree.nodes["Principled BSDF"].inputs
        strength, base = inputs["Emission Strength"], inputs["Base Color"]
        # Blender stores single-precision values. Compare in that precision and write
        # the original values so a real change follows exactly the previous path.
        energy = 2.6 * k
        tint = rgb(color if k > .05 else "#26365a")
        if force or strength.default_value != _float32(energy).value:
            strength.default_value = energy
        if force or tuple(base.default_value) != tuple(_float32(c).value for c in tint):
            base.default_value = tint

def house(loc, yaw, w, h, d, wall, trim, roof, sign=None, seed=0, win=None):
    rnd = random.Random(seed); g = empty("house", loc, (0, 0, yaw)); W = mat(*wall); T = mat("plain", trim, rough=.7); glow = mat("glow", "#ffcf7a", power=2.6, tag=win or "all"); f = -d / 2
    glow.name = "glow_" + (win or "all")
    box("walls", (w, d, h), (0, 0, h / 2), W, g, bevel=.08); box("base", (w + .3, d + .3, .7), (0, 0, .35), mat("cobble", "#8d8a96", "#b7b0b4", 1.6), g, bevel=.08)
    bm = bmesh.new(); o = .7; v = [bm.verts.new(q) for q in ((-w / 2 - o, f - o, 0), (w / 2 + o, f - o, 0), (w / 2 + o, -f + o, 0), (-w / 2 - o, -f + o, 0), (-w / 2 - o, 0, h * .42), (w / 2 + o, 0, h * .42))]
    for q in ((0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (3, 2, 1, 0)): bm.faces.new([v[i] for i in q])
    obj("roof", bm, mat("shingle", roof, "#" + "".join(f"{int(int(roof[i:i + 2], 16) * .75):02x}" for i in (1, 3, 5))), g, (0, 0, h), bevel=.08, smooth=False)
    floors = max(1, int(h // 4.2)); cols = max(2, int(w // 3))
    for fl in range(floors):
        for c in range(cols):
            x = (c + .5) / cols * w - w / 2; z = 2.6 + fl * 4.0
            if fl == 0 and c == cols // 2: box("door", (1.7, .2, 3.2), (x, f - .06, 1.9), mat("wood", "#7a3e20", "#a55c2c"), g, bevel=.05); box("frame", (2.1, .16, 3.6), (x, f - .02, 2.0), T, g, bevel=.05); ball("knob", .1, (x + .6, f - .22, 1.9), mat("plain", "#e8bf4d", rough=.25), g, sub=2); continue
            box("frame", (1.9, .22, 2.3), (x, f - .05, z), T, g, bevel=.05); box("glass", (1.5, .1, 1.9), (x, f - .14, z), glow if rnd.random() < .75 else mat("plain", "#38507c", rough=.15), g, bevel=.02)
            box("bar", (.1, .06, 1.9), (x, f - .22, z), T, g, bevel=0); box("bar2", (1.5, .06, .1), (x, f - .22, z), T, g, bevel=0)
            for s in (-1, 1): box("shutter", (.5, .14, 2.2), (x + s * 1.25, f - .08, z), mat("planks", trim, trim, 2), g, bevel=.03)
            box("planter", (1.8, .5, .36), (x, f - .34, z - 1.32), mat("wood", "#6b3d22", "#94582f"), g, bevel=.04)
            for i in range(6): ball("flower", .17, (x - .7 + i * .28, f - .38, z - 1.05 + rnd.uniform(0, .12)), mat("plain", rnd.choice(["#ff6f91", "#ffd166", "#ffffff", "#ff9a5a"])), g, sub=2)
    if sign:
        box("board", (w * .72, .3, 1.3), (0, f - .3, 4.35), mat("wood", "#7c4a2a", "#a86a3c"), g, bevel=.08); words(sign, 1.0, (0, f - .5, 4.35), mat("plain", "#fff1d0"), g)
        for i in range(8): box("awning", (w * .72 / 8, 1.7, .12), (-w * .36 + w * .72 * (i + .5) / 8, f - .95, 3.45), mat("plain", "#ff6b6b" if i % 2 else "#fff8ee"), g, (-24, 0, 0), .02)
    return g
def tree(loc, s=1.0, color=("#3f8f4a", "#7cc35a"), seed=0):
    rnd = random.Random(seed); g = empty("tree", loc); g.scale = (s,) * 3; cyl("trunk", .42, .26, 3.4, (0, 0, 1.7), mat("wood", "#5b3a22", "#80552f"), g)
    for i in range(7): a = i * 2.4; ball("leaf", rnd.uniform(1.0, 1.5), (math.cos(a) * .95 * (i > 0), math.sin(a) * .95 * (i > 0), 4.0 + (i % 3) * .7), mat("grass", *color), g, lumpy=.09, seed=seed + i)
def flags(a, b, n=14, sag=1.6):
    cols = ["#ff6b6b", "#ffd166", "#4ecdc4", "#fff3df", "#b388eb"]; a, b = Vector(a), Vector(b)
    for i in range(n):
        s = (i + .5) / n; p = a.lerp(b, s) - Vector((0, 0, sag * 4 * s * (1 - s))); bm = bmesh.new(); u = (b - a).normalized() * .42
        bm.faces.new([bm.verts.new(q) for q in (p - u, p + u, p - Vector((0, 0, 1.0)))]); obj("flag", bm, mat("plain", cols[i % 5], rough=.8))
    c = bpy.data.curves.new("rope", "CURVE"); c.dimensions = "3D"; c.bevel_depth = .035; sp = c.splines.new("POLY"); sp.points.add(24)
    for i in range(25): s = i / 24; p = a.lerp(b, s) - Vector((0, 0, sag * 4 * s * (1 - s))); sp.points[i].co = (*p, 1)
    o = bpy.data.objects.new("rope", c); bpy.context.collection.objects.link(o); c.materials.append(mat("plain", "#f3e6cf"))


SKIES = {  # low to high: horizon ... top, cloud light side, cloud shadow side
    "sunset": (["#ffd59a", "#ff9e7d", "#e66f9c", "#8b5fc4", "#3d4aa8"], "#ffd9c7", "#d97bb0"),
    "day": (["#dff4ff", "#a9ddff", "#6cbcf5", "#3f94e6", "#2a6fd0"], "#ffffff", "#c5d9f2"),
    "night": (["#5b5fb0", "#3a3f93", "#232a72", "#151a52", "#0b0f38"], "#6d72c4", "#2d3280"),
    "storm": (["#8d93a8", "#6b7290", "#4d5474", "#343a58", "#23283f"], "#a9aec4", "#474d69")}
def sky(name="sunset", strength=1.0, clouds=.5):
    cols, lit, dark = SKIES[name]; w = bpy.data.worlds.new("sky"); bpy.context.scene.world = w; w.use_nodes = True; N = Nodes(w.node_tree); bg = N.n["Background"]
    co = N.add("ShaderNodeTexCoord").outputs["Generated"]; sx = N.add("ShaderNodeSeparateXYZ"); N.l.new(co, sx.inputs[0]); z = sx.outputs[2]
    base = N.ramp(z, [(p, rgb(c)) for p, c in zip((0, .12, .27, .48, .85), cols)])
    mp = N.add("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.2, 2.2, 7.5); N.l.new(co, mp.inputs[0]); n = N.noise(1.5, mp.outputs[0], 5, .5)
    m2 = N.add("ShaderNodeMapping"); m2.inputs["Scale"].default_value = (2.2, 2.2, 7.5); m2.inputs["Location"].default_value = (0, 0, .22); N.l.new(co, m2.inputs[0]); n2 = N.noise(1.5, m2.outputs[0], 5, .5)
    edge = .62 - clouds * .2; mask = N.ramp(n, [(edge, (0, 0, 0, 1)), (edge + .045, (1, 1, 1, 1))]); shade = N.mix(N.ramp(n2, [(edge - .03, (0, 0, 0, 1)), (edge + .14, (1, 1, 1, 1))]), rgb(lit), rgb(dark))
    col = N.mix(N.m("MULTIPLY", mask, .92), base, shade)
    if name == "night":
        st = N.add("ShaderNodeTexVoronoi"); st.inputs["Scale"].default_value = 90; N.l.new(co, st.inputs["Vector"]); col = N.mix(N.m("LESS_THAN", st.outputs[0], .045), col, (3, 3, 2.6, 1))
    N.l.new(col, bg.inputs[0]); bg.inputs[1].default_value = strength
def sun(rot, color, power, soft=2.0):
    l = bpy.data.lights.new("sun", "SUN"); l.energy = power; l.color = rgb(color)[:3]; l.angle = math.radians(soft); o = bpy.data.objects.new("sun", l); bpy.context.collection.objects.link(o); o.rotation_euler = [math.radians(r) for r in rot]; return o
def lamp(loc, color, power, size=.5):
    l = bpy.data.lights.new("lamp", "POINT"); l.energy = power; l.color = rgb(color)[:3]; l.shadow_soft_size = size; o = bpy.data.objects.new("lamp", l); bpy.context.collection.objects.link(o); o.location = loc; return o
def camera(loc, look, lens=30, focus=None, fstop=2.8):
    c = bpy.data.cameras.new("cam"); o = bpy.data.objects.new("cam", c); bpy.context.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); c.lens = lens
    if focus: c.dof.use_dof = True; c.dof.focus_distance = focus; c.dof.aperture_fstop = fstop
    bpy.context.scene.camera = o; return o
def start():
    global _last_render_settings
    _last_render_settings = None
    _sphere.cache_clear(); _ring.cache_clear()
    bpy.ops.wm.read_factory_settings(use_empty=True); _mats.clear()
BOUNCES, ADAPT = 4, 0
def gpu(on=True):
    """Graphics card for drawing. Only when the owner isn't playing."""
    c = bpy.context.preferences.addons["cycles"].preferences; c.compute_device_type = "OPTIX"; c.get_devices()
    for d in c.devices: d.use = d.type == "OPTIX"
    bpy.context.scene.cycles.device = "GPU"; bpy.context.scene.cycles.denoiser = "OPTIX"
_last_render_settings = None
def configure_picture(w=540, h=960, samples=48, threads=5, engine="CYCLES", card=False):
    s = bpy.context.scene; s.render.use_persistent_data = True; s.render.engine = "CYCLES" if engine == "CYCLES" else "BLENDER_EEVEE"; s.render.resolution_x = w; s.render.resolution_y = h; s.render.resolution_percentage = 100
    if engine == "EEVEE":                               # the quick engine: draws like a game does, about ten times faster
        s.render.engine = "BLENDER_EEVEE"; e = s.eevee; e.taa_render_samples = samples
        for k, v in dict(use_shadows=True, shadow_ray_count=2, shadow_step_count=6, use_raytracing=True, use_fast_gi=True).items():
            if hasattr(e, k): setattr(e, k, v)
    if engine == "CYCLES":
        s.cycles.device = "GPU" if card else "CPU"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.cycles.max_bounces = BOUNCES; s.cycles.use_adaptive_sampling = ADAPT > 0; s.cycles.adaptive_threshold = ADAPT or .01; s.cycles.adaptive_min_samples = 6; s.render.threads_mode = "FIXED"; s.render.threads = threads
    s.view_settings.view_transform = "Standard"; s.view_settings.look = "None"; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 93

def picture(path, w=540, h=960, samples=48, threads=5, engine="CYCLES", card=False, reuse_settings=False):
    global _last_render_settings
    s = bpy.context.scene
    signature = (s.as_pointer(), w, h, samples, threads, engine, card, BOUNCES, ADAPT)
    # Only film mode owns the settings across calls. Stills and benchmarks can change them.
    if not reuse_settings or signature != _last_render_settings:
        configure_picture(w,h,samples,threads,engine,card)
        _last_render_settings = signature if reuse_settings else None
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)



# ---------------------------------------------------------------- speed: few objects instead of thousands
def raw():
    """Saves the coordinates for the surfaces without melting: for quick looks at a few shots."""
    vl = bpy.context.view_layer; things = [o for o in bpy.data.objects if o.type in ("FONT", "CURVE") or (o.type == "MESH" and not o.data.attributes.get("oc"))]
    for o in bpy.data.objects: o.select_set(False)
    for o in things: o.select_set(True)
    vl.objects.active = things[0]; bpy.ops.object.convert(target="MESH")
    for o in things:
        me = o.data; co = [0.0] * (3 * len(me.vertices)); me.vertices.foreach_get("co", co); at = me.attributes.get("oc") or me.attributes.new("oc", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", co)
    return len(things)
def melt(static=(), keep=()):
    """Everything that moves together becomes one object. static = collections whose things never move; keep = pivots in them that do.
    Surfaces read their place from the saved attribute "oc", so patterns stay exactly where they were."""
    vl = bpy.context.view_layer; things = [o for o in bpy.data.objects if o.type in ("MESH", "FONT", "CURVE")]
    for o in bpy.data.objects: o.select_set(False)
    for o in things: o.select_set(True)
    vl.objects.active = things[0]; bpy.ops.object.convert(target="MESH"); vl.update()
    from array import array
    prepared = set()
    for o in bpy.data.objects:
        if o.type != "MESH" or o.data.as_pointer() in prepared: continue
        me = o.data
        prepared.add(me.as_pointer())
        co = array("f",[0.0]) * (3 * len(me.vertices))
        me.vertices.foreach_get("co",co)
        at = me.attributes.get("oc") or me.attributes.new("oc","FLOAT_VECTOR","POINT")
        at.data.foreach_set("vector",co)
    moving = set()
    for k in keep: moving |= {k, *k.children_recursive}
    groups = {}
    for o in [o for o in bpy.data.objects if o.type == "MESH" and o.name.split(".")[0] != "head"]:
        c = o.users_collection[0].name; key_ = ("static", c) if c in static and o not in moving else ("pivot", o.parent.name if o.parent else o.name); groups.setdefault(key_, []).append(o)
    joins = []
    for (kind, name), L in groups.items():
        if len(L) < 2 and kind == "pivot": continue
        col = L[0].users_collection[0]; base = bpy.data.objects.new("melt_" + name, bpy.data.meshes.new("melt_" + name)); base.data.attributes.new("oc", "FLOAT_VECTOR", "POINT"); col.objects.link(base)
        if kind == "pivot" and L[0].parent: base.parent = L[0].parent
        joins.append((base,L))
    # Make all pivot transforms available with a single explicit view layer update.
    vl.update()
    for o in list(vl.objects.selected): o.select_set(False)
    for base, L in joins:
        for o in L: o.select_set(True)
        base.select_set(True)
        vl.objects.active = base
        if "FINISHED" not in bpy.ops.object.join():
            raise RuntimeError("Mesh join failed: "+base.name)
        base.select_set(False)
    return len([o for o in bpy.data.objects if o.type == "MESH"])
