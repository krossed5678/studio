"""Props and small helpers that several episodes from 80 on use. Every function builds its props once: call it inside cast()."""
from town import *
def c01(x): return max(0, min(1, x))
def stairs():
    """P("stairs"): seen from the side, steps go up to the right. step(x) = height of the tread at x. Floor of the hallway at z 0, x below -5."""
    into("props"); wd = mat("wood", "#8a5230", "#c0824a")
    g = empty("stairs"); boxes("s", [((1.3, 4.4, .8 * (i + 1)), (-4.4 + i * 1.25, 0, .4 * (i + 1))) for i in range(9)], wd, g, .05); boxes("c", [((1.3, 2.2, .06), (-4.4 + i * 1.25, 0, .8 * (i + 1) + .03)) for i in range(9)], mat("knit", "#c8443f"), g, .02); boxes("w", [((44, .3, 22), (0, 2.6, 11))], mat("plaster", "#f2dfae"), g, 0); boxes("fl", [((44, 20, .2), (0, -6, -.1))], mat("wood", "#b98a5a", "#d9b07a"), g, 0)
    boxes("ph", [((1.6, .1, 2.0), (x, 2.4, z)) for x, z in ((-2.2, 7.2), (.6, 9.2), (3.4, 11.0))], mat("plain", "#e8bf4d"), g, .05); boxes("pi", [((1.2, .12, 1.6), (x, 2.36, z)) for x, z in ((-2.2, 7.2), (.6, 9.2), (3.4, 11.0))], mat("plain", "#9fc4dc"), g, .02); l = lamp((-4, -8, 11.5), "#ffe2b0", 1900, 2.6); l.parent = g; Prop("stairs", g)
def step(x): return .8 * max(0, min(9, int((x + 5.05) / 1.25) + 1)) if x > -5.05 else 0
def onstairs(): scene("B"); P("stairs").at(0, 6.0)
def numbers(*names, col="#ffd21f", size=1.9):
    """Big glowing words or numbers that jump out over somebody: numbers("1", "2", "2.5"); pop them with num(T, "2.5", t0, x, y, z)."""
    into("props")
    for n in names: g = empty("num" + n); words(n, size, (0, 0, 0), mat("glow", col, power=2.6), g, fat=True); words(n, size, (.06, .12, -.06), mat("plain", "#2a1c3a"), g, fat=True); Prop("num" + n, g)
def num(T, n, a, x, y, z, k=1.0, out=None, wob=1):
    if T < a or (out is not None and T > out): return
    P("num" + n).at(x, y, z + .06 * math.sin(T * 5), (0, 4 * math.sin(T * 6) * wob, 0), key(T, (a, .05), (a + .28, k, "back")))
def closeup(fn, who, a=5.4, b=4.6, side=.2, up=4.65, look=4.5, lens=46):
    """The same scene, the camera goes to one face: closeup(s_wide, "mom")(t, d, T)"""
    def f(t, d, T): fn(t, d, T); front(A(who), lerp(a, b, ease(t / d)), side, up, look, lens, T)
    return f
