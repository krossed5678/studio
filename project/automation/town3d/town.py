"""The people of Town and the things they use, shared by all episodes. people("hero", "mom", ...) builds only who is needed."""
from stage import *
HIPS = dict(ra=(-20, 30), la=(-20, 30)); SIT = dict(rl=88, ll=88, ra=(48, 2), la=(48, 2))
SITF = dict(rl=38, ll=38, ra=(48, 2), la=(48, 2))      # on a chair seen from the front: legs hang down. Stand the body on the seat (z = seat height - 2 x size), near its front edge
def pop(t, t0, big=1.0, d=.28): return 0 if t < t0 else key(t - t0, (0, .05), (d, big, "back"))
def alive(T, i=0): return dict(hop=.07 * abs(math.sin(T * 3.4 + i)), nod=4 * math.sin(T * 2.9 + i), tilt=4 * math.sin(T * 2.1 + i * 2), roll=1.8 * math.sin(T * 1.7 + i))
def walk(dist, k=.62): return run_pose(dist * 1.35, k)
def shiver(T, k=1): return dict(roll=1.6 * k * math.sin(T * 47), tilt=2 * k * math.sin(T * 53))
BR = "#7a4420"; PJ = ("stripes", "#6f8fd0", "#eef3ff", 1.3)
WHO = {  # palette, scale, look
    "hero": ("hero", .86, dict(haircolor=BR, hairstyle="swoop", shirt=("knit", "#f2741a"), extras=("hood", "badge"), seed=11)),
    "hero_w": ("hero", .86, dict(haircolor=BR, hairstyle="swoop", shirt=("puffer", "#f2741a"), extras=(("beanie", "#f2741a", "#ffffff"), ("scarf", "#2f7f6f", "#fff3df"), "badge"), seed=11)),
    "sister": ("sister", .62, dict(hairstyle="long", haircolor="#8a4f28", shirt=("dots", "#ff7fae", "#ffffff"), extras=(("skirt", "dots", "#ff7fae", "#ffffff"),), pants="#7a6ff0", seed=13)),
    "sister_w": ("sister", .62, dict(hairstyle="long", haircolor="#8a4f28", shirt=("puffer", "#ff7fae"), extras=(("beanie", "#ff7fae", "#ffffff"), ("scarf", "#7a6ff0", "#ffffff")), pants="#7a6ff0", seed=13)),
    "mom": ("mom", 1.06, dict(hairstyle="long", haircolor="#6b3d1f", shirt=("knit", "#4f9f8a"), pants="#3f5478", seed=14)),
    "mom_w": ("mom", 1.06, dict(hairstyle="long", haircolor="#6b3d1f", shirt=("puffer", "#4f9f8a"), extras=(("beanie", "#e9d8b8", "#4f9f8a"), ("scarf", "#e9d8b8", "#c96f4a")), pants="#3f5478", seed=14)),
    "dad": ("dad", 1.14, dict(hairstyle="swoop", haircolor="#5a341b", shirt=("plaid", "#c8443f", "#f3e6d8"), pants="#3f5478", seed=15)),
    "dad_w": ("dad", 1.14, dict(hairstyle="swoop", haircolor="#5a341b", shirt=("puffer", "#c8443f"), extras=(("cap", "#3f5478"),), pants="#3f5478", seed=15)),
    "tyler": ("black", .86, dict(skin="#8d5a3a", hairstyle="spiky", haircolor="#1f1b1b", shirt=("stripes", "#2f6fd0", "#ffffff"), pants="#3b3f4a", seed=5)),
    "tylerdad": ("black", 1.14, dict(skin="#8d5a3a", hairstyle="thin", haircolor="#1f1b1b", shirt=("plaid", "#c8443f", "#3a2a2a"), pants="#6b5136", seed=6)),
    "park": ("blackl", 1.04, dict(skin="#eab98f", hairstyle="bun", haircolor="#1f1b1b", shirt=("knit", "#b79be6"), shoes="#6b4226", extras=("glasses", ("skirt", "plaid", "#5b3a86", "#c9a5ea")), seed=8)),
    "miller": ("white", 1.08, dict(hairstyle="thin", haircolor="#ededf2", shirt=("plaid", "#7aa6c9", "#f3f7fb"), pants="#b59a6a", seed=9)),
    "alder": ("whitel", .94, dict(hairstyle="bun", haircolor="#e6e6ee", shirt=("knit", "#e58aa5"), extras=("glasses", ("skirt", "dots", "#7a6ff0", "#ffffff")), seed=10)),
    "barber": ("red", 1.12, dict(skin="#f6cda8", hairstyle="spiky", haircolor="#c9501f", shirt=("stripes", "#ffffff", "#d5483f", 1.6), pants="#3b3f4a", seed=16)),
    "mayor": ("white", 1.16, dict(hairstyle="thin", haircolor="#dcdce4", shirt=("plain", "#2c3350"), extras=("tophat", ("sash", "#d5483f")), pants="#2a2c36", seed=17)),
    "mayor_n": ("white", 1.16, dict(hairstyle="thin", haircolor="#dcdce4", shirt=PJ, extras=(("nightcap", "#d5483f"),), pants="#8fa8e0", seed=17)),
    "mailman": ("blond", 1.1, dict(hairstyle="swoop", haircolor="#e6b34a", shirt=("denim", "#3f63a8"), extras=(("cap", "#3f63a8"),), pants="#2f4a7f", seed=18)),
    "coach": ("black", 1.18, dict(skin="#6f4329", hairstyle=None, shirt=("knit", "#e2b13a"), pants="#2f3f6f", seed=19)),
    "uncle": ("hero", .98, dict(hairstyle="swoop", haircolor="#a3683a", shirt=("knit", "#9fc7a8"), pants="#6b5a4a", seed=21)),
    "bigbro": ("hero", 1.04, dict(hairstyle="swoop", haircolor="#5f3318", shirt=("knit", "#3f7fb8"), extras=("hood",), pants="#33384a", seed=23)),
    "granny": ("whitel", 1.0, dict(hairstyle="bun", haircolor="#cfcfd8", shirt=("dots", "#8f7fd0", "#ffffff"), extras=(("skirt", "plaid", "#5b4a86", "#c9b8ea"),), seed=24))}
for i, (pal, sk, hs, hc, sh) in enumerate([("dad", "#e0a878", "swoop", "#3b2418", ("plaid", "#3f7a4f", "#e9f7e4")), ("blond", "#f2c39b", "spiky", "#e6b34a", ("stripes", "#7a5bd0", "#f3e9ff")), ("red", "#f6cda8", "thin", "#b8461c", ("knit", "#2f9c95")), ("black", "#a8683f", "spiky", "#1b1818", ("dots", "#e2473f", "#ffffff")), ("white", "#f6d7bd", "swoop", "#cfcfd8", ("knit", "#8d6b4a")), ("hero", "#f2c39b", "thin", "#7a4420", ("plaid", "#d0588f", "#ffe3ef")), ("black", "#8d5a3a", "swoop", "#23201f", ("stripes", "#f2b632", "#fff7e0")), ("blond", "#f2c39b", "swoop", "#d99a2e", ("knit", "#5b8fd6"))]):
    WHO[f"dad{i}"] = (pal, 1.1 + .02 * (i % 4), dict(skin=sk, hairstyle=hs, haircolor=hc, shirt=sh, pants=["#2f4f86", "#4a4a55", "#6b5136"][i % 3], seed=30 + i))
def people(*names):
    for n in names: pal, sc, look = WHO[n]; Actor(n, pal, sc, **look)
def lie(who, x, y, z=0, yaw=0, T=0, breath=0, arms=False):
    """On the back, feet at (x, y), head towards +Y (before yaw)."""
    a = A(who); a.at(x, y, z + .5 * a.scale, yaw); a.p["root"].rotation_euler = (D(-90), 0, D(yaw)); a.pose(nod=-6 + 3 * breath)
    for k in ("ra", "la"): a.p[k][0].scale = (1,) * 3 if arms else (.001,) * 3
    for k in ("rl", "ll"): a.p[k].scale = (.001,) * 3
    a.lying = True; return a


# ---------------------------------------------------------------- more props
def more():
    into("props"); g = empty("townsign"); wd = mat("wood", "#8a5230", "#c0824a"); boxes("t", [((8.6, .3, 2.6), (0, 0, 0))], wd, g, .12); boxes("e", [((8.0, .34, 2.1), (0, -.02, 0))], mat("plain", "#2f7f6f"), g, .08); words("TOWN TALES", .86, (0, -.24, .36), mat("plain", "#fff6e0"), g); words("Follow for tomorrow's rule", .56, (0, -.24, -.5), mat("plain", "#ffd166"), g); Prop("townsign", g)
    met = mat("plain", "#c9ced8", rough=.25); dark = mat("plain", "#2a2c36", rough=.5); red = mat("plain", "#e2473f", rough=.4); wh = mat("plain", "#fbf7ef", rough=.5); yel = mat("plain", "#f2c22e", rough=.4)
    for i, c in enumerate(["#e2473f", "#3f7fb8", "#f2b632", "#3fa85a", "#7a5bd0", "#e2743f", "#2f9c95", "#d0588f", "#5b8fd6", "#8d6b4a", "#c8443f", "#4f9f8a", "#b79be6", "#ff8fc0"]):
        g = empty(f"bag{i}"); boxes("b", [((3.05, 4.6, 1.35), (0, 2.1, .68))], mat("puffer" if i % 2 else "plaid", c, "#fff3df"), g, .42); boxes("fold", [((3.12, .7, 1.42), (0, 4.15, .72))], mat("knit", "#fff3df"), g, .3); boxes("p", [((2.3, 1.5, .5), (0, 5.3, .25))], wh, g, .22); Prop(f"bag{i}", g)
    for i in range(30): Prop(f"zz{i}", words("Z", 1.0, AWAY, mat("glow", "#dfe9ff", power=1.5), rot=(0, 0, 0), depth=.12))
    for i in range(110): Prop(f"flake{i}", ball("fl", .045 + .028 * (i % 3), AWAY, mat("glow", "#ffffff", power=.9), sub=2))
    # truck, length along X, drives towards +X
    g = empty("truck"); boxes("cab", [((3.6, 4.6, 4.4), (6.0, 0, 3.4)), ((2.0, 4.4, 2.2), (8.6, 0, 2.3))], red, g, .3); boxes("glass", [((.2, 3.8, 1.5), (7.82, 0, 4.6)), ((1.8, 4.7, 1.3), (6.5, 0, 4.6))], mat("plain", "#22344c", rough=.06), g, .06); boxes("trailer", [((11.5, 5.0, 6.2), (-2.4, 0, 4.4))], mat("planks", "#f3ede0", "#fffaf0", .8), g, .15); boxes("strip", [((11.6, 5.06, .7), (-2.4, 0, 2.2))], red, g, .05); boxes("frame", [((17, 2.4, .5), (.4, 0, 1.2))], dark, g, .05); words("TOWN FREIGHT", 1.0, (-2.4, -2.56, 5.0), red, g)
    for x in (-6.4, -4.4, 5.6, 8.2):
        for s in (-1, 1): cyl("w", 1.0, 1.0, .8, (x, s * 2.0, 1.0), dark, g, (90, 0, 0), .14); cyl("h", .5, .5, .9, (x, s * 2.0, 1.0), met, g, (90, 0, 0), .06)
    for s in (-1, 1): ball("l", .4, (9.62, s * 1.5, 2.2), mat("glow", "#fff3c4", power=3), g, (.4, 1, 1), sub=3); rod((4.6, s * 1.9, 5.4), (4.6, s * 1.9, 7.4), .18, met, g)
    Prop("truck", g)
    g = empty("closed"); boxes("b", [((8, .3, 1.5), (0, 0, 3.6)), ((8, .3, 1.5), (0, 0, 1.5))], mat("plain", "#ffffff"), g, .06); boxes("s", [((.9, .34, 1.5), (-3.2 + i * 1.6, 0, 1.5)) for i in range(5)], red, g, .03); words("ROAD CLOSED", 1.05, (0, -.2, 3.6), red, g)
    for s in (-1, 1): rod((s * 3.2, 0, 0), (s * 3.2, 0, 4.4), .16, wd, g); ball("bl", .35, (s * 3.2, 0, 4.7), mat("glow", "#ffb03a", power=5), g, sub=3)
    Prop("closed", g)
    g = empty("mountain"); r = random.Random(3)
    for i in range(7): ball("m", 9 + r.uniform(-2, 3), ((i - 3) * 9, r.uniform(-3, 3), r.uniform(-2, 1)), mat("cobble", "#7f86a0", "#a6aec4", .3), g, (1, .8, 1.7 + r.uniform(-.3, .5)), .10, i)
    Prop("mountain", g)
    # house things
    g = empty("phone"); boxes("p", [((.5, .12, 1.0), (0, 0, 0))], dark, g, .08); boxes("s", [((.42, .02, .84), (0, -.07, 0))], mat("glow", "#bfe0ff", power=2), g, 0); Prop("phone", g)
    g = empty("candle"); cyl("c", .2, .22, .9, (0, 0, .45), wh, g, bevel=.05, seg=20); cyl("d", .5, .5, .1, (0, 0, .03), mat("plain", "#d9a441", rough=.25), g, bevel=.03); ball("f", .13, (0, 0, 1.1), mat("glow", "#ff9a2e", power=5), g, (.8, .8, 1.8), sub=3); l = lamp((0, -.2, 1.5), "#ffa64e", 170, .25); l.parent = g; Prop("candle", g)
    g = empty("toaster"); boxes("t", [((1.9, 1.1, 1.3), (0, 0, .7))], met, g, .28); boxes("sl", [((1.3, .16, .05), (0, y, 1.36)) for y in (-.22, .22)], dark, g, .01); boxes("k", [((.12, .3, .3), (1.0, 0, .9))], red, g, .05); Prop("toaster", g)
    for i in range(2): Prop(f"toast{i}", boxes("toast", [((1.0, .18, 1.0), (0, 0, 0))], mat("wood", "#c98a45", "#e3ad62"), None, .12))
    g = empty("bear"); fu = mat("hair", "#6b452c"); ball("body", 3.2, (0, 0, 2.2), fu, g, (1.35, 1, .8), .04, 3); hd = empty("bearhead", (-4.0, -.6, 1.7), parent=g); ball("h", 1.6, (0, 0, 0), fu, hd, (1.05, 1, .92), .03, 4); ball("mz", .8, (-1.3, -.5, -.3), mat("hair", "#a9764c"), hd, sub=3); ball("n", .3, (-2.0, -.75, -.05), dark, hd, sub=3)
    for s in (-1, 1): ball("e", .5, (.2, s * .9, 1.35), fu, hd, sub=3)
    boxes("lid", [((.1, .5, .1), (-1.25, -1.05, .45))], dark, hd, .04); ball("paw", .9, (-3.2, -2.2, .7), fu, g, (1.6, .8, .7), sub=3); Prop("bear", g); P("bear").head = hd
    g = empty("bars"); [rod((x * 1.5, 0, 0), (x * 1.5, 0, 8), .14, met, g) for x in range(-6, 7)]; boxes("r", [((19, .3, .3), (0, 0, 7.6)), ((19, .3, .3), (0, 0, .5))], met, g, .05); words("ZOO", 2.0, (0, -.3, 9.2), yel, g); Prop("bars", g)
    g = empty("recorder"); boxes("r", [((1.2, .5, .9), (0, 0, 0))], dark, g, .1); [cyl("s", .2, .2, .06, (s * .3, -.27, .05), met, g, (90, 0, 0), .02, 20) for s in (-1, 1)]; ball("d", .07, (.45, -.27, .33), mat("glow", "#ff3b30", power=5), g, sub=2); Prop("recorder", g)
    g = empty("bed"); boxes("f", [((7.6, 8.4, 1.0), (0, 0, .8)), ((8.0, .5, 4.2), (0, 4.3, 2.4)), ((8.0, .5, 2.0), (0, -4.3, 1.2))], wd, g, .16); boxes("m", [((7.2, 8.0, .8), (0, 0, 1.6))], wh, g, .25); boxes("p", [((2.3, 1.7, .6), (x, 3.0, 2.2)) for x in (-2.4, 0, 2.4)], mat("plain", "#f4f7ff"), g, .25); boxes("q", [((7.6, 5.8, 1.7), (0, -.9, 2.35))], mat("plaid", "#4a7fd0", "#f3f7fb", .9), g, .5); Prop("bed", g)
    g = empty("flash"); cyl("b", .15, .15, .9, (0, 0, 0), yel, g, bevel=.04, seg=20); cyl("h", .15, .28, .35, (0, 0, .6), yel, g, bevel=.03, seg=20); ball("l", .24, (0, 0, .78), mat("glow", "#fff3c4", power=8), g, (1, 1, .4), sub=3); l = lamp((0, 0, 1.3), "#fff0c8", 120, .2); l.parent = g; Prop("flash", g)
    g = empty("heater"); boxes("h", [((.5, .8, 2.6), (-1.6 + i * .64, 0, 1.6)) for i in range(6)], wh, g, .2); boxes("w", [((3.4, .3, 1.6), (0, .1, 1.6))], mat("glow", "#ff7a2e", power=3, tag="heater"), g, .05); Prop("heater", g)
    g = empty("tub"); cyl("t", 3.4, 3.4, 2.4, (0, 0, 1.2), mat("planks", "#a8683c", "#c28652", .8), g, bevel=.12, seg=48); cyl("w", 3.1, 3.1, .1, (0, 0, 2.3), mat("frosting", "#6fd0ea"), g, bevel=.02, seg=48); r = random.Random(8); [ball("bub", r.uniform(.2, .5), (math.cos(a) * r.uniform(.5, 2.7), math.sin(a) * r.uniform(.5, 2.7), 2.4), wh, g, sub=2) for a in [i * 2.4 for i in range(16)]]; Prop("tub", g)
    g = empty("mall"); boxes("b", [((9, 5, 7), (0, 0, 3.5))], mat("plaster", "#ffd0e0"), g, .2); boxes("s", [((8, .4, 2.6), (0, -2.6, 5.4))], mat("plain", "#7a5bd0"), g, .1); words("MALL", 2.3, (0, -2.95, 5.4), mat("glow", "#fff1a8", power=4), g, depth=.1); boxes("d", [((1.6, .2, 3), (x, -2.5, 1.5)) for x in (-1, 1)], mat("glow", "#ffe2a0", power=2), g, .05); [ball("bu", .2, (-4 + i * .62, -2.9, 6.95), mat("glow", ["#ff6b6b", "#ffd166", "#6be0c0"][i % 3], power=5), g, sub=2) for i in range(14)]; Prop("mall", g)
    g = empty("xmas"); [rod((-3 + i * .6, 0, .25 * abs(i - 5) * .4), (-2.4 + i * .6, 0, .25 * abs(i - 4) * .4), .035, dark, g) for i in range(10)]; [ball("b", .17, (-3 + i * .6, -.05, .25 * abs(i - 5) * .4 - .22), mat("plain", ["#7d4a4a", "#7a6a3f", "#4a7565", "#4d5a80"][i % 4], rough=.2), g, (.8, .8, 1.3), sub=2) for i in range(11) if i != 5]; ball("on", .2, (0, -.05, -.24), mat("glow", "#ff4b3e", power=9), g, (.8, .8, 1.3), sub=3); l = lamp((0, -.5, -.3), "#ff6a4e", 40, .2); l.parent = g; Prop("xmas", g)
    g = empty("pillow"); boxes("p", [((1.9, .7, 1.4), (0, 0, 0))], mat("stripes", "#ffffff", "#9fc0ee", 2), g, .3); Prop("pillow", g)
    g = empty("stack"); [boxes("b", [((2.6, 1.6, .5), (.06 * (i % 2), 0, i * .5))], mat("plaid" if i % 2 else "knit", c, "#fff3df"), g, .18) for i, c in enumerate(["#e2473f", "#4a7fd0", "#f2b632", "#3fa85a", "#b79be6", "#ff8fc0"])]; Prop("stack", g)
    for i, c in enumerate(["#e2473f", "#4a7fd0", "#f2b632", "#3fa85a"]): Prop(f"blanket{i}", boxes("bl", [((3.3, 3.4, .2), (0, 0, 0))], mat("plaid", c, "#fff3df", .8), None, .08))
    g = empty("rocker"); boxes("s", [((2.6, 2.4, .25), (0, 0, 1.4)), ((2.6, .25, 3.2), (0, 1.15, 2.9))], wd, g, .08)
    for s in (-1, 1): boxes("a", [((.3, 2.4, .2), (s * 1.3, 0, 2.5))], wd, g, .05); rod((s * 1.2, -1.0, .2), (s * 1.2, -1.0, 2.4), .1, wd, g); rod((s * 1.2, 1.1, .2), (s * 1.2, 1.1, 1.4), .1, wd, g); boxes("r", [((.25, 3.4, .22), (s * 1.2, 0, .12))], wd, g, .08)
    Prop("rocker", g)
    g = empty("cal"); boxes("c", [((3.2, .12, 3.6), (0, 0, 0))], wh, g, .03); boxes("t", [((3.2, .16, .8), (0, 0, 1.4))], red, g, .03); words("JANUARY", .52, (0, -.1, 1.4), wh, g); boxes("g", [((.36, .02, .34), (-1.2 + (i % 7) * .4, -.07, .7 - (i // 7) * .5)) for i in range(28)], mat("plain", "#d9dde6"), g, .02); Prop("cal", g)
    for i in range(14): g = empty(f"cross{i}"); boxes("x", [((.42, .03, .09), (0, 0, 0))], red, g, 0).rotation_euler.y = D(45); boxes("y", [((.42, .03, .09), (0, 0, 0))], red, g, 0).rotation_euler.y = D(-45); Prop(f"cross{i}", g)
    g = empty("cable"); [ball("c", .13, (x * .22, -.25 + .9 * math.sin(x * .28), .1), dark, g, sub=2) for x in range(0, 60)]; Prop("cable", g)
    g = empty("print"); boxes("p", [((3.0, 5.0, .08), (0, 2.4, 0)), ((1.6, 1.3, .08), (0, 5.4, 0))], mat("denim", "#6a8f5c"), g, .03); Prop("print0", g)
    for i in range(1, 14): g = empty(f"print{i}"); boxes("p", [((3.0, 5.0, .08), (0, 2.4, 0)), ((1.6, 1.3, .08), (0, 5.4, 0))], mat("denim", "#6a8f5c"), g, .03); Prop(f"print{i}", g)
def snowfall(T, x, y, z=5, wide=9, deep=7, high=11, wind=1.6, speed=3.2):
    r = random.Random(1)
    for i in range(110):
        a, b, c, d = r.random(), r.random(), r.random(), r.uniform(.6, 1.3); h = (c - T * speed * d / high) % 1; P(f"flake{i}").at(x + ((a + T * wind * d / (2 * wide)) % 1 - .5) * 2 * wide + .3 * math.sin(T * 2 + i), y + (b - .5) * 2 * deep, z - high / 2 + h * high)
def zzz(T, x, y, z, size=1.0, seed=0, up=3.0, face=0):
    """Three Zs rising from a sleeper."""
    for k in range(3):
        n = NOW.setdefault("zn", 0)
        if n >= 30: return
        u = ((T * .55 + seed * .37 + k / 3) % 1); P(f"zz{n}").at(x + .5 * math.sin(u * 7 + seed) * size + u * .7 * size, y, z + u * up * size, (90, 12 * math.sin(u * 8), face), size * (.35 + .9 * u) * (1 if u < .85 else (1 - u) / .15)); NOW["zn"] = n + 1
WHO.update({
    "greg": ("red", 1.2, dict(skin="#f6cda8", hairstyle="thin", haircolor="#a8552a", shirt=("knit", "#3f8f9f"), extras=(("beard", "#a8552a"),), pants="#5a5148", shoes="#6b4226", seed=40)),
    "greg_p": ("red", 1.2, dict(skin="#f6cda8", hairstyle="thin", haircolor="#a8552a", shirt=("skin", "#f6cda8"), extras=(("beard", "#a8552a"),), pants="#e2743f", shoes="#f6cda8", seed=40)),
    "greg_s": ("red", 1.2, dict(skin="#f6cda8", hairstyle="thin", haircolor="#a8552a", shirt=("plain", "#2c3350"), extras=(("beard", "#a8552a"), ("tie", "#e2473f")), pants="#2c3350", shoes="#22242e", seed=40)),
    "bride": ("mom", 1.06, dict(hairstyle="long", haircolor="#6b3d1f", shirt=("knit", "#fbf7ff"), extras=(("skirt", "plaster", "#fbf7ff"), "veil"), pants="#fbf7ff", seed=14)),
    "pizzaguy": ("black", 1.06, dict(skin="#a8683f", hairstyle="spiky", haircolor="#1b1818", shirt=("stripes", "#e2473f", "#ffffff"), extras=(("cap", "#e2473f"),), pants="#3b3f4a", seed=41)),
    "sitter": ("blondl", .98, dict(hairstyle="bun", haircolor="#efc766", shirt=("dots", "#8d5bc0", "#ffffff"), pants="#3f6f8f", seed=42)),
    "aunt": ("redl", 1.02, dict(skin="#f6cda8", hairstyle="long", haircolor="#d9541e", shirt=("plaid", "#3fa85a", "#e9f7e4"), extras=(("skirt", "plaid", "#3fa85a", "#e9f7e4"),), pants="#4a4a55", seed=43)),
    "boyfriend": ("black", 1.12, dict(hairstyle="swoop", haircolor="#1f1b1b", shirt=("dots", "#f2b632", "#7a4a12"), pants="#4a4a55", seed=44)),
    "babysis": ("sister", .40, dict(hairstyle=None, shirt=("dots", "#ffc4dc", "#ffffff"), pants="#ffc4dc", shoes="#ffffff")),
    "small": ("hero", .5, dict(haircolor=BR, hairstyle="swoop", shirt=PJ, pants="#6f8fd0", seed=11)),
    "hero_pj": ("hero", .86, dict(haircolor=BR, hairstyle="swoop", shirt=PJ, pants="#6f8fd0", seed=11)),
    "sister_pj": ("sister", .62, dict(hairstyle="long", haircolor="#8a4f28", shirt=("stripes", "#ff8fc0", "#fff3f8", 1.3), pants="#ff8fc0", seed=13)),
    "mom_r": ("mom", 1.06, dict(hairstyle="long", haircolor="#6b3d1f", shirt=("plaster", "#e7a9c4"), extras=(("skirt", "plaster", "#e7a9c4"),), pants="#e7a9c4", shoes="#ff8fc0", seed=14))})
def dogs():
    """Biscuit, big and golden."""
    into("props"); g = empty("dog"); fu = mat("hair", "#d9a24a"); lt = mat("hair", "#f0cf8e"); dk = mat("plain", "#2a2226", rough=.3); boxes("body", [((1.5, 2.9, 1.5), (0, .5, 1.75))], fu, g, .42); boxes("chest", [((1.2, .5, 1.2), (0, -1.0, 1.65))], lt, g, .22); hd = empty("doghead", (0, -1.25, 2.9), parent=g); boxes("h", [((1.5, 1.3, 1.3), (0, 0, 0))], fu, hd, .36); boxes("mz", [((.86, .8, .62), (0, -.85, -.25))], lt, hd, .22); ball("n", .2, (0, -1.28, -.08), dk, hd, sub=3)
    for s in (-1, 1): boxes("ear", [((.28, .7, 1.05), (s * .82, .08, -.05))], mat("hair", "#b57f34"), hd, .14); ball("e", .2, (s * .38, -.62, .22), mat("plain", "#ffffff"), hd, (1, .5, 1.1), sub=3); ball("p", .12, (s * .36, -.72, .22), dk, hd, (1, .5, 1.1), sub=2)
    boxes("t", [((.34, .1, .5), (0, -1.12, -.66))], mat("plain", "#f07f92"), hd, .06); boxes("leg", [((.48, .5, 1.2), (x, y, .6)) for x in (-.45, .45) for y in (-.55, 1.5)], fu, g, .14); boxes("col", [((1.3, 1.1, .24), (0, -.72, 2.35))], mat("plain", "#4a7fd0"), g, .08); t = empty("dogtail", (0, 1.95, 2.2), parent=g); rod((0, 0, 0), (0, .5, 1.2), .22, fu, t); Prop("dog", g); P("dog").head, P("dog").tail = hd, t


# ---------------------------------------------------------------- giant letters on a house
class Sign:
    """Sign("wish", ["I WISH I HAD", "A DIFFERENT", "MOM"]).at(-17, 11.2, 5.2): every letter can slam in, flip away or shake."""
    def __init__(s, name, lines, size=2.2, color="#ff3b30", power_=1.5, gap=.10):
        into("props"); m = mat("glow", color, power=power_); rim = mat("plain", "#fffaf0" if power_ > .5 else "#6d6f7a", rough=.6); s.n = []; pos = []
        for r, line in enumerate(lines):
            w = []
            for ch in line:
                if ch == " ": w.append((None, size * .42)); continue
                o = words(ch, size, AWAY, m, depth=.16, fat=True, grow=.012 * size); bpy.context.view_layer.update(); w.append((o, o.dimensions.x + size * gap))
            x = -sum(q for _, q in w) / 2
            for o, q in w:
                if o: g = empty(f"{name}_{len(s.n)}"); o.parent = g; o.location = (0, 0, 0); words(o.data.body, size, (0, .16, 0), rim, g, depth=.12, fat=True, grow=.050 * size); k = f"L_{name}_{len(s.n)}"; Prop(k, g); s.n.append(k); pos.append((x + q / 2, -r * size * 1.12))
                x += q
        s.p = pos; mid = -(len(lines) - 1) * size * 1.12 / 2; s.p = [(x, z - mid) for x, z in pos]
    def at(s, x, y, z, T=0, since=None, step=.05, gone=None, skip=(), wob=0, scale=1.0, yaw=0):
        """since: letters slam in one by one from that second. gone: they flip away one by one from that second."""
        for i, (k, (dx, dz)) in enumerate(zip(s.n, s.p)):
            if i in skip: continue
            q, r, yy = 1.0, 0, 0
            if since is not None:
                t = T - since - i * step
                if t < 0: continue
                q = key(t, (0, 2.6), (.13, 1, "in")); yy = -key(t, (0, 6), (.13, 0, "in"))
            if gone is not None:
                t = T - gone - i * step
                if t > .16: continue
                if t > 0: r = 90 * t / .16
            c = math.cos(D(yaw)); P(k).at(x + dx * scale * c, y + yy, z + dz * scale + wob * .1 * math.sin(T * 40 + i * 2), (0, wob * 3 * math.sin(T * 37 + i), r + yaw), q * scale)
    def flip_in(s, x, y, z, T, t0, step=.09):
        for i, (k, (dx, dz)) in enumerate(zip(s.n, s.p)):
            t = T - t0 - i * step
            if t > 0: P(k).at(x + dx, y, z + dz, (0, 0, key(t, (0, -90), (.26, 0, "back"))), 1)
def vehicles():
    into("props"); yl = mat("plain", "#f7b41f", rough=.3); dark = mat("plain", "#2a2c36", rough=.5); met = mat("plain", "#c9ced8", rough=.25); gl = mat("plain", "#33507a", rough=.06); wh = mat("plain", "#fbf7ef", rough=.5); wd = mat("wood", "#8a5230", "#c0824a")
    g = empty("bus"); boxes("b", [((20, 5.2, 1.7), (0, 0, 2.2)), ((20, 5.2, .9), (0, 0, 7.2)), ((.5, 5.2, 5.6), (-9.8, 0, 4.4)), ((3.2, 5.2, 5.6), (8.6, 0, 4.4))] + [((.35, 5.2, 4), (-9 + i * 3.2, 0, 5)) for i in range(6)], yl, g, .16); boxes("hood", [((2.6, 4.8, 2.4), (11.0, 0, 2.6))], yl, g, .3); boxes("st", [((20.1, 5.26, .24), (0, 0, z)) for z in (2.0, 2.9)], dark, g, .03); boxes("ws", [((.2, 4.4, 2.2), (10.26, 0, 5.4))], gl, g, .05); boxes("fl", [((19.4, 5.0, .2), (0, 0, 2.9))], dark, g, 0); words("SCHOOL BUS", .95, (-1.0, -2.72, 7.2), dark, g)
    for x in (-6.6, 8.0):
        for s in (-1, 1): cyl("w", 1.15, 1.15, .8, (x, s * 2.3, 1.15), dark, g, (90, 0, 0), .15); cyl("h", .5, .5, .9, (x, s * 2.3, 1.15), met, g, (90, 0, 0), .06)
    for s in (-1, 1): ball("l", .4, (12.3, s * 1.7, 2.7), mat("glow", "#fff3c4", power=3), g, (.4, 1, 1), sub=3)
    Prop("bus", g)
    g = empty("street"); rod((0, 0, 0), (0, 0, 7), .14, met, g); boxes("s", [((4.6, .16, 1.2), (1.6, 0, 6.4))], mat("plain", "#2f7f4f"), g, .05); words("MAPLE ST", .78, (1.6, -.12, 6.4), wh, g); Prop("street", g)
    g = empty("doorway"); boxes("w", [((6, .5, 12), (-5.0, 0, 6)), ((6, .5, 12), (5.0, 0, 6)), ((4.2, .5, 3.6), (0, 0, 10.2))], mat("plaster", "#ffdf9e"), g, 0); boxes("fr", [((.4, .8, 8.5), (-2.1, 0, 4.2)), ((.4, .8, 8.5), (2.1, 0, 4.2)), ((4.6, .8, .4), (0, 0, 8.5))], wh, g, .06); lf = empty("leaf_d", (-1.9, 0, 0), parent=g); boxes("d", [((3.8, .3, 8.2), (1.9, 0, 4.15))], mat("planks", "#6fa8c9", "#7fb6d6", .9), lf, .06); ball("k", .2, (3.4, -.3, 4.0), mat("plain", "#e8bf4d", rough=.2), lf, sub=3); words("KEEP OUT", .6, (1.9, -.2, 5.6), mat("plain", "#e2473f"), lf); Prop("doorway", g); P("doorway").leaf = lf
    g = empty("doorway2"); boxes("w", [((6, .5, 12), (-5.0, 0, 6)), ((6, .5, 12), (5.0, 0, 6)), ((4.2, .5, 3.6), (0, 0, 10.2))], mat("plaster", "#ffdf9e"), g, 0); boxes("fr", [((.4, .8, 8.5), (-2.1, 0, 4.2)), ((.4, .8, 8.5), (2.1, 0, 4.2)), ((4.6, .8, .4), (0, 0, 8.5))], wh, g, .06); lf = empty("leaf_d2", (-1.9, 0, 0), parent=g); boxes("d", [((3.8, .3, 8.2), (1.9, 0, 4.15))], mat("planks", "#6fa8c9", "#7fb6d6", .9), lf, .06); ball("k", .2, (3.4, -.3, 4.0), mat("plain", "#e8bf4d", rough=.2), lf, sub=3); ring("wr", .7, .2, (1.9, -.3, 6.0), mat("grass", "#3a8f45", "#7ccf5d"), lf, (90, 0, 0)); Prop("doorway2", g); P("doorway2").leaf = lf
    for i in range(3): g = empty(f"sheet{i}"); boxes("s", [((6.4, .16, 7.6), (0, 0, 0))], mat("plaid" if i == 1 else "dots", ["#9fc0ee", "#ffc4dc", "#c9e8c0"][i], "#ffffff", .5), g, .04); Prop(f"sheet{i}", g)
    g = empty("groc"); boxes("b", [((1.6, 1.0, 1.7), (0, 0, 0))], mat("plaster", "#c79a63"), g, .05); boxes("bread", [((.4, .4, 1.4), (.4, 0, .9))], mat("wood", "#d9964a", "#efc07a"), g, .16); [ball("a", .28, (-.3 + .34 * i, .1, .95), mat("plain", c), g, sub=3) for i, c in enumerate(("#e2473f", "#3fa85a"))]; Prop("groc", g); Prop("apple", ball("ap", .3, AWAY, mat("plain", "#e2473f", rough=.2), sub=3))
    g = empty("pot"); cyl("p", .8, .75, 1.0, (0, 0, 0), met, g, bevel=.08); [rod((s * .8, 0, .2), (s * 1.15, 0, .2), .08, dark, g) for s in (-1, 1)]; Prop("pot", g); g = empty("ladle"); rod((0, 0, 0), (0, 0, 1.5), .07, wd, g); ball("s", .3, (0, 0, 1.6), wd, g, (1, .5, 1), sub=3); Prop("ladle", g)
    g = empty("yogurt"); cyl("y", .3, .38, .6, (0, 0, 0), wh, g, bevel=.03); cyl("st", .345, .36, .2, (0, 0, .05), mat("plain", "#ff8fc0"), g, bevel=0); Prop("yogurt", g); g = empty("roller"); rod((0, 0, 0), (0, 0, 2.6), .08, wd, g); cyl("r", .32, .32, 1.6, (0, 0, 2.8), wh, g, (0, 90, 0), .08); Prop("roller", g); Prop("ball", ball("soc", .55, AWAY, mat("dots", "#ffffff", "#22242e", .8), sub=4)); g = empty("keys"); ring("k", .22, .04, (0, 0, 0), met, g, (90, 0, 0)); [boxes("t", [((.12, .06, .5), (-.1 + .2 * i, 0, -.45))], mat("plain", "#e8bf4d", rough=.2), g, .02) for i in (0, 1)]; Prop("keys", g)
WHO.update({"yoga": ("blackl", 1.04, dict(skin="#8d5a3a", hairstyle="bun", haircolor="#1f1b1b", shirt=("puffer", "#7a5bd0", "#ffffff", 0.0001), pants="#22242e", shoes="#8d5a3a", seed=50)), "oldman": ("white", 1.02, dict(hairstyle="thin", haircolor="#ededf2", shirt=("stripes", "#3fa85a", "#ffffff", .8), pants="#f3f3f0", seed=51)), "grandma": ("whitel", .96, dict(hairstyle="bun", haircolor="#dcdce4", shirt=("knit", "#8fa8c9"), extras=(("skirt", "plaid", "#6b7f9f", "#dfe6ef"),), seed=52))})
def maple():
    """Maple Street: the little gray house, far from everything (x about -84)."""
    into("S"); house((-84, 17, 0), 0, 11, 8.6, 8, ("planks", "#9da2ae", "#aeb3be"), "#d9d6cf", "#565a66", None, 7, win="grandma"); boxes("mporch", [((6, 2.6, .5), (-82, 11.0, .25)), ((3.6, 1.4, .25), (-82, 9.2, .12))], mat("planks", "#8f867c", "#a39a8f"), None, .06); [bush_(x, 9.6, 1.0, int(-x)) for x in (-92, -74)]; tree((-94, 8, 0), 1.2, ("#8a7a3f", "#c9a24f"), 71); tree((-73, 9, 0), 1.1, ("#a8683f", "#e0a04f"), 72); boxes("mpath", [((3.0, 1.3, .1), (-82, 3 + i * 1.7, .03)) for i in range(4)], mat("cobble", "#a9a1b4", "#d3c3bd"), None, .05)
for i, (pal, sk, hs, hc, sh, skirt) in enumerate([("redl", "#f6cda8", "long", "#d9541e", ("dots", "#6fbf73", "#ffffff"), 1), ("blond", "#f2c39b", "swoop", "#e6b34a", ("plaid", "#3a6fb0", "#e9eef8"), 0), ("blackl", "#8d5a3a", "bun", "#1f1b1b", ("knit", "#f2b632"), 1), ("red", "#f6cda8", "spiky", "#c9501f", ("knit", "#2f9c95"), 0), ("blondl", "#f2c39b", "long", "#efc766", ("stripes", "#8d5bc0", "#f3e9ff"), 1), ("black", "#6f4329", "spiky", "#1b1818", ("knit", "#5b8fd6"), 0), ("sister", "#f2c39b", "bun", "#8a4f28", ("plaid", "#d0588f", "#ffe3ef"), 1), ("hero", "#e0a878", "swoop", "#3b2418", ("dots", "#e2473f", "#ffffff"), 0)]):
    WHO[f"kid{i}"] = (pal, .84, dict(skin=sk, hairstyle=hs, haircolor=hc, shirt=sh, pants=["#2f4f86", "#4a4a55", "#6b5136", "#3f6f5a"][i % 4], extras=((("skirt",) + sh,) if skirt else ()), seed=60 + i))


# ---------------------------------------------------------------- tears that stay
def _blue(base, k, **o): pal, sc, look = WHO[base]; l = dict(look); l["shirt"] = ("stain", "#fbfaf4", "#ffffff", k); l["extras"] = tuple(e for e in look.get("extras", ()) if (e if isinstance(e, str) else e[0]) not in ("hood", "badge", "apron", "sash", "tie")); l.update(o); return pal, sc, l
for b, k in (("mom", .62), ("park", .80), ("barber", .30), ("mailman", .26), ("coach", .34), ("mayor", .22), ("alder", .5), ("miller", .3), ("tylerdad", .36), ("granny", .55), ("aunt", .4), ("hero", -.6), ("sister", -.6), ("tyler", -.6), ("dad", 1.0)): WHO[b + "_b"] = _blue(b, k)
WHO["dad_b"][2]["extras"] = (("cuffs", "#0d2f8f"),)
WHO["dad_j"] = ("dad", 1.14, dict(hairstyle="swoop", haircolor="#5a341b", shirt=("puffer", "#7a4f2c"), extras=("zip",), pants="#3f5478", seed=15))
WHO["hero_j"] = ("hero", .86, dict(haircolor=BR, hairstyle="swoop", shirt=("puffer", "#d9661a"), extras=("zip",), seed=11))
WHO["icelady"] = ("redl", 1.04, dict(skin="#f6cda8", hairstyle="bun", haircolor="#d9541e", shirt=("dots", "#fbfaf4", "#2f86ff", 1.7), extras=(("skirt", "stripes", "#ff8fc0", "#ffffff"),), pants="#ff8fc0", seed=45))
WHO["maillady"] = ("blondl", 1.04, dict(hairstyle="long", haircolor="#e6b34a", shirt=("stain", "#fbfaf4", "#ffffff", .28), extras=(("cap", "#3f63a8"),), pants="#2f4a7f", seed=46))
def tears():
    into("props"); bl = mat("glow", "#2f86ff", power=.9)
    for i in range(24): Prop(f"drop{i}", ball("dr", .09, AWAY, mat("plain", "#7fc8ff", rough=.05), scale=(1, 1, 1.5), sub=2))
    for i in range(3): g = empty(f"spot{i}"); ball("s", .5, (0, 0, 0), bl, g, (1, .92, .42), lumpy=.07, seed=i); ball("s2", .16, (.1, -.44, -.42), bl, g, (1, .6, 2.2), sub=3); ball("s3", .11, (-.24, -.46, -.30), bl, g, (1, .6, 2.0), sub=3); Prop(f"spot{i}", g)
    g = empty("banner"); wh = mat("plain", "#fffaf0", rough=.5); [rod((s * 7, 0, 0), (s * 7, 0, 11), .2, mat("wood", "#8a5230", "#c0824a"), g) for s in (-1, 1)]; boxes("b", [((14, .16, 2.4), (0, 0, 9.6))], mat("plain", "#2f7fe0"), g, .06); words("SHOULDER DAY", 1.45, (0, -.12, 9.6), wh, g, fat=True); Prop("banner", g)
    g = empty("podium"); boxes("p", [((12, 5, 1.2), (0, 0, .6))], mat("planks", "#b5793f", "#d9a56e", .8), g, .1); Prop("podium", g); g = empty("mic"); rod((0, 0, 0), (0, 0, 4.2), .07, mat("plain", "#2a2c36"), g); ball("m", .24, (0, 0, 4.4), mat("plain", "#c9ced8", rough=.3), g, sub=3); Prop("mic", g)
    g = empty("icecart"); boxes("b", [((4.2, 2.4, 2.8), (0, 0, 1.9))], mat("stripes", "#ff8fc0", "#ffffff", .8), g, .2); boxes("t", [((4.6, 2.8, .3), (0, 0, 3.4))], wh, g, .1); [rod((s * 1.9, 0, 3.4), (s * 1.9, 0, 7.4), .1, wh, g) for s in (-1, 1)]; cyl("r", 3.0, .2, 1.3, (0, 0, 7.8), mat("stripes", "#6be0c0", "#ffffff", 1.4), g, bevel=.05, seg=12); [cyl("w", .7, .7, .3, (s * 1.5, -1.2, .7), mat("plain", "#2a2c36"), g, (90, 0, 0), .08) for s in (-1, 1)]; Prop("icecart", g)
    g = empty("cone"); cyl("c", .06, .34, .9, (0, 0, -.45), mat("checker", "#d99a4f", "#b97a35", 6), g, bevel=.02, seg=20); ball("i", .40, (0, 0, .16), mat("frosting", "#ff9ec4"), g, lumpy=.05, sub=3); Prop("cone", g)
    g = empty("balloon"); ball("b", .8, (0, 0, 0), mat("plain", "#e2473f", rough=.12), g, (1, 1, 1.2)); rod((0, 0, -.9), (.1, 0, -3.2), .025, wh, g); Prop("balloon", g); g = empty("goggles"); [ring("g", .3, .09, (s * .33, 0, 0), mat("plain", "#22242e"), g, (90, 0, 0)) for s in (-1, 1)]; [cyl("l", .28, .28, .05, (s * .33, 0, 0), mat("plain", "#9fe0ff", rough=.05), g, (90, 0, 0), 0) for s in (-1, 1)]; Prop("goggles", g)
    for i in range(9): Prop(f"onion{i}", ball("on", .36, AWAY, mat("stripes", "#e9d6b0", "#c9a06a", 5), scale=(1, 1, 1.1), sub=3))
    g = empty("table"); boxes("t", [((5.6, 3.0, .3), (0, 0, 2.7))], mat("wood", "#8a5230", "#c0824a"), g, .08); [rod((x, y, 0), (x, y, 2.6), .14, mat("wood", "#8a5230", "#c0824a"), g) for x in (-2.4, 2.4) for y in (-1.2, 1.2)]; Prop("table", g); g = empty("knife"); boxes("k", [((.1, .3, 1.3), (0, 0, .8))], mat("plain", "#dfe4ec", rough=.15), g, .03); boxes("h", [((.14, .24, .6), (0, 0, 0))], mat("plain", "#2a2c36"), g, .04); Prop("knife", g)
def weep(T, a, n=0, k=8, side=0):
    """Real tears running off a face."""
    y = D(a.yaw); f = Vector((math.sin(y), -math.cos(y), 0)); r = Vector((math.cos(y), math.sin(y), 0)); h = a.xyz + Vector((0, 0, 4.45 * a.k))
    for i in range(k): u = (T * 1.5 + i / k) % 1; s = -1 if i % 2 else 1; q = h + f * (.66 + .5 * u) * a.k + r * (s * (.26 + .35 * u)) * a.k; P(f"drop{n + i}").at(q.x, q.y, q.z + (.5 * u - 2.6 * u * u) * a.k, scale=1.2 * a.k)
def spot(i, who, side=1, k=1.0): return P(f"spot{i}").on(who, "body", (side * 1.5, 0, 2.0), (0, 0, 0), max(.001, k) * who.k)
