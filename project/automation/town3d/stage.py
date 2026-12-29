"""Actors, props, places and the shot clock. An episode file only says what happens in each shot.
World map: the street S at (0, 0), the classroom C at (0, 300), the house K at (0, 600). Everything not used in a shot waits underground."""
import bpy, bmesh, math, json, os, random, re
from mathutils import Vector, Matrix, Euler
from kit import *
import kit, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import home as where
CACHE = "C:/Studio/tools/town3d"; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ORIGIN = {"T": Vector((0, 1800, 0)), "E": Vector((0, 1500, 0)), "W": Vector((0, 1200, 0)), "S": Vector((0, 0, 0)), "C": Vector((0, 300, 0)), "K": Vector((0, 600, 0)), "B": Vector((0, 900, 0))}; NOW = dict(o=Vector((0, 0, 0)), set=None); AWAY = (0, 0, -500)
D = math.radians
# Process-local escape hatch for A/B checks and episodes that bypass Actor methods.
_FAST_STAGE = os.environ.get("BW_FAST_STAGE", "1") == "1"


# ---------------------------------------------------------------- where new things go
def into(name):
    c = bpy.data.collections.get(name)
    if not c: c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[name]; return c
def boxes(name, items, m, parent=None, bevel=.05, loc=(0, 0, 0)):
    """Many boxes as one object: [(size, place), ...]."""
    bm = bmesh.new()
    for sz, lo in items:
        v = bmesh.ops.create_cube(bm, size=1)["verts"]; bmesh.ops.scale(bm, vec=sz, verts=v); bmesh.ops.translate(bm, vec=lo, verts=v)
    return obj(name, bm, m, parent, loc, bevel=bevel)
def rod(p, q, r, m, parent=None):
    p, q = Vector(p), Vector(q); o = cyl("rod", r, r, (q - p).length, (p + q) / 2, m, parent, bevel=0, seg=14); o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (q - p).to_track_quat("Z", "Y"); return o


# ---------------------------------------------------------------- actors
class Actor:
    all = {}
    def __init__(s, name, pal, scale=1.0, skin="#f2c39b", staches=(), **look):
        into("actors"); s.name, s.pal, s.skin, s.scale = name, pal, skin, scale; s.p = person(name, AWAY, 0, scale, skin=skin, face=s.img("happy"), **look); s.st = {}; s.seed = len(Actor.all); s.last = None
        for k, o in dict(staches).items(): s.st[k] = moustache(s.p["head"], **o)
        s.wear(); Actor.all[name] = s
    def img(s, mood, sfx=""): return f"{CACHE}/faces/{s.pal}_{mood}{sfx}.png"
    def at(s, x, y, z=0, yaw=0, scale=None, stretch=1.0, flat=1.0):
        k = scale or s.scale; r = s.p["root"]; r.location = NOW["o"] + Vector((x, y, z)); r.rotation_euler = (0, 0, D(yaw)); r.scale = (k / math.sqrt(stretch), k * flat / math.sqrt(stretch), k * stretch); s.xyz = Vector((x, y, z)); s.yaw = yaw; s.k = k; s.on = True; return s
    def pose(s, *a, **P):
        s._needs_reset = True
        q = {}
        for d in a: q.update(d)
        q.update(P); pose_now(s.p, q)
        if q.get("rx"): s.p["root"].rotation_euler.x = D(q["rx"]); s.lying = True      # the whole body tips over its feet: + on the face, - on the back
        return s
    def face(s, mood, T, talk=False, blink=True):
        sfx = "_t" if talk and int(T * 9 + s.seed) % 2 == 0 else ("_b" if blink and T > .8 and (T + s.seed * .83) % 3.3 < .13 else ""); f = s.img(mood, sfx)
        if f != s.last:
            m = mat("face", s.skin, img=f); s.p["head"].data.materials[0] = m; s.last = f
            if "kept" in NOW and m.name not in NOW["kept"]: NOW["newface"] = True        # a face the renderer has never seen: see fresh_memory
        return s
    worn = (None, 1.0, 0)
    def wear(s, name=None, k=1.0, wiggle=0):
        s._needs_reset = True
        s.worn = (name, k, wiggle)
        for n, g in s.st.items():
            on = n == name and k > .01; g.scale = (max(k, .001),) * 3 if on else (.001,) * 3
            if not hasattr(s, "tilt0"): s.tilt0 = {}
            s.tilt0.setdefault(n, g.rotation_euler.y); g.rotation_euler.y = s.tilt0[n] + D(wiggle)
            for c in g.children: c.hide_render = not on
        return s
    def head_at(s, up=4.62): return s.xyz + Vector((0, 0, up * s.k))
class Prop:
    all = {}
    def __init__(s, name, g): s.g = g; s.name = name; Prop.all[name] = s; g.location = AWAY; g.rotation_mode = "XYZ"
    def at(s, x, y, z=0, rot=(0, 0, 0), scale=1.0):
        s.link = None; s.g.location = NOW["o"] + Vector((x, y, z)); s.g.rotation_euler = [D(q) for q in rot]; s.g.scale = (scale,) * 3 if not isinstance(scale, tuple) else scale; s.used = True; return s
    def held(s, who, hand="ra", loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
        """In the hand of somebody: loc counts from the palm."""
        i = -1 if hand == "ra" else 1; s.link = (who.p[hand][1], Vector((i * .5, 0, -1.9)) + Vector(loc), rot, scale / who.k); s.used = True; return s
    def on(s, who, part="body", loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0): s.link = (who.p[part], Vector(loc), rot, scale / who.k); s.used = True; return s
    def settle(s):
        """Puts a carried thing where its carrier is now (after everybody has taken their pose)."""
        e, loc, rot, k = s.link; s.g.matrix_world = e.matrix_world @ Matrix.LocRotScale(loc, Euler([D(q) for q in rot]), Vector((k, k, k)))
    link = None
def P(name): return Prop.all[name]
def A(name): return Actor.all[name]


# ---------------------------------------------------------------- small effects, all from fixed pools
def pools():
    into("props"); w = mat("plain", "#ffffff", rough=.9); lv = [mat("grass", "#3f9a4a", "#7bd05c"), mat("grass", "#59b04f", "#a4de6c")]; ch = mat("plain", "#f4f7ff", rough=.2)
    for i in range(12): Prop(f"puff{i}", ball("puff", .3, AWAY, w, lumpy=.08, seed=i, sub=2))
    for i in range(26): Prop(f"leaf{i}", box("leaf", (.42, .05, .26), AWAY, lv[i % 2], bevel=.02))
    for i in range(10): Prop(f"shard{i}", cyl("shard", .02 + .05 * (i % 3), .34, .07, AWAY, ch, bevel=0, seg=3 + i % 3))
    for i in range(16): Prop(f"line{i}", box("line", (.09, .09, .8), AWAY, mat("glow", "#fff2a8", power=1.6), bevel=.03))
def puff(t, x, y, z, size=1.0, n=10):
    """White burst: call with the seconds since the pop."""
    if 0 <= t < .45:
        for i in range(n): a = i * 2.4; r = size * (.5 + 1.5 * ease(t / .45, "out")); P(f"puff{i}").at(x + math.cos(a) * r, y - .3, z + math.sin(a) * r * .8, scale=size * max(.02, 1.3 * (1 - t / .45)))
def burst(kind, t, x, y, z, n, speed=7, up=8, floor=0.05, life=1.6):
    if 0 <= t < life:
        rnd = random.Random(5)
        for i in range(n):
            a = rnd.uniform(0, math.tau); v = rnd.uniform(.4, 1) * speed; h = rnd.uniform(.5, 1) * up; q = max(floor, z + h * t - 11 * t * t); s = min(t, .9)
            P(f"{kind}{i}").at(x + math.cos(a) * v * s, y + math.sin(a) * v * s * .6, q, (rnd.uniform(0, 360) + 500 * s, rnd.uniform(0, 360) + 300 * s, 0), 1)
def shout(t, x, y, z, n=8, size=1.0, life=.35):
    """Yellow lines around something that just happened."""
    if 0 <= t < life:
        for i in range(n): a = i * math.tau / n + .2; r = size * (1.5 + 1.6 * ease(t / life, "out")); P(f"line{i}").at(x + math.cos(a) * r, y, z + math.sin(a) * r, (0, 90 - math.degrees(a), 0), size * (1 - .7 * t / life))


# ---------------------------------------------------------------- props
def props():
    into("props"); met = mat("plain", "#c9ced8", rough=.25); dark = mat("plain", "#2a2c36", rough=.5); wd = mat("wood", "#8a5230", "#c0824a"); red = mat("plain", "#e2473f", rough=.4); wh = mat("plain", "#fbf7ef", rough=.5)
    # car (length along X)
    g = empty("car"); bl = mat("plain", "#4aa3c7", rough=.22); boxes("low", [((9.2, 4.2, 1.5), (0, 0, 1.75))], bl, g, .28); boxes("top", [((5.4, 3.8, 1.5), (-.8, 0, 3.15))], bl, g, .32); gl = mat("plain", "#22344c", rough=.06)
    boxes("glass", [((2.1, 3.9, .95), (-2.1, 0, 3.2)), ((2.1, 3.9, .95), (.45, 0, 3.2)), ((.2, 3.2, .95), (1.86, 0, 3.15)), ((.2, 3.2, .9), (-3.44, 0, 3.15))], gl, g, .06); boxes("stripe", [((9.3, 4.26, .2), (0, 0, 1.7))], wd, g, .03); boxes("bumper", [((.4, 4.3, .5), (4.6, 0, 1.2)), ((.4, 4.3, .5), (-4.6, 0, 1.2))], met, g, .12)
    for s in (-1, 1):
        ball("lamp", .36, (4.62, s * 1.4, 1.95), mat("glow", "#fff3c4", power=1.5), g, (.4, 1, 1), sub=3); boxes("handle", [((.6, .12, .14), (-.4, s * 2.12, 2.2))], met, g, .03)
        for x in (-2.9, 2.9): cyl("wheel", .92, .92, .7, (x, s * 1.9, .92), dark, g, (90, 0, 0), .14); cyl("hub", .46, .46, .78, (x, s * 1.9, .92), met, g, (90, 0, 0), .06)
    Prop("car", g); g = empty("mirror"); boxes("m", [((.5, .35, .5), (0, 0, 0))], bl, g, .1); boxes("mg", [((.06, .24, .34), (-.26, 0, 0))], met, g, .02); Prop("mirror", g)
    # bike (rides towards +X)
    g = empty("bike"); pk = mat("plain", "#ff6fa5", rough=.3); hub = {}
    for n, x in (("b", -1.15), ("f", 1.15)):
        w = empty("wheel_" + n, (x, 0, .85), parent=g); hub[n] = w; ring("tire", .74, .11, (0, 0, 0), dark, w, (90, 0, 0)); ring("rim", .64, .04, (0, 0, 0), wh, w, (90, 0, 0))
        for i in range(6): a = i * math.pi / 6; rod((math.cos(a) * .64, 0, math.sin(a) * .64), (-math.cos(a) * .64, 0, -math.sin(a) * .64), .02, met, w)
    for p, q in (((-1.15, 0, .85), (-.35, 0, 1.75)), ((-.35, 0, 1.75), (.85, 0, 1.75)), ((-.1, 0, .8), (.85, 0, 1.7)), ((-1.15, 0, .85), (-.1, 0, .8)), ((-.1, 0, .8), (-.42, 0, 1.95)), ((1.15, 0, .85), (.8, 0, 2.35))): rod(p, q, .075, pk, g)
    boxes("seat", [((.8, .5, .18), (-.45, 0, 2.02))], wh, g, .08); rod((.8, -.7, 2.4), (.8, .7, 2.4), .06, met, g); boxes("basket", [((.7, .9, .6), (1.3, 0, 2.15))], mat("planks", "#d9a662", "#e8c188", 4), g, .06)
    for s in (-1, 1): rod((.8, s * .62, 2.4), (.8, s * .95, 2.4), .1, pk, g)
    Prop("bike", g); Prop.all["bike"].hub = hub
    # big round bush
    g = empty("bush"); r = random.Random(2)
    for i in range(16): a = i * 2.4; q = .5 + 1.5 * math.sqrt(i / 16); ball("b", r.uniform(1.0, 1.4), (math.cos(a) * q * 1.25, math.sin(a) * q * .8, 1.1 + (1 - i / 16) * 1.5), mat("grass", "#3a8f45", "#7ccf5d"), g, lumpy=.13, seed=i, sub=4)
    for i in range(16): a = i * 2.1; ball("fl", .17, (math.cos(a) * 2.3, -1.5 - abs(math.sin(a * 1.7)) * .5, 1.0 + (i % 5) * .55), mat("plain", ["#ff8fb3", "#fff3b0"][i % 2]), g, sub=2)
    Prop("bush", g)
    # tube television with a real little person inside
    g = empty("tv"); boxes("case", [((.4, 4.6, 3.7), (.9, 0, 1.85)), ((1.8, 4.6, .45), (0, 0, .22)), ((1.8, 4.6, .45), (0, 0, 3.5)), ((1.8, .5, 3.7), (0, -2.05, 1.85)), ((1.8, .9, 3.7), (0, 1.85, 1.85))], wd, g, .1); tvm = mat("glow", "#9fc7ff", power=1.1, tag="tv"); tvm.name = "glow_tv"; boxes("back", [((.1, 3.6, 3.2), (.66, 0, 1.85))], tvm, g, 0)
    for i in range(3): cyl("knob", .18, .18, .2, (-.95, 1.88, 2.7 - i * .6), met, g, (0, 90, 0), .04, 20)
    rod((.2, 0, 3.7), (.2, -1.3, 5.3), .04, met, g); rod((.2, 0, 3.7), (.2, 1.3, 5.3), .04, met, g); boxes("stand", [((2.2, 5, .3), (0, 0, -.15)), ((1.9, .3, 1.4), (0, -2, -.9)), ((1.9, .3, 1.4), (0, 2, -.9))], wd, g, .06); l = lamp((-1.3, -.9, 2.7), "#dfeaff", 34, .3); l.parent = g; l2 = lamp((-1.3, .9, 1.6), "#dfeaff", 20, .3); l2.parent = g; Prop("tv", g); P("tv").lamps = (l, l2)
    # things for the hand
    g = empty("marker"); cyl("m", .13, .13, 1.0, (0, 0, 0), dark, g, bevel=.03, seg=18); cyl("tip", .02, .08, .2, (0, 0, -.58), dark, g, bevel=0, seg=12); cyl("cap", .15, .15, .4, (0, 0, .5), wh, g, bevel=.04, seg=18); Prop("marker", g)
    g = empty("shaver"); boxes("s", [((.36, .3, 1.0), (0, 0, 0))], red, g, .12); boxes("h", [((.44, .34, .22), (0, 0, .58))], met, g, .05); Prop("shaver", g)
    g = empty("bag"); boxes("b", [((1.1, .7, 1.4), (0, 0, 0))], mat("plaster", "#c79a63"), g, .05); boxes("f", [((1.12, .72, .25), (0, 0, .72))], mat("plaster", "#a87c48"), g, .04); words("LUNCH", .32, (0, -.37, 0), dark, g); Prop("bag", g)
    g = empty("pizza"); cyl("p", 1.0, 1.0, .12, (0, 0, 0), mat("wood", "#e0a54a", "#efc06a"), g, (90, 0, 0), .05); cyl("c", .86, .86, .14, (0, -.02, 0), mat("frosting", "#f2c53d"), g, (90, 0, 0), .04)
    for i in range(6): a = i * math.tau / 6; cyl("s", .16, .16, .16, (math.cos(a) * .52, -.04, math.sin(a) * .52), red, g, (90, 0, 0), .02, 18)
    Prop("pizza", g)
    g = empty("news"); boxes("n", [((2.4, .06, 1.7), (0, 0, 0))], mat("plaster", "#efe9d8"), g, .01); boxes("l", [((2.0, .02, .09), (0, -.04, .28 - i * .2)) for i in range(5)], mat("plain", "#8a8578"), g, 0); words("TOWN NEWS", .26, (0, -.05, .58), dark, g, depth=.01); Prop("news", g)
    g = empty("plate"); cyl("p", .36, .72, .12, (0, 0, 0), mat("plain", "#f4f7ff", rough=.2), g, bevel=.03); ring("r", .62, .03, (0, 0, .06), mat("plain", "#5b8fd6"), g); Prop("plate", g)
    g = empty("sign"); boxes("s", [((5.2, .14, 3.4), (0, 0, 0))], wh, g, .05); boxes("e", [((5.5, .1, .2), (0, 0, 1.75)), ((5.5, .1, .2), (0, 0, -1.75)), ((.2, .1, 3.6), (-2.7, 0, 0)), ((.2, .1, 3.6), (2.7, 0, 0))], red, g, .04); words("CLASS PHOTO", .74, (0, -.1, .75), dark, g); words("FRIDAY", 1.15, (0, -.1, -.45), red, g); Prop("sign", g)
    g = empty("hammer"); rod((0, 0, -.7), (0, 0, .7), .09, wd, g); boxes("h", [((.9, .36, .36), (0, 0, .75))], met, g, .06); Prop("hammer", g)
    g = empty("therm"); boxes("t", [((1.5, .3, 1.5), (0, 0, 0))], wh, g, .2); cyl("d", .55, .55, .1, (0, -.18, .08), mat("plain", "#9fe0c8", rough=.3), g, (90, 0, 0), .02); words("72", .5, (0, -.25, .08), dark, g); Prop("therm", g)
    g = empty("note"); boxes("n", [((1.0, .12, 1.3), (0, 0, 0))], mat("plain", "#e8b23a"), g, .03); boxes("p", [((.9, .02, 1.15), (0, -.07, 0))], wh, g, .01); boxes("l", [((.7, .02, .05), (0, -.085, .35 - i * .18)) for i in range(5)], dark, g, 0); Prop("note", g)
    g = empty("clock"); cyl("c", 1.0, 1.0, .2, (0, 0, 0), wh, g, (90, 0, 0), .06); ring("r", 1.0, .1, (0, -.05, 0), red, g, (90, 0, 0)); h = empty("hour", (0, -.16, 0), parent=g); boxes("h", [((.12, .04, .55), (0, 0, .25))], dark, h, .02); mi = empty("min", (0, -.2, 0), parent=g); boxes("m", [((.08, .04, .8), (0, 0, .36))], dark, mi, .02); Prop("clock", g); P("clock").h, P("clock").m = h, mi
    # places to sit, ride and roll
    g = empty("lawnchair"); boxes("s", [((2.4, 2.2, .16), (0, 0, 1.35))], mat("stripes", "#3aa0a8", "#ffffff", 1.6), g, .04); o = boxes("b", [((2.4, .16, 2.6), (0, 0, 1.3))], mat("stripes", "#3aa0a8", "#ffffff", .7), g, .04, (0, 1.1, 1.35)); o.rotation_euler.x = D(-16)
    for s in (-1, 1): rod((s * 1.2, -1.1, 0), (s * 1.2, 1.1, 1.4), .07, met, g); rod((s * 1.2, 1.1, 0), (s * 1.2, -1.1, 1.4), .07, met, g); boxes("a", [((.3, 2.0, .14), (s * 1.3, 0, 2.3))], wd, g, .04)
    Prop("lawnchair", g)
    g = empty("skate"); boxes("s", [((2.6, .9, .14), (0, 0, .46))], mat("planks", "#7a5bd0", "#9a7be6", 2), g, .06)
    for x in (-.9, .9):
        for s in (-1, 1): cyl("w", .2, .2, .22, (x, s * .36, .2), wh, g, (90, 0, 0), .04, 18)
    Prop("skate", g)
    g = empty("stroller"); boxes("c", [((2.2, 1.7, .2), (0, 0, 1.5)), ((.2, 1.7, 1.3), (-1.0, 0, 2.1)), ((2.2, .2, .8), (0, -.8, 1.9)), ((2.2, .2, .8), (0, .8, 1.9))], mat("dots", "#6fc3e8", "#ffffff"), g, .08); rod((-1.1, 0, 2.4), (-2.3, 0, 3.6), .07, met, g); rod((-2.3, -.7, 3.6), (-2.3, .7, 3.6), .09, dark, g)
    for x in (-.9, .9):
        for s in (-1, 1): cyl("w", .42, .42, .18, (x, s * .8, .42), dark, g, (90, 0, 0), .06); rod((x, s * .7, .42), (x * .6, s * .7, 1.5), .06, met, g)
    Prop("stroller", g)
    # cat: gray tabby
    g = empty("cat"); gr = mat("stripes", "#8e94a3", "#6f7584", 1.6); boxes("body", [((1.0, 1.7, .9), (0, .3, .95))], gr, g, .22); hd = empty("cathead", (0, -.75, 1.6), parent=g); boxes("head", [((1.15, .95, .95), (0, 0, 0))], gr, hd, .24)
    for s in (-1, 1): cyl("ear", .24, .02, .42, (s * .36, .05, .6), gr, hd, bevel=0, seg=4); ball("eye", .17, (s * .27, -.44, .1), mat("plain", "#e8e27a", rough=.2), hd, (1, .5, 1), sub=3); ball("pup", .09, (s * .27, -.53, .1), dark, hd, (.6, .5, 1.3), sub=2)
    ball("nose", .07, (0, -.51, -.08), mat("plain", "#f08a9a"), hd, sub=2); boxes("leg", [((.26, .26, .6), (x, y, .3)) for x in (-.32, .32) for y in (-.3, .9)], gr, g, .08); t = empty("tail", (0, 1.1, 1.2), parent=g); rod((0, 0, 0), (0, .35, 1.3), .12, gr, t); Prop("cat", g); P("cat").head, P("cat").tail = hd, t
    # photo camera on three legs
    g = empty("camera3"); boxes("c", [((1.4, .9, 1.0), (0, 0, 4.0))], dark, g, .1); cyl("l", .34, .34, .5, (0, .6, 4.0), met, g, (90, 0, 0), .04); boxes("fl", [((.7, .2, .3), (0, .4, 4.75))], mat("glow", "#ffffff", power=2), g, .04)
    for i in range(3): a = i * math.tau / 3; rod((0, 0, 3.6), (math.cos(a) * 1.3, math.sin(a) * 1.3, 0), .08, wd, g)
    Prop("camera3", g)
    g = empty("bird"); ball("b", .32, (0, 0, .3), mat("plain", "#f2c22e"), g, (1, 1.3, 1), sub=3); ball("h", .2, (0, -.32, .62), mat("plain", "#f2c22e"), g, sub=3); cyl("k", .08, .01, .2, (0, -.56, .6), mat("plain", "#f08a2e"), g, (90, 0, 0), 0, 10)
    for s in (-1, 1): ball("e", .04, (s * .12, -.47, .68), dark, g, sub=2)
    Prop("bird", g)
    # picture frames
    for n, w, h in (("frame_dad", 3.0, 3.8), ("frame_class", 5.2, 3.8)):
        g = empty(n); boxes("f", [((w + .5, .2, .28), (0, 0, h / 2 + .1)), ((w + .5, .2, .28), (0, 0, -h / 2 - .1)), ((.28, .2, h + .4), (-w / 2 - .1, 0, 0)), ((.28, .2, h + .4), (w / 2 + .1, 0, 0))], mat("wood", "#a8672f", "#d99a55"), g, .06); f = f"{CACHE}/{n}.jpg"
        box("pic", (w, .06, h), (0, .04, 0), mat("image", img=f, w=w, h=h) if os.path.exists(f) else mat("plain", "#9fc3d8"), g, bevel=0); Prop(n, g)
    ped = empty("pop_stache"); moustache(ped, "brush", "#5a341b", seed=8); Prop("bigstache", ped)
    pools()


# ---------------------------------------------------------------- the street: sidewalk y -2..2, road below, lawns and houses above
def street():
    into("S"); asph = mat("grass", "#565a68", "#6b6f7d"); box("walk", (220, 4, .5), (0, 0, -.25), mat("cobble", "#b9b3bd", "#d5cdc8", .8), bevel=0); box("curb", (220, .4, .6), (0, -2.1, -.3), mat("plain", "#ddd8d2"), bevel=.06); box("road", (220, 12, .3), (0, -8.2, -.45), asph, bevel=0)
    boxes("dash", [((2.6, .3, .04), (x, -8.2, -.28)) for x in range(-108, 110, 6)], mat("plain", "#f6e7a8"), bevel=0); box("lawn", (220, 60, .4), (0, 32, -.2), mat("grass", "#5cad4f", "#8fd468"), bevel=0); box("lawn2", (220, 40, .4), (0, -38.4, -.2), mat("grass", "#5cad4f", "#8fd468"), bevel=0); box("walk2", (220, 4, .5), (0, -16.4, -.25), mat("cobble", "#b9b3bd", "#d5cdc8", .8), bevel=0)
    house((-17, 16, 0), 0, 12, 9.4, 8, ("planks", "#8fc7e8", "#a4d5f2"), "#ffffff", "#3f5f8f", None, 1, win="hero")         # the hero's blue house
    house((1, 17, 0), 0, 12, 9, 8, ("plaster", "#ffd98a"), "#ffffff", "#b5524a", None, 2, win="tyler"); house((-36, 17, 0), 0, 12, 10, 8, ("brick", "#c9654c", "#dd8562"), "#fff4e4", "#5a4a5a", None, 3, win="left"); house((17, 17, 0), 0, 11, 9.6, 8, ("planks", "#9fd6b0", "#b4e4c2"), "#ffffff", "#7a4a8c", None, 4, win="green")
    house((58, 17, 0), 0, 12, 10, 8, ("plaster", "#f6b8a6"), "#fff4e4", "#3f6f8f", None, 5, win="pink"); house((-56, 17, 0), 0, 12, 9, 8, ("planks", "#f3a765", "#f7bd84"), "#ffffff", "#8c3f55", None, 6, win="orange")
    for i, x in enumerate((-44, -27, -10, 8, 26, 44)): house((x, -27, 0), 180, 12, 9 + i % 3, 8, [("plaster", "#ffd98a"), ("brick", "#b9789c", "#cf93b2"), ("planks", "#8fcfc4", "#a6ded2")][i % 3], "#ffffff", ["#b5524a", "#3f4f8f", "#7a4a8c"][i % 3], None, 10 + i, win=f"across{i}")
    # barber shop with a face: two round windows, a red door for a mouth and the biggest mustache in town
    g = empty("barber", (37, 17, 0)); W = mat("plaster", "#fff0d2"); box("walls", (15, 8, 13), (0, 0, 6.5), W, g, bevel=.3); boxes("roof", [((16, 9, .9), (0, 0, 13.2))], mat("plain", "#d5483f"), g, .2); wh = mat("plain", "#ffffff", rough=.3)
    for s in (-1, 1): cyl("eye", 1.75, 1.75, .3, (s * 3.1, -4.1, 9.6), wh, g, (90, 0, 0), .1); ring("rim", 1.8, .22, (s * 3.1, -4.2, 9.6), mat("plain", "#5a341b"), g, (90, 0, 0)); boxes("brow", [((3.4, .5, .55), (s * 3.1, -4.3, 12.0))], mat("hair", "#5a341b"), g, .2)
    pu = empty("pupils", (0, -4.35, 9.6), parent=g)
    for s in (-1, 1): cyl("pupil", .8, .8, .16, (s * 3.1, 0, 0), mat("plain", "#22262e", rough=.1), pu, (90, 0, 0), .04); ball("shine", .22, (s * 3.1 - .25, -.1, .3), wh, pu, sub=2)
    m = moustache(g, "brush", "#5a341b", seed=8); m.location = (0, -4.3, 6.7); m.scale = (8.6, 5.5, 7.2); box("door", (3.4, .3, 3.8), (0, -4.05, 1.9), mat("planks", "#d5483f", "#e2645a", 1.5), g, bevel=.1); boxes("dbar", [((.14, .36, 3.8), (0, -4.1, 1.9))], wh, g, .03); words("BARBER", 1.5, (0, -4.65, 13.2), wh, g, depth=.08)
    for s in (-1, 1): cyl("pole", .42, .42, 3.4, (s * 3.2, -4.6, 2.5), mat("stripes", "#e2473f", "#ffffff", .8), g, bevel=.05); ball("knob", .5, (s * 3.2, -4.6, 4.5), mat("plain", "#4a7fd0"), g, sub=3)
    P_ = Prop.all; NOW["pupils"] = pu
    # life along the street
    pk = mat("plain", "#ffffff", rough=.6); boxes("fence", [((.5, .14, 2.0), (x * .9, 3.0, 1.0)) for x in range(-66, -28) if not -21 < x * .9 < -14] + [((9, .1, .22), (-31, 3.1, 1.4)), ((9, .1, .22), (-31, 3.1, .6))], pk, bevel=.06)
    for x in (-46, -26, -7, 9.5, 26.5, 49): bush_(x, 9.6, 1.0 + (x % 3) * .1, int(x))
    for i, x in enumerate((-47, -26.5, -8, 9.4, 26.2, 48)): tree((x, 7.5 + (i % 2) * 3, 0), 1.05 + .1 * (i % 3), [("#3f8f4a", "#7cc35a"), ("#4c9e58", "#97d66e")][i % 2], i)
    for i in range(14): tree((-90 + i * 13.5, 36 + (i * 7) % 9, 0), 1.7, ("#3f8f5a", "#74bd66"), 30 + i)
    for i in range(9): tree((-60 + i * 15, -38, 0), 1.5, ("#3f8f5a", "#74bd66"), 60 + i)
    for x, y, r_, z in ((-70, 95, 34, -14), (-10, 110, 44, -20), (55, 100, 38, -16)): ball("hill", r_, (x, y, z), mat("grass", "#5aa863", "#9ad774"), scale=(1.5, 1, .8), lumpy=.03, seed=int(r_))
    for h, x, y in (("hero", -17, 8.6), ("tyler", 1, 9.6), ("across1", -26, -19.6)): GLOW[h] = lamp((x, y, 6.4), "#ffbe72", 0, 2.2)      # a blazing house lights the snow in front of it
    for x in (-29, -9, 6.6, 22.5):
        rod((x, 1.6, 0), (x, 1.6, 2.4), .12, mat("wood", "#7a4a2c", "#9a6440")); boxes("mail", [((.9, 1.4, .9), (x, 1.6, 2.7))], mat("plain", "#4a7fd0"), None, .2); boxes("flag", [((.08, .5, .3), (x + .5, 1.4, 3.1))], mat("plain", "#e2473f"), None, .02)
    for x in (-30, -4, 28, 52): rod((x, -1.4, 0), (x, -1.4, 8.4), .14, mat("plain", "#39404f")); rod((x, -1.4, 8.4), (x, -3.0, 8.8), .1, mat("plain", "#39404f")); lm = mat("glow", "#ffe2a0", power=2.2, tag="lamps"); lm.name = "glow_lamps"; ball("bulb", .5, (x, -3.0, 8.5), lm, sub=3)
    boxes("porch", [((5, 2.4, .5), (-15, 10.8, .25)), ((3.6, 1.4, .25), (-15, 9.2, .12))], mat("planks", "#c8a27a", "#dcb991"), None, .06); boxes("path", [((3.0, 1.3, .1), (-15, 3 + i * 1.7, .03)) for i in range(4)], mat("cobble", "#a9a1b4", "#d3c3bd"), None, .05)
def bush_(x, y, s, seed=0):
    r = random.Random(seed)
    for i in range(5): ball("bush", r.uniform(.8, 1.2) * s, (x + (i - 2) * .9 * s, y + r.uniform(-.3, .3), .7 * s), mat("grass", "#3a8f45", "#7ccf5d"), lumpy=.12, seed=seed + i, sub=3)


# ---------------------------------------------------------------- the classroom: board at y +12, kids look at it, cubbies at y -12
def classroom():
    into("C"); o = ORIGIN["C"]; g = empty("class", o); wall = mat("plaster", "#8fd0c4"); wain = mat("planks", "#c98f5a", "#d9a56e", 1.2); wh = mat("plain", "#fffaf0", rough=.6)
    box("floor", (34, 28, .4), (0, 0, -.2), mat("planks", "#c98d52", "#dba76c", .8), g, bevel=0); boxes("walls", [((34, .4, 12), (0, 13, 6)), ((34, .4, 12), (0, -13, 6)), ((.4, 26, 12), (16.5, 0, 6)), ((.4, 26, 3.4), (-16.5, 0, 1.7)), ((.4, 26, 2.6), (-16.5, 0, 10.7)), ((.4, 2, 6), (-16.5, 12, 6.4)), ((.4, 2, 6), (-16.5, -12, 6.4)), ((.4, 1.6, 6), (-16.5, 0, 6.4))], wall, g, 0)
    boxes("wain", [((34, .3, 3), (0, 12.75, 1.5)), ((34, .3, 3), (0, -12.75, 1.5)), ((.3, 26, 3), (16.2, 0, 1.5)), ((.3, 26, 3), (-16.2, 0, 1.5))], wain, g, .04); boxes("trim", [((34, .4, .3), (0, 12.7, 3.1)), ((34, .4, .3), (0, -12.7, 3.1)), ((.4, 26, .3), (16.1, 0, 3.1)), ((.6, 26, .3), (-16.1, 0, 3.4))], wh, g, .05)
    boxes("ceiling", [((34, 28, .4), (0, 0, 12.3))], mat("plain", "#f3eee4"), g, 0); boxes("winbars", [((.3, .3, 6), (-16.4, y, 6.4)) for y in (-8, -4.4, 4.4, 8)] + [((.3, 20, .25), (-16.4, 0, 6.4))], wh, g, .04)
    box("board", (15, .3, 6), (0, 12.6, 6.4), mat("plaster", "#2f6f57"), g, bevel=.05); boxes("bframe", [((15.6, .5, .4), (0, 12.5, 9.5)), ((15.6, .8, .4), (0, 12.4, 3.3)), ((.4, .5, 6.4), (-7.7, 12.5, 6.4)), ((.4, .5, 6.4), (7.7, 12.5, 6.4))], mat("wood", "#8a5230", "#b5793f"), g, .06)
    for i, t in enumerate("ABCDEFGH"): box("card", (1.5, .1, 1.5), (-6.3 + i * 1.8, 12.7, 10.9), mat("plain", ["#ff8a80", "#ffd166", "#7ad3c0", "#9db4ff"][i % 4]), g, bevel=.04); words(t, 1.1, (-6.3 + i * 1.8, 12.6, 10.9), wh, g)
    boxes("cubby", [((16, 2.0, .25), (0, -11.6, z)) for z in (.4, 2.6, 4.8)] + [((.25, 2.0, 4.6), (x, -11.6, 2.6)) for x in range(-8, 9, 2)], mat("wood", "#c98f5a", "#e0ab74"), g, .05); r = random.Random(4)
    for i in range(14): x = -7 + (i % 8) * 2; boxes("stuff", [((1.2, 1.2, 1.1), (x, -11.4, 1.1 + (i // 8) * 2.2))], mat("plain", r.choice(["#e2473f", "#4a7fd0", "#f2c22e", "#7a5bd0", "#3aa0a8", "#ff8fb3"])), g, .18)
    for i in range(12):
        x, z = -10.5 + (i % 6) * 4.2, 6.6 + (i // 6) * 2.7; box("art", (2.4, .08, 2.0), (x, -12.7, z), mat("dots" if i % 3 == 0 else "stripes" if i % 3 == 1 else "plaid", r.choice(["#ff8a80", "#ffd166", "#7ad3c0", "#9db4ff", "#ffb3d1"]), "#ffffff", 1.2), g, bevel=.02)
    boxes("shelf", [((.9, 9, .25), (15.7, -5, z)) for z in (4.6, 7.0)], mat("wood", "#c98f5a", "#e0ab74"), g, .04)
    for i in range(26): boxes("book", [((.8, .28, 1.3 + (i * 7 % 5) * .1), (15.7, -9 + (i % 13) * .62, 5.4 + (i // 13) * 2.4))], mat("plain", ["#e2473f", "#4a7fd0", "#f2c22e", "#7a5bd0", "#3aa0a8", "#ff8fb3"][i * 5 % 6]), g, .03)
    ball("globe", .8, (15.4, 1.6, 4.4), mat("grass", "#3f8fd0", "#6fc36a"), g, sub=4); boxes("tdesk", [((6, 2.6, .3), (9.5, 9.4, 3.0)), ((5.4, .2, 2.4), (9.5, 8.4, 1.7)), ((.3, 2.2, 2.8), (6.8, 9.4, 1.5)), ((.3, 2.2, 2.8), (12.2, 9.4, 1.5))], mat("wood", "#8a5230", "#b5793f"), g, .06); ball("apple", .32, (8.0, 9.0, 3.5), mat("plain", "#e2473f", rough=.2), g, sub=3)
    tops, legs, seats = [], [], []
    for y in DESK_Y:
        for x in DESK_X: tops.append(((3.2, 2.0, .2), (x, y + 1.7, 2.35))); legs += [((.16, .16, 2.3), (x + a, y + 1.7 + b, 1.15)) for a in (-1.4, 1.4) for b in (-.8, .8)]; seats += [((1.7, 1.5, .18), (x, y - .1, 1.22)), ((1.7, .16, 1.5), (x, y - .85, 2.1))]; legs += [((.14, .14, 1.2), (x + a, y - .1 + b, .6)) for a in (-.7, .7) for b in (-.6, .6)]
    boxes("tops", tops, mat("wood", "#d9a56e", "#ecc48f"), g, .07); boxes("seats", seats, mat("plain", "#4a7fd0", rough=.4), g, .07); boxes("legs", legs, mat("plain", "#9aa2b0", rough=.3), g, .02)
    l = area(o + Vector((0, 0, 11.6)), (22, 18), "#fff4e2", 1500, (0, 0, 0)); area(o + Vector((-15.8, 0, 6.6)), (18, 6), "#dff1ff", 1100, (0, -90, 0)); area(o + Vector((0, 11, 9)), (16, 4), "#fff2dc", 420, (-60, 0, 0)); area(o + Vector((0, -11, 9)), (16, 4), "#fff2dc", 420, (60, 0, 0))
DESK_X, DESK_Y = (-7.6, -3.8, 0, 3.8, 7.6), (-7.4, -3.2, 1.0)
def area(loc, size, color, power, rot):
    l = bpy.data.lights.new("area", "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = rgb(color)[:3]; o = bpy.data.objects.new("area", l); bpy.context.collection.objects.link(o); o.location = loc; o.rotation_euler = [D(q) for q in rot]; return o


# ---------------------------------------------------------------- the house: kitchen, picture wall, stairs on the left, television on the right
def home():
    into("K"); o = ORIGIN["K"]; g = empty("home", o); wall = mat("stripes", "#ffe3a6", "#ffd98f", .0001); wall = mat("plaster", "#ffdf9e"); wh = mat("plain", "#fffaf0", rough=.5); cab = mat("planks", "#6fb7b0", "#7fc6bf", 1.1); top = mat("wood", "#b5793f", "#d9a56e")
    box("floor", (30, 22, .4), (0, 0, -.2), mat("planks", "#a8683c", "#c28652", .8), g, bevel=0); box("tiles", (14, 8, .1), (6, 6, .02), mat("checker", "#f6efe2", "#8fc7c0", 1.0), g, bevel=0); boxes("walls", [((16.9, .4, 12), (-6.55, 11, 6)), ((5, .4, 4.6), (4.4, 11, 2.3)), ((5, .4, 2.2), (4.4, 11, 10.9)), ((8.1, .4, 12), (10.95, 11, 6)), ((30, .4, 12), (0, -11, 6)), ((.4, 22, 12), (15, 0, 6)), ((.4, 22, 12), (-15, 0, 6))], wall, g, 0)
    boxes("ceiling", [((30.4, 22.4, .4), (0, 0, 12.3))], mat("plain", "#f7efe0"), g, 0); boxes("base", [((30, .3, .7), (0, 10.7, .35)), ((.3, 22, .7), (14.7, 0, .35)), ((.3, 22, .7), (-14.7, 0, .35)), ((30, .3, .7), (0, -10.7, .35)), ((30, .3, .3), (0, 10.75, 11.4))], wh, g, .05)
    boxes("winframe", [((5.6, .5, .4), (4.4, 10.8, 4.6)), ((5.6, .5, .4), (4.4, 10.8, 9.8)), ((.4, .5, 5.4), (1.8, 10.8, 7.2)), ((.4, .5, 5.4), (7.0, 10.8, 7.2)), ((.2, .4, 5), (4.4, 10.8, 7.2)), ((5, .4, .2), (4.4, 10.8, 7.2))], wh, g, .06)
    for s in (-1, 1): boxes("curtain", [((.36, .3, 5.4), (4.4 + s * (2.9 - i * .34), 10.35 + .08 * (i % 2), 7.3)) for i in range(4)], mat("dots", "#ff9a8a", "#ffffff", 1.4), g, .1)
    boxes("low", [((14.6, 2.6, 2.9), (7.4, 9.5, 1.55))], cab, g, .06); boxes("top", [((14.8, 2.9, .3), (7.4, 9.4, 3.15))], top, g, .06); boxes("doors", [((2.0, .12, 2.1), (1.3 + i * 2.3, 8.15, 1.6)) for i in range(6)], mat("planks", "#84cdc5", "#93d6cf", 1.1), g, .05)
    for i in range(6): ball("knob", .1, (2.0 + i * 2.3, 8.02, 2.2), mat("plain", "#e8bf4d", rough=.2), g, sub=2)
    boxes("sink", [((2.8, 1.7, .1), (4.4, 9.2, 3.32))], mat("plain", "#c9ced8", rough=.2), g, .03); rod((4.4, 10.2, 3.3), (4.4, 10.2, 4.5), .1, mat("plain", "#c9ced8", rough=.2), g); rod((4.4, 10.2, 4.5), (4.4, 9.4, 4.4), .1, mat("plain", "#c9ced8", rough=.2), g)
    boxes("upper", [((4.6, 1.6, 3.2), (11.2, 10.1, 8.4)), ((2.6, 1.6, 3.2), (-.2, 10.1, 8.4))], cab, g, .06); boxes("fridge", [((3.6, 2.8, 7.4), (12.4, 9.3, 3.7))], mat("plain", "#f2ede2", rough=.3), g, .25); boxes("fline", [((3.62, .1, .1), (12.4, 7.88, 4.9)), ((.16, .3, 1.4), (11.0, 7.8, 5.9)), ((.16, .3, 1.8), (11.0, 7.8, 3.4))], mat("plain", "#b9b4a8"), g, .03)
    for i, c in enumerate(["#e2473f", "#4a7fd0", "#f2c22e"]): boxes("mag", [((.7, .06, .9), (12.0 + (i % 2) * 1.1, 7.86, 6.4 - i * .8))], mat("dots", c, "#ffffff", 2), g, .02)
    # stairs up along the left wall, towards the back
    boxes("steps", [((5.0, 1.3, .75 * (i + 1)), (-12.2, -4.6 + i * 1.25, .375 * (i + 1))) for i in range(12)], wh, g, .05); boxes("tread", [((5.2, 1.45, .16), (-12.2, -4.65 + i * 1.25, .75 * (i + 1) + .06)) for i in range(12)], top, g, .05); boxes("runner", [((2.8, 1.48, .06), (-12.2, -4.66 + i * 1.25, .75 * (i + 1) + .17)) for i in range(12)], mat("stripes", "#c8443f", "#e8877f", 3), g, .02)
    for i in range(12): rod((-9.7, -4.6 + i * 1.25, .75 * (i + 1)), (-9.7, -4.6 + i * 1.25, .75 * (i + 1) + 2.6), .08, wh, g)
    rod((-9.7, -5.2, 3.0), (-9.7, 9.4, 11.7), .16, top, g)
    # rug, lamp, sofa
    cyl("rug", 4.6, 4.6, .1, (3.5, -4.5, .06), mat("stripes", "#d4574e", "#f4d8a8", .5), g, bevel=.03, seg=64); cyl("rug2", 3.4, 3.4, .12, (3.5, -4.5, .07), mat("knit", "#f4d8a8"), g, bevel=.03, seg=64); rod((12.8, 2.4, 0), (12.8, 2.4, 6), .1, mat("wood", "#7a4a2c", "#9a6440"), g); cyl("shade", 1.2, .7, 1.4, (12.8, 2.4, 6.4), mat("glow", "#ffdca0", power=1.6), g, bevel=.04)
    boxes("sofa", [((3, 8, 1.4), (-6.6, -6.4, 1.0)), ((1, 8, 3.2), (-8.0, -6.4, 1.9)), ((3, 1, 2.2), (-6.6, -10.0, 1.3)), ((3, 1, 2.2), (-6.6, -2.8, 1.3))], mat("knit", "#6a8fc8"), g, .25)
    rnd = random.Random(9)
    for i, (x, z, w, h) in enumerate(((-6.6, 9.4, 1.6, 1.3), (-1.4, 9.4, 1.4, 1.4))): boxes("fr", [((w + .3, .14, h + .3), (x, 10.7, z))], top, g, .05); boxes("pi", [((w, .06, h), (x, 10.6, z))], mat("dots", ["#7ad3c0", "#ffb3a0"][i], "#ffffff", 1.6), g, 0)
    into("K_day"); area(o + Vector((2, 0, 11.6)), (22, 16), "#fff0d8", 1500, (0, 0, 0)); area(o + Vector((4.4, 10.4, 7.2)), (4.6, 4.6), "#fff6e4", 700, (-90, 0, 0)); area(o + Vector((0, -10.5, 8)), (20, 4), "#ffe9d0", 500, (60, 0, 0))
    into("K_eve"); area(o + Vector((2, 0, 11.6)), (22, 16), "#ffd0a0", 760, (0, 0, 0)); a = lamp(o + Vector((12.8, 2.4, 6.0)), "#ffb45e", 1300, .7); lamp(o + Vector((-6, 6, 9)), "#ffc08a", 900, .8); area(o + Vector((0, -10.5, 8)), (20, 4), "#a9b4ff", 620, (60, 0, 0))
    into("K_dark"); area(o + Vector((2, 0, 11.6)), (22, 16), "#93a5f2", 620, (0, 0, 0)); area(o + Vector((4.4, 10.4, 7.2)), (4.6, 4.6), "#9fb4ff", 420, (-90, 0, 0)); area(o + Vector((0, -10.5, 8)), (20, 4), "#a3adff", 620, (60, 0, 0))
    into("K_tv"); area(o + Vector((9.0, -4.5, 3.4)), (3.4, 3.0), "#9fc7ff", 95, (0, 90, 0)); area(o + Vector((2, 0, 11.6)), (22, 16), "#8f9ce8", 420, (0, 0, 0)); lamp(o + Vector((-6, 8, 8)), "#ffb46e", 260, .8)


def basement():
    into("B"); o = ORIGIN["B"]; g = empty("base", o); w = mat("brick", "#7f8a96", "#959fab"); box("floor", (46, 46, .4), (0, 0, -.2), mat("plaster", "#9aa2ac"), g, bevel=0); boxes("walls", [((46, .4, 13), (0, 23, 6.5)), ((.4, 46, 13), (-23, 0, 6.5)), ((.4, 46, 13), (23, 0, 6.5))], w, g, 0); boxes("ceil", [((46, 46, .4), (0, 0, 13.2))], mat("plain", "#6f7883"), g, 0)
    met = mat("plain", "#b06a3f", rough=.3)
    for x in (-9, -4, 6): rod((x, 22.4, 0), (x, 22.4, 13), .3, met, g)
    rod((-23, 21.6, 10.6), (23, 21.6, 10.6), .3, met, g); boxes("sign", [((13, .3, 3.6), (0, 22.6, 8.2))], mat("plain", "#ffffff"), g, .08); boxes("red", [((1.0, .36, 2.8), (-5.0, 22.5, 8.2)), ((2.8, .36, 1.0), (-5.0, 22.5, 8.2))], mat("plain", "#e2473f"), g, .04); words("DADS", 2.5, (1.4, 22.35, 8.2), mat("plain", "#2a2c36"), g)
    for x in (-10, 0, 10):
        if x: cyl("shade", 1.2, .4, .7, (x, 6, 10.6), mat("plain", "#3f7a5f"), g, bevel=.04); ball("b", .35, (x, 6, 10.3), mat("glow", "#ffe6b0", power=6), g, sub=3)
        lamp(o + Vector((x, 5, 9.4)), "#ffdfa8", 2600, .6)
    area(o + Vector((0, -10, 12)), (30, 10), "#bcd0ff", 1900, (30, 0, 0))
def bathroom():
    """Small room with a real mirror on the back wall (y 6), door on the left side towards the camera."""
    into("W"); o = ORIGIN["W"]; g = empty("bath", o); wh = mat("plain", "#fffaf0", rough=.4); tile = mat("checker", "#dff1f4", "#bfe0e6", 1.6); box("floor", (14, 14, .4), (0, 0, -.2), mat("checker", "#f4efe4", "#7fb0ba", 1.0), g, bevel=0); boxes("w", [((14, .4, 12), (0, 6.6, 6)), ((.4, 14, 12), (6.6, 0, 6)), ((.4, 14, 12), (-6.6, 0, 6))], mat("plaster", "#a9d8dc"), g, 0)
    boxes("trim", [((14, .5, .5), (0, 6.3, 4.4)), ((14, .5, .4), (0, 6.3, .2))], wh, g, .06); boxes("low", [((14, .3, 4.2), (0, 6.35, 2.2))], mat("planks", "#f7f3ea", "#ffffff", 1.4), g, .03); boxes("ceil", [((14, 14, .4), (0, 0, 12.2))], wh, g, 0)
    box("mirror", (5.0, .1, 5.8), (0, 6.2, 7.0), mat("plain", "#eef6f8", rough=.02, metal=1), g, bevel=.02); boxes("hall", [((14, .4, 12), (0, -18, 6)), ((.4, 11, 12), (6.6, -12.6, 6)), ((.4, 11, 12), (-6.6, -12.6, 6))], mat("plaster", "#e8c79a"), g, 0); box("hfloor", (14, 11.2, .4), (0, -12.6, -.2), mat("planks", "#a8683c", "#c28652", .8), g, bevel=0); boxes("hceil", [((14, 11.4, .4), (0, -12.7, 12.2))], wh, g, 0); boxes("mf", [((5.6, .3, .34), (0, 6.2, 10.0)), ((5.6, .3, .34), (0, 6.2, 4.0)), ((.34, .3, 6.2), (-2.65, 6.2, 7.0)), ((.34, .3, 6.2), (2.65, 6.2, 7.0))], mat("wood", "#a8672f", "#d99a55"), g, .06)
    boxes("sink", [((4.4, 2.3, .5), (0, 5.2, 3.5))], wh, g, .16); cyl("bowl", 1.0, 1.0, .06, (0, 5.0, 3.76), mat("plain", "#cfe4ea", rough=.15), g, bevel=.02, seg=48); cyl("leg", .4, .6, 3.3, (0, 5.4, 1.65), wh, g); rod((0, 6.0, 3.7), (0, 6.0, 4.5), .1, mat("plain", "#c9ced8", rough=.2), g); rod((0, 6.0, 4.5), (0, 5.3, 4.4), .1, mat("plain", "#c9ced8", rough=.2), g)
    for i in range(5): ball("bulb", .28, (-2 + i, 6.0, 10.5), mat("glow", "#fff1cf", power=4), g, sub=3)
    cyl("cup", .28, .24, .6, (1.7, 5.4, 4.05), mat("plain", "#ff9a5a"), g, bevel=.03, seg=24); [rod((1.7 + .1 * i, 5.4, 4.0), (1.7 + .24 * i, 5.4, 5.0), .05, mat("plain", c), g) for i, c in ((-1, "#4a7fd0"), (0, "#e2473f"), (1, "#3fa85a"))]; boxes("towel", [((1.8, .2, 2.6), (4.6, 6.2, 6.6))], mat("stripes", "#ff8fc0", "#ffffff", 1.2), g, .08); boxes("mat", [((3.4, 2.2, .12), (0, 2.6, .06))], mat("knit", "#ff9a8a"), g, .05)
    boxes("door", [((.5, .6, 10), (-3.4, -6.2, 5)), ((.5, .6, 10), (2.4, -6.2, 5)), ((6.3, .6, .5), (-.5, -6.2, 10))], wh, g, .08)
    area(o + Vector((0, -12, 11.6)), (6, 5), "#ffc88a", 210, (0, 0, 0)); area(o + Vector((0, 0, 11.6)), (9, 9), "#fff0d6", 620, (0, 0, 0)); area(o + Vector((0, 5.6, 10.6)), (5, .6), "#fff0d0", 260, (-55, 0, 0))
def beach():
    into("E"); o = ORIGIN["E"]; g = empty("beach", o); box("sand", (160, 50, .4), (0, -5, -.2), mat("grass", "#efcf94", "#f8e2b4"), g, bevel=0); w = box("sea", (240, 120, .3), (0, 78, -.35), mat("plain", "#2fa9d6", rough=.12), g, bevel=0); box("wet", (160, 3, .1), (0, 19, .03), mat("plain", "#d9b67a", rough=.25), g, bevel=0)
    for i in range(4): boxes("foam", [((150, .8, .12), (0, 21 + i * 5.5, -.12))], mat("frosting", "#ffffff"), g, .06)
    for i, x in enumerate((-19, 13, 26)): rod((x, 10 + i, 0), (x + .8, 10 + i, 7.6), .14, mat("plain", "#ffffff"), g); cyl("par", 3.6, .1, 1.5, (x + .8, 10 + i, 7.6), mat("stripes", ["#e2473f", "#f2b632", "#3fa85a"][i], "#ffffff", 1.2), g, (0, 6, 0), .04, 16)
    for x, h in ((-32, 13), (34, 11)): rod((x, 14, 0), (x + 2, 14, h), .5, mat("wood", "#8a6a44", "#b08f60"), g); [ball("pl", 1.0, (x + 2 + 3.0 * math.cos(a), 14 + 2.0 * math.sin(a), h - .7), mat("grass", "#3f9a4a", "#7bd05c"), g, (3.2 * abs(math.cos(a)) + .7, 2.4 * abs(math.sin(a)) + .6, .3), sub=3) for a in [k * math.pi / 3.5 for k in range(7)]]
def theater():
    """School stage: boards from y 0 to 14 (1.6 high), curtain at y 14, seats from y -4 down to -26, a big window in the back wall (y -30)."""
    into("T"); o = ORIGIN["T"]; g = empty("theater", o); red = mat("puffer", "#a8242c", k=.0001); wd = mat("planks", "#a8683c", "#c28652", .8); gold = mat("plain", "#e0ac3f", rough=.3); wall = mat("plaster", "#5a3f5f")
    box("floor", (46, 46, .4), (0, -10, -.2), mat("planks", "#6b4630", "#80553a", .8), g, bevel=0); boxes("boards", [((34, 15, 1.6), (0, 7.5, .8))], wd, g, .06); boxes("lip", [((34.4, .5, .5), (0, -.1, 1.5))], gold, g, .1); boxes("walls", [((46, .5, 18), (0, 15.4, 9)), ((.5, 46, 18), (-23, -8, 9)), ((.5, 46, 18), (23, -8, 9)), ((15, .5, 18), (-15.5, -31, 9)), ((15, .5, 18), (15.5, -31, 9)), ((16, .5, 3.0), (0, -31, 1.5)), ((16, .5, 7), (0, -31, 14.5))], wall, g, 0); boxes("ceil", [((46, 47, .5), (0, -8, 18))], mat("plain", "#3a2a40"), g, 0)
    cur = mat("knit", "#b8242e", k=.25)
    for i in range(34): cyl("fold", .62, .62, 14, (-16.5 + i, 14.2 + .25 * (i % 2), 8.6), cur, g, bevel=0, seg=14)
    for s in (-1, 1):
        for i in range(5): cyl("side", .7, .7, 14, (s * (13.4 + i * 1.05), 1.2 + .3 * (i % 2), 8.6), cur, g, bevel=0, seg=14)
    boxes("val", [((36, 1.0, 3.0), (0, .8, 15.6))], cur, g, .3); boxes("fr", [((36, .4, .4), (0, .3, 14.0))], gold, g, .1); boxes("wf", [((16.6, .8, .5), (0, -30.8, 3.1)), ((16.6, .8, .5), (0, -30.8, 11.0)), ((.5, .8, 8), (-8, -30.8, 7)), ((.5, .8, 8), (8, -30.8, 7)), ((.3, .6, 8), (0, -30.8, 7))], wd, g, .06)
    seats = [((1.9, 1.7, .4), (x * 2.3, y, 1.2)) for y in SEATS_Y for x in SEATS_X] + [((1.9, .4, 2.0), (x * 2.3, y - .8, 2.2)) for y in SEATS_Y for x in SEATS_X]; boxes("seats", seats, mat("knit", "#8f2f4f"), g, .14)
    into("T_house"); area(o + Vector((0, -12, 17)), (30, 24), "#a59bdc", 3600, (0, 0, 0)); area(o + Vector((0, -3, 13)), (24, 3), "#9a98e0", 1500, (42, 0, 0))
SEATS_X, SEATS_Y = (-6, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6), (-5.5, -9.5, -13.5, -17.5)
# ---------------------------------------------------------------- light and sky per shot
def skies():
    s = bpy.context.scene; NOW["worlds"] = {}
    for n, k, c in (("day", 1.0, .5), ("sunset", .85, .55), ("night", 1.35, .4), ("storm", .8, .8)): sky(n, k, c); NOW["worlds"][n] = s.world
    into("L_day"); sun((46, 0, -34), "#fff0d2", 4.0); sun((60, 0, 160), "#bcdcff", 1.0, 8); into("L_sunset"); sun((66, 0, -58), "#ffb877", 4.4, 3); sun((58, 0, 130), "#b48cff", 1.5, 8); into("L_night"); sun((50, 0, -30), "#a9bcff", 3.0, 4);  into("L_storm"); sun((40, 0, -30), "#c3cdf0", 1.5, 14)
def scene(place, light="day", mood_=None):
    """scene("S", "sunset") or scene("K", "day" / "eve" / "tv")."""
    NOW["o"] = ORIGIN[place]; NOW["set"] = place; c = bpy.data.collections; want = {place}
    want |= {f"L_{light}"} if place in "SE" else ({f"K_{light}"} if place == "K" else set()); w = light if place in "SE" else ("day" if light == "day" else "night")
    if place == "C" and light == "day": want |= {"L_day"}
    if place == "T": want |= {"T_house"}; w = "night"
    for n in ("T", "T_house", "E", "W", "S", "C", "K", "B", "K_day", "K_eve", "K_tv", "K_dark", "L_day", "L_sunset", "L_night", "L_storm"):
        # Read the live value: e67.hidewall() can override these between shots.
        collection = c.get(n)
        hidden = n not in want
        if collection is not None and (not _FAST_STAGE or collection.hide_render != hidden):
            collection.hide_render = hidden
    target = NOW["worlds"][w]
    if not _FAST_STAGE or bpy.context.scene.world != target:
        bpy.context.scene.world = target
CAM = {}; ENERGY = float(os.environ.get("BW_ENERGY", 1.2))
def cam(loc, look, lens=35, roll=0, focus=None, f=2.2, shake=1.0, T=0, energy=1.0):
    """Camera in the numbers of the place. shake = hand-held drift; big values for a hit."""
    if not CAM: into("props"); CAM["o"] = camera((0, 0, 0), (0, 1, 0), 35)
    # the living camera: every shot travels towards its subject, swings around it a little, and is held by hand (Dec 26: the still version measured 6, hits have 17)
    if "townsign" in Prop.all and getattr(Prop.all["townsign"], "used", False): energy = .15      # the town sign must stay readable
    o = CAM["o"]; u = NOW.get("u", .5); e = ENERGY * energy; v = Vector(loc) - Vector(look); sw = D(e * 6.5 * (u - .5) * (-1 if NOW.get("i", 0) % 2 else 1)); c_, s_ = math.cos(sw), math.sin(sw); v = Vector((v.x * c_ - v.y * s_, v.x * s_ + v.y * c_, v.z)) * (1 - .11 * e * ease(u, "out")); loc = Vector(look) + v; lens = lens * (1 + e * (-.05 + .11 * u)); roll += e * .9 * math.sin(T * 1.9 + 2)
    a = (.035 + .05 * e) * shake * min(1.6, v.length / 9); j = Vector((math.sin(T * 2.7) + .6 * math.sin(T * 6.3) + .3 * math.sin(T * 11.7), 0, math.sin(T * 2.2 + 1) + .6 * math.sin(T * 7.1) + .3 * math.sin(T * 12.9))) * a
    p = NOW["o"] + Vector(loc) + j; l = NOW["o"] + Vector(look) + j * .4; o.location = p; q = (l - p).to_track_quat("-Z", "Y"); o.rotation_euler = q.to_euler(); o.rotation_euler.rotate_axis("Z", D(roll)); o.data.lens = lens
    o.data.dof.use_dof = focus is not None
    if focus is not None: o.data.dof.focus_distance = focus; o.data.dof.aperture_fstop = f
def front(who, dist=4.4, side=0, up=4.7, look=4.55, lens=58, T=0, **k):
    """Camera in front of somebody's face. up / look in that person's own size."""
    y = D(who.yaw); f = Vector((math.sin(y), -math.cos(y), 0)); r = Vector((math.cos(y), math.sin(y), 0)); L = who.xyz + Vector((0, 0, look * who.k)); C_ = who.xyz + f * dist + r * side + Vector((0, 0, up * who.k)); k.setdefault("focus", (C_ - L).length - .5); cam(C_, L, lens, T=T, **k)
HOUSES = ["lamps", "hero", "tyler", "left", "green", "pink", "orange"] + [f"across{i}" for i in range(6)]
def lights(default=1.0, **k):
    """lights(0, hero=1.6): everything dark, his house blazing."""
    if _FAST_STAGE:
        kit.powers({h: k.get(h, default) for h in HOUSES})
    for h in HOUSES:
        if not _FAST_STAGE: power(h, k.get(h, default))
        if h in GLOW:
            value = max(0, k.get(h, default) - 1.1) * 5200
            if not _FAST_STAGE or GLOW[h].data.energy != kit._float32(value).value:
                GLOW[h].data.energy = value
    NOW["lights"] = True
GLOW = {}
def snow(k=1.0): season(k); NOW["snow"] = True
def tvset(on=True):
    power("tv", .42 if on else 0, "#9fc7ff"); l = P("tv").lamps; l[0].data.energy, l[1].data.energy = (34, 20) if on else (0, 0); NOW["tvoff"] = not on
def clear():
    NOW["zn"] = 0
    for a in Actor.all.values():
        if getattr(a, "lying", False): a.lying = False; [setattr(a.p[k][0], "scale", (1, 1, 1)) for k in ("ra", "la")]; [setattr(a.p[k], "scale", (1, 1, 1)) for k in ("rl", "ll")]
    if NOW.get("lights"): lights(); NOW["lights"] = False
    if NOW.get("snow"): season(0); NOW["snow"] = False
    if NOW.get("tvoff"): tvset(True)
    for a in Actor.all.values():
        # at() sets on. pose() and wear() may also run without at(), even in cast().
        # Keep the first reset and all lying/season/lighting cleanup above unconditional.
        if _FAST_STAGE and not getattr(a, "on", False) and not getattr(a, "_needs_reset", True):
            continue
        a.p["root"].location = AWAY; a.pose(); a.wear(); a.on = False
        a._needs_reset = False
    for p in Prop.all.values():
        if getattr(p, "used", False): p.link = None; p.g.location = AWAY; p.used = False


# ---------------------------------------------------------------- the clock: every shot hangs on a spoken word
class Clock:
    def __init__(s, ep):
        v = f"{where.folder(ep)}/assets/voice/{ep}.json"; s.real = os.path.exists(v)
        if s.real: cues = json.load(open(v, encoding="utf8"))["cues"]
        else:
            cues, t = [], 0.0
            for i, x in enumerate(l.strip() for l in open(f"{where.folder(ep)}/spoken/{ep}.txt", encoding="utf8") if l.strip()):
                d = .075 + .034 * len(x) - .014 * len(x.split()) + .247 * sum(x.count(p) for p in ".,?!"); cues.append(dict(n=i + 1, start=t, end=t + d, text=x)); t += d + .12
        s.cues = cues; s.end = cues[-1]["end"] + .5; s.w = {}
        for c in cues:
            if c.get("words"): s.w[c["n"]] = [(re.sub(r"[^a-z0-9']", "", w["w"].lower()), w["start"], w["end"]) for w in c["words"]]; continue
            ws = c["text"].split(); wt = [len(w) + 1.5 + (4 if w[-1] in ".?!\"" else 2 if w[-1] == "," else 0) for w in ws]; k = (c["end"] - c["start"]) / sum(wt); t = c["start"]; s.w[c["n"]] = []
            for w, q in zip(ws, wt): s.w[c["n"]].append((re.sub(r"[^a-z0-9']", "", w.lower()), t, t + q * k)); t += q * k
    def line(s, n): return s.cues[n - 1]["start"]
    def stop(s, n): return s.cues[n - 1]["end"]
    def at(s, n, word=None, k=1, end=False):
        """Second in which the k-th `word` of line n starts."""
        if word is None: return s.line(n)
        hits = [w for w in s.w[n] if w[0] == word.lower()]; assert len(hits) >= k, f"line {n} has no word '{word}': {[w[0] for w in s.w[n]]}"; return hits[k - 1][2 if end else 1]
    def talk(s, T, n, a, b, ka=1, kb=1): return s.at(n, a, ka) <= T <= s.at(n, b, kb, True)
def keep_colours():
    """One tiny object far below the ground that wears every colour, all the time. Cycles forgets a colour nobody wears for a moment (someone is hidden, a blink)
    and with kept data it sometimes came back black: Dec 28, 2026, 18 % of the pictures of story 68. Call it once after everything is built, before the first picture."""
    old = bpy.data.objects.get("colours")
    if old: m_ = old.data; bpy.data.objects.remove(old); bpy.data.meshes.remove(m_)
    M = [m for m in bpy.data.materials if m.node_tree and (m.users or m.name in NOW.get("kept", ()))]; NOW["kept"] = {m.name for m in M}; me = bpy.data.meshes.new("colours"); V = []; F = []
    for i in range(len(M)): x = i * .01; V += [(x, 0, 0), (x + .004, 0, 0), (x, .004, 0)]; F.append((3 * i, 3 * i + 1, 3 * i + 2))
    me.from_pydata(V, [], F); [me.materials.append(m) for m in M]; me.polygons.foreach_set("material_index", list(range(len(M)))); me.update()
    o = bpy.data.objects.new("colours", me); o.location = (0, 0, -900); bpy.context.scene.collection.objects.link(o); print(f"COLOURS kept: {len(M)}, pictures {len(bpy.data.images)}", flush=True); return o
SMALL = {"flake", "zz", "drop", "line", "rdrop", "rd", "spark", "hum", "mus", "ring", "gl", "chip"}      # many of the same: the first one counts
def fresh_memory(i):
    """At every cut and whenever somebody new appears the renderer starts from scratch. With kept data it sometimes missed a colour of a newcomer and drew it black until the next cut."""
    if NOW.pop("newface", False): keep_colours(); NOW["fresh"] = True          # Dec 28: faces that came later were missing on the list, went black after a blink
    if NOW.pop("fresh", False) or NOW.get("cut") != i: NOW["cut"] = i; r = bpy.context.scene.render; r.use_persistent_data = False; r.use_persistent_data = True; return True
    return False
SHOTS = []
def shot(n, word=None, k=1, off=0.0):
    def deco(fn): SHOTS.append((n, word, k, off, fn)); return fn
    return deco
def table(clock):
    t = sorted(((max(0, clock.at(n, w, k) + off) if (n, w) != (1, None) else 0.0), fn) for n, w, k, off, fn in SHOTS) if False else [((0.0 if (n, w) == (1, None) else clock.at(n, w, k) + off), fn) for n, w, k, off, fn in SHOTS]
    assert all(a[0] < b[0] for a, b in zip(t, t[1:])), [(round(a[0], 2), a[1].__name__) for a, b in zip(t, t[1:]) if a[0] >= b[0]]; return t
    if NOW.get("sunmoved"):                             # the sun and the clouds go back to their places
        o = bpy.data.collections["L_day"].objects[0]; o.rotation_euler = (D(46), 0, D(-34)); NOW["sunmoved"] = False
        for n in NOW["worlds"]["day"].node_tree.nodes:
            if n.type == "MAPPING": n.inputs["Location"].default_value[0] = 0
def settle():
    L = [p for p in Prop.all.values() if p.link]
    if L: bpy.context.view_layer.update(); [p.settle() for p in L]
def show():
    """Only what is in the shot is handed to the renderer."""
    c = bpy.context.scene.camera                          # a flake or raindrop right in front of the camera would be as big as a face
    for n, x in Prop.all.items():
        if n.startswith(("flake", "rdrop")) and getattr(x, "used", False) and c and (x.g.location - c.location).length < 4.5: x.used = False
    for x in list(Actor.all.values()) + list(Prop.all.values()):
        on = getattr(x, "on", False) if isinstance(x, Actor) else getattr(x, "used", False)
        if on == getattr(x, "was", None): continue
        r = x.p["root"] if isinstance(x, Actor) else x.g
        if not hasattr(x, "bits"): x.bits = [o for o in r.children_recursive if o.type in ("MESH", "LIGHT")] + ([r] if r.type == "MESH" else [])
        for o in x.bits:
            if not _FAST_STAGE or o.hide_render != (not on):
                o.hide_render = not on
        # Revealing all meshes also reveals inactive moustaches. Restore the selected
        # one only on entry. On continuing frames clear() and the shot already did it.
        if _FAST_STAGE and on and isinstance(x, Actor) and x.st:
            x.wear(*x.worn)
        if on:                                            # somebody new in this shot: play.py film empties the renderer's memory (see fresh_memory). Not again for every snowflake that comes back
            if NOW.get("seen_i") != NOW.get("i"): NOW["seen_i"], NOW["seen"] = NOW.get("i"), set()
            nm = x.name.rstrip("0123456789"); nm = nm if nm in SMALL else x.name
            if nm not in NOW["seen"]: NOW["seen"].add(nm); NOW["fresh"] = True
        x.was = on
    if _FAST_STAGE: return
    for a in Actor.all.values():
        if getattr(a, "on", False): a.wear(*a.worn)
def draw(clock, tab, T):
    i = max(k for k, (t0, _) in enumerate(tab) if t0 <= T + 1e-6); t0, fn = tab[i]; t1 = tab[i + 1][0] if i + 1 < len(tab) else clock.end; NOW["u"], NOW["i"] = (T - t0) / (t1 - t0), i; clear(); fn(T - t0, t1 - t0, T); settle(); show(); return fn.__name__
