#!/usr/bin/env python3
"""Makes the animations shown beside each publication.

    python3 _animations/make_animations.py            # all of them
    python3 _animations/make_animations.py skirting   # only some

Needs numpy, matplotlib, networkx, sympy and Pillow. For every animation NAME it
writes images/publications/NAME-{light,dark}.gif, and a still .png of each for
visitors who ask their device for less motion. A publication uses one through the
"animation" and "animation_alt" lines at the top of its file in _publications/.

Jekyll ignores this folder, so it is not part of the published site.
The "assert" lines check the mathematical statements made by the pictures.
"""
import io
import itertools
import math
import os
import sys
from functools import reduce

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, Polygon, Rectangle
import networkx as nx
import numpy as np
import sympy as sp
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images", "publications")
W, H = 4.0, 3.0  # drawing area; 100 pixels per unit

LIGHT = dict(bg="#ffffff", fg="#3c4348", mut="#b4bbc1", pale="#e6eaed", a="#2b7fa3", b="#dd7a24",
             c="#5b9a46", on="#ffffff", heat=["#ffffff", "#bfe0ea", "#5aa9c4", "#1d5d7c"])
DARK = dict(bg="#16191d", fg="#d5dade", mut="#5f6a74", pale="#2b323a", a="#4fb3d2", b="#f2994a",
            c="#86c46f", on="#16191d", heat=["#16191d", "#1f4d60", "#3c93b0", "#b7e6f2"])

plt.rcParams.update({"mathtext.fontset": "cm", "font.family": "DejaVu Sans"})


# ---------------------------------------------------------------- mathematics

def adj(G):
    return nx.to_numpy_array(G, nodelist=sorted(G)).astype(int)


def lap(G):
    A = adj(G)
    return np.diag(A.sum(0)) - A


def charpoly(M):
    return tuple(np.round(np.poly(np.array(M, float))).astype(int))


def snf(M):
    """Invariant factors, from the gcds of the k x k minors."""
    M = np.array(M, int)
    n, out, last = len(M), [], 1
    for k in range(1, n + 1):
        idx = list(itertools.combinations(range(n), k))
        g = reduce(math.gcd, (abs(round(np.linalg.det(M[np.ix_(r, c)]))) for r in idx for c in idx))
        if g == 0:
            return out + [0] * (n - k + 1)
        out.append(g // last)
        last = g
    return out


def forcing(G, start):
    """Zero forcing: list of (forcing vertex, forced vertex)."""
    blue, steps = set(start), []
    while True:
        move = next(((v, w) for v in sorted(blue) for w in G[v]
                     if w not in blue and len(set(G[v]) - blue) == 1), None)
        if move is None:
            return steps if len(blue) == len(G) else None
        steps.append(move)
        blue.add(move[1])


def zero_forcing_number(G):
    return next(k for k in range(1, len(G) + 1)
                if any(forcing(G, S) is not None for S in itertools.combinations(G, k)))


# -------------------------------------------------------------------- drawing

def text(ax, x, y, s, T, size=15, color=None, **kw):
    ax.text(x, y, s, fontsize=size, color=color or T["fg"], ha=kw.pop("ha", "center"),
            va=kw.pop("va", "center"), zorder=kw.pop("zorder", 9), **kw)


def edge(ax, p, q, T, color=None, lw=2, **kw):
    ax.plot([p[0], q[0]], [p[1], q[1]], color=color or T["mut"], lw=lw, zorder=kw.pop("zorder", 1),
            solid_capstyle="round", **kw)


def node(ax, p, T, color=None, r=.12, label=None, size=12, hollow=False):
    color = color or T["fg"]
    ax.add_patch(Circle(p, r, fc=T["bg"] if hollow else color, ec=color, lw=1.8, zorder=4))
    if label is not None:
        text(ax, p[0], p[1] - .01, label, T, size, T["fg"] if hollow else T["on"], zorder=5)


def arrow(ax, p, q, T, color=None, lw=2, shrink=12, rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=14, lw=lw, color=color or T["mut"],
                                 shrinkA=shrink, shrinkB=shrink, connectionstyle=f"arc3,rad={rad}", zorder=2))


def ring(n, cx, cy, r, start=90):
    return [(cx + r * math.cos(math.radians(start - 360 * i / n)),
             cy + r * math.sin(math.radians(start - 360 * i / n))) for i in range(n)]


def layout(G, x0, x1, y0, y1):
    pos = nx.kamada_kawai_layout(G)
    P = np.array([pos[v] for v in sorted(G)])
    best = None  # rotate to fill the box well
    for t in np.linspace(0, np.pi, 60):
        Q = P @ np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        s = min((x1 - x0) / np.ptp(Q[:, 0]), (y1 - y0) / np.ptp(Q[:, 1]))
        if best is None or s > best[0]:
            best = s, Q
    s, Q = best
    Q = (Q - (Q.max(0) + Q.min(0)) / 2) * s + [(x0 + x1) / 2, (y0 + y1) / 2]
    return {v: tuple(Q[i]) for i, v in enumerate(sorted(G))}


def ease(t):
    return t * t * (3 - 2 * t)


def lerp(p, q, t):
    return tuple(np.array(p) * (1 - t) + np.array(q) * t)


def matrix(ax, rows, x, y, cell, T, size=13, fill=None, color=None):
    """Matrix of strings with top left corner (x, y)."""
    n, m = len(rows), len(rows[0])
    for i in range(n):
        for j in range(m):
            if fill and fill(i, j):
                ax.add_patch(Rectangle((x + j * cell, y - (i + 1) * cell), cell, cell, fc=fill(i, j), ec="none"))
            text(ax, x + (j + .5) * cell, y - (i + .5) * cell - .01, rows[i][j], T, size,
                 color(i, j) if color else None)
    for side, d in ((x - .1, .08), (x + m * cell + .1, -.08)):
        ax.plot([side + d, side, side, side + d], [y + .03, y + .03, y - n * cell - .03, y - n * cell - .03],
                color=T["fg"], lw=1.6)


# ----------------------------------------------------------------- animations
# Each function returns a list of frames (milliseconds, draw(ax, T)).

def few_trivial():
    """Smith groups (invariant factors of A) with at most three 1's."""
    graphs = [("K_4", nx.complete_graph(4)), ("C_4", nx.cycle_graph(4)),
              ("K_{3,3}", nx.complete_bipartite_graph(3, 3)), ("K_{2,2,2}", nx.complete_multipartite_graph(2, 2, 2))]
    order = {"K_{3,3}": [0, 3, 1, 4, 2, 5], "K_{2,2,2}": [0, 2, 4, 1, 3, 5]}
    frames = []
    for name, G in graphs:
        f, n = snf(adj(G)), len(G)
        assert f.count(1) <= 3
        place = dict(zip(order.get(name, range(n)), ring(n, 1.15, 1.75, .85, 90 if n == 6 else 45)))

        def draw(ax, T, k, G=G, f=f, name=name, place=place, n=n):
            for u, v in G.edges():
                edge(ax, place[u], place[v], T)
            for v in G:
                node(ax, place[v], T, r=.11)
            text(ax, 1.15, .38, f"${name}$", T, 18)
            for i, d in enumerate(f[:k]):
                y = 1.7 + .4 * ((n - 1) / 2 - i)
                ax.add_patch(Circle((2.95, y), .18, fc=T["b"] if d == 1 else T["pale"], ec="none"))
                text(ax, 2.95, y - .01, str(d), T, 14, T["on"] if d == 1 else T["fg"])
            if k == n:
                text(ax, 2.95, .28, f"{f.count(1)} ones", T, 14, T["b"])
        for k in range(n + 1):
            frames.append((1900 if k == n else 170, lambda ax, T, k=k, d=draw: d(ax, T, k)))
    return frames


def outerplanar():
    """K(G) of an outerplanar graph from the face lengths and the weak dual."""
    def attach(p, q, n):  # regular n-gon to the right of the segment p -> q
        pts, a = [np.array(p), np.array(q)], -2 * math.pi / n
        while len(pts) < n:
            d = pts[-1] - pts[-2]
            pts.append(pts[-1] + [d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a)])
        return pts
    s = .68
    hexa = attach((1.5, 1.35), (1.5, 1.35 + s), 6)[::-1]
    hexa = [np.array([3.0 - p[0], p[1]]) for p in hexa]  # mirrored: hexagon lies left of x = 1.5
    square = attach((1.5, 1.35), (1.5, 1.35 + s), 4)
    penta = attach((1.5 + s, 1.35), (1.5 + s, 1.35 + s), 5)
    faces, key = [hexa, square, penta], lambda p: (round(p[0], 4), round(p[1], 4))
    G = nx.Graph()
    for f in faces:
        nx.add_cycle(G, [key(p) for p in f])
    lengths = [6, 4, 5]
    M = np.diag(lengths) - adj(nx.path_graph(3))
    H = nx.convert_node_labels_to_integers(G)
    big = [d for d in snf(lap(H)[1:, 1:]) if d != 1]
    assert big == [109] == [d for d in snf(M) if d != 1] and len(G) == 11
    mid = [np.mean(f, axis=0) for f in faces]

    def draw(ax, T, k, dual, group):
        for i, f in enumerate(faces):
            if i < k:
                ax.add_patch(Polygon(f, fc=T["pale"], ec="none", zorder=0))
        for u, v in G.edges():
            edge(ax, u, v, T, T["fg"], 2)
        for v in G:
            node(ax, v, T, r=.06)
        if dual:
            for i in range(2):
                edge(ax, mid[i], mid[i + 1], T, T["b"], 2.5, zorder=3)
        for i in range(k):
            node(ax, mid[i], T, T["b"], .19, str(lengths[i]), 14)
        if group:
            text(ax, 2, .45, r"$K(G)\cong\mathbb{Z}_{109}$", T, 19)
    return [(700, lambda ax, T: draw(ax, T, 0, 0, 0)), (600, lambda ax, T: draw(ax, T, 1, 0, 0)),
            (600, lambda ax, T: draw(ax, T, 2, 0, 0)), (700, lambda ax, T: draw(ax, T, 3, 0, 0)),
            (900, lambda ax, T: draw(ax, T, 3, 1, 0)), (3000, lambda ax, T: draw(ax, T, 3, 1, 1))]


def generators():
    """Complete graphs: the sandpile group of K_n is Z_n^(n-2)."""
    frames = []
    for n in range(3, 9):
        if n < 8:
            f = [d for d in snf(lap(nx.complete_graph(n))[1:, 1:]) if d != 1]
            assert f == [n] * (n - 2)
        old, new = ring(n - 1, 2, 1.8, 1.0), ring(n, 2, 1.8, 1.0)
        if n == 8:
            break
        for step in range(1, 7):
            t = ease(step / 6)
            pts = [lerp(old[i] if i < n - 1 else old[0], new[i], t) for i in range(n)]

            def draw(ax, T, pts=pts, n=n, done=step == 6):
                for p, q in itertools.combinations(pts, 2):
                    edge(ax, p, q, T, T["a"], 1.5)
                for p in pts:
                    node(ax, p, T, r=.1)
                if done:
                    text(ax, 2, .35, rf"$K(K_{n})\cong\mathbb{{Z}}_{n}" + (rf"^{n - 2}$" if n > 3 else "$"), T, 19)
            frames.append((1300 if step == 6 else 60, draw))
    return frames


def arithmetical():
    """All arithmetical structures (d, r) on the path with five vertices."""
    found = []
    for r in itertools.product(range(1, 9), repeat=5):
        p = (0,) + r + (0,)
        if reduce(math.gcd, r) == 1 and all((p[i - 1] + p[i + 1]) % p[i] == 0 for i in range(1, 6)):
            found.append((r, [(p[i - 1] + p[i + 1]) // p[i] for i in range(1, 6)]))
    assert len(found) == math.comb(8, 4) // 5 == 14  # a Catalan number
    xs = [.5 + .75 * i for i in range(5)]
    frames = []
    for k, (r, d) in enumerate(found):
        prev = found[k - 1][0]
        for step in (1, 2, 3, 4):
            t = ease(step / 4)

            def draw(ax, T, t=t, r=r, d=d, prev=prev, k=k, done=step == 4):
                edge(ax, (xs[0], 1.75), (xs[-1], 1.75), T, lw=2.5)
                for x, a, b, di in zip(xs, prev, r, d):
                    node(ax, (x, 1.75), T, T["a"], .16 + .05 * ((1 - t) * a + t * b), str(b) if done else None, 16)
                    if done:
                        text(ax, x, .95, str(di), T, 15, T["b"])
                text(ax, .06, 1.75, "r", T, 15, T["a"], style="italic", ha="left")
                text(ax, .06, .95, "d", T, 15, T["b"], style="italic", ha="left")
                text(ax, 3.85, 2.65, f"{k + 1} / 14", T, 14, ha="right")
            frames.append((800 if step == 4 else 50, draw))
    return frames


PAIR7 = ([(0, 1), (0, 5), (0, 6), (1, 2), (2, 3), (2, 4), (3, 4), (4, 5)],
         [(0, 1), (0, 4), (1, 4), (2, 4), (2, 6), (3, 4), (3, 5), (5, 6)])


def zero_forcing():
    """Cospectral graphs with zero forcing numbers 2 and 3."""
    G, K = map(nx.Graph, PAIR7)
    assert charpoly(adj(G)) == charpoly(adj(K))
    assert (zero_forcing_number(G), zero_forcing_number(K)) == (2, 3)
    SG = next(S for S in itertools.combinations(sorted(G), 2) if forcing(G, S) is not None)
    SK = next(S for S in itertools.combinations(sorted(K), 3) if forcing(K, S) is not None)
    data = [(G, layout(G, .25, 1.7, .95, 2.75), SG, forcing(G, SG), 2),
            (K, layout(K, 2.3, 3.75, .95, 2.75), SK, forcing(K, SK), 3)]

    def draw(ax, T, k, t):
        for G, pos, S, steps, z in data:
            blue = set(S) | {w for _, w in steps[:k]}
            for u, v in G.edges():
                edge(ax, pos[u], pos[v], T)
            for v, w in steps[:k]:
                arrow(ax, pos[v], pos[w], T, T["a"], 2, 10)
            if k < len(steps) and t:
                v, w = steps[k]
                edge(ax, pos[v], lerp(pos[v], pos[w], t), T, T["a"], 3.5, zorder=3)
            for v in G:
                if v in S:
                    node(ax, pos[v], T, T["b"])
                elif v in blue:
                    node(ax, pos[v], T, T["a"])
                else:
                    node(ax, pos[v], T, hollow=True)
            text(ax, np.mean([p[0] for p in pos.values()]), .4, f"$Z={z}$", T, 18)
    frames = [(900, lambda ax, T: draw(ax, T, 0, 0))]
    last = max(len(d[3]) for d in data)
    for k in range(last):
        frames += [(70, lambda ax, T, k=k, t=t: draw(ax, T, k, t)) for t in (.25, .5, .75, 1)]
        frames.append((2500 if k == last - 1 else 260, lambda ax, T, k=k: draw(ax, T, k + 1, 0)))
    return frames


def hadamard():
    """The columns of a Hadamard matrix are Laplacian eigenvectors of the cube."""
    H8 = np.array([[(-1) ** bin(i & j).count("1") for j in range(8)] for i in range(8)])
    Q = nx.Graph((i, i ^ b) for i in range(8) for b in (1, 2, 4))
    L = lap(Q)
    values = [int(L[0] @ H8[:, j]) for j in range(8)]
    assert (L @ H8 == H8 * values).all() and (H8.T @ H8 == 8 * np.eye(8)).all()
    pos = {i: (.35 + .95 * (i & 1) + .45 * (i >> 2), 1.0 + .95 * (i >> 1 & 1) + .45 * (i >> 2)) for i in range(8)}

    def draw(ax, T, j):
        for u, v in Q.edges():
            edge(ax, pos[u], pos[v], T)
        for v in Q:
            node(ax, pos[v], T, T["a"] if H8[v, j] > 0 else T["b"], .14, "+" if H8[v, j] > 0 else "−", 13)
        c, x, y = .22, 2.12, 2.55
        for r, s in itertools.product(range(8), repeat=2):
            ax.add_patch(Rectangle((x + s * c, y - (r + 1) * c), c * .9, c * .9, ec="none",
                                   fc=T["a"] if H8[r, s] > 0 else T["b"], alpha=1 if s == j else .3))
        ax.add_patch(Rectangle((x + j * c - .03, y - 8 * c - .03), c * .9 + .06, 8 * c + .04, fc="none", ec=T["fg"], lw=1.8))
        text(ax, 2, .38, rf"$Lv={values[j]}v$" if values[j] else "$Lv=0$", T, 18)
    return [(950, lambda ax, T, j=j: draw(ax, T, j)) for j in range(8)]


def dominated():
    """Positive integer points of xyz - x - y - z - 2 = 0."""
    f = lambda x, y, z: x * y * z - x - y - z - 2
    pts = [p for p in itertools.product(range(1, 40), repeat=3) if f(*p) == 0]
    assert len(pts) == 10 and {tuple(sorted(p)) for p in pts} == {(2, 2, 2), (1, 3, 3), (1, 2, 5)}
    # every proper principal minor of the matrix is positive, so these are arithmetical structures on K_3
    assert all(a * b > 1 for p in pts for a, b in itertools.combinations(p, 2))
    top, curves = 5.6, []
    for c in np.arange(.5, 5.6, .5):
        s = np.geomspace(1 / c + .02, top, 160)
        t = (s + c + 2) / (s * c - 1)
        ok = (t <= top) & (s <= top)
        for order in ((0, 1, 2), (2, 0, 1), (1, 2, 0)):
            P = np.stack([np.full(ok.sum(), c), s[ok], t[ok]])
            if P.shape[1] > 2:
                curves.append(P[list(order)])
    box = [(p, q) for p, q in itertools.combinations(itertools.product((0, top), repeat=3), 2)
           if sum(a != b for a, b in zip(p, q)) == 1 and 0 in [max(a, b) for a, b in zip(p, q)] * 1
           and sum(max(a, b) > 0 for a, b in zip(p, q)) == 1]
    frames = []
    for k in range(48):
        a = math.radians(45 + 38 * math.sin(2 * math.pi * k / 48))
        e = math.radians(24)

        def draw(ax, T, a=a):
            def proj(P):
                x, y, z = np.array(P, float)
                u = -math.sin(a) * x + math.cos(a) * y
                d = math.cos(a) * x + math.sin(a) * y
                return 2 + .34 * u, .98 + .34 * (math.cos(e) * z - math.sin(e) * (d - 2.2)) * .95, d
            for p, q in box:
                (x0, y0, _), (x1, y1, _) = proj(p), proj(q)
                edge(ax, (x0, y0), (x1, y1), T, T["fg"], 1.6)
            for c in curves:
                x, y, _ = proj(c)
                ax.plot(x, y, color=T["a"], lw=.9, alpha=.6, zorder=2)
            for p in sorted(pts, key=lambda p: proj(p)[2]):
                x, y, _ = proj(p)
                node(ax, (x, y), T, T["b"], .085)
            text(ax, 2, .2, "$xyz-x-y-z-2=0$", T, 16)
        frames.append((90, draw))
    return frames


def barbell():
    """A barbell partition that survives adding an edge and duplicating a vertex."""
    pos = {"r": (2, 2.2), "s": (2, 1.3), "a": (.75, 2.35), "b": (.75, 1.15), "c": (3.25, 2.35), "d": (3.25, 1.15)}
    G = nx.Graph([(x, y) for x in "rs" for y in "abcd"] + [("r", "s")])

    def check(G):
        W1, W2, R = {v for v in G if v in "abe"}, {v for v in G if v in "cd"}, {"r", "s"}
        assert not any(G.has_edge(u, v) for u in W1 for v in W2)
        assert all(len(set(G[v]) & W) != 1 for v in R for W in (W1, W2))
    G1 = G.copy()
    G1.add_edge("a", "b")
    G2 = G1.copy()
    G2.add_edges_from([("e", w) for w in G1["a"]])
    for X in (G, G1, G2):
        check(X)

    def draw(ax, T, G, parts, label="", new=(), t=1.0):
        where = dict(pos, e=lerp(pos["a"], (.3, 1.75), t))
        if parts:
            for x, c in ((.55, T["a"]), (3.35, T["b"])):
                ax.add_patch(Ellipse((x, 1.75), 1.0, 1.85, fc=c, ec="none", alpha=.16, zorder=0))
        for u, v in G.edges():
            edge(ax, where[u], where[v], T, T["c"] if frozenset((u, v)) in new else None, 3 if frozenset((u, v)) in new else 2)
        for v in G:
            color = T["fg"] if not parts or v in "rs" else T["a"] if v in "abe" else T["b"]
            node(ax, where[v], T, color, .13)
        if parts:
            for x, s, c in ((.55, "$W_1$", T["a"]), (2, "$R$", T["fg"]), (3.35, "$W_2$", T["b"])):
                text(ax, x, 2.83 if x != 2 else 2.55, s, T, 15, c)
        text(ax, 2, .35, label, T, 14)
    e1, e2 = {frozenset("ab")}, {frozenset(("e", w)) for w in G1["a"]}
    frames = [(900, lambda ax, T: draw(ax, T, G, False)),
              (1700, lambda ax, T: draw(ax, T, G, True, "barbell partition")),
              (1500, lambda ax, T: draw(ax, T, G1, True, "add an edge", e1))]
    frames += [(60, lambda ax, T, t=t: draw(ax, T, G2, True, "duplicate a vertex", e2, ease(t))) for t in (.2, .4, .6, .8)]
    return frames + [(1500, lambda ax, T: draw(ax, T, G2, True, "duplicate a vertex", e2)),
                     (2000, lambda ax, T: draw(ax, T, G2, True, "still a barbell partition"))]


def evolutive():
    """Sandpile on a grid whose neighbourhoods alternate between two shapes."""
    n, grains = 63, 5000
    g = np.zeros((n, n), int)
    g[n // 2, n // 2] = grains
    shapes = [((0, 1), (1, 0), (0, -1), (-1, 0)), ((1, 1), (1, -1), (-1, 1), (-1, -1))]
    states, step = [g.copy()], 0
    while (g >= 4).any():
        top = np.pad(g // 4, 1)
        g = g % 4 + sum(np.roll(top, s, (0, 1)) for s in shapes[step % 2])[1:-1, 1:-1]
        step += 1
        states.append(g.copy())
    assert g.max() < 4
    assert g[0].sum() + g[-1].sum() + g[:, 0].sum() + g[:, -1].sum() == 0 and g.sum() == grains  # nothing lost
    picks = sorted({round(len(states) * (i / 44) ** 1.6) for i in range(44)} | {len(states) - 1})

    def draw(ax, T, s):
        rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in T["heat"] + [T["b"]]])
        ax.imshow(rgb[np.minimum(s, 4)].astype(np.uint8), extent=(.55, 3.45, .05, 2.95), interpolation="nearest")
    return [(3000 if k == picks[-1] else 90, lambda ax, T, s=states[k]: draw(ax, T, s)) for k in picks]


def complements():
    """Two graphs with the same spectrum whose complements also share a spectrum."""
    G, K = [nx.Graph(e) for e in (
        [(0, 1), (0, 3), (0, 4), (0, 5), (1, 2), (1, 5), (2, 3), (2, 5), (3, 4), (4, 6)],
        [(0, 1), (0, 2), (0, 4), (0, 6), (1, 4), (2, 4), (2, 5), (2, 6), (3, 5), (3, 6)])]
    assert not nx.is_isomorphic(G, K)
    sides = [(G, nx.complement(G)), (K, nx.complement(K))]
    for i in (0, 1):
        assert charpoly(adj(sides[0][i])) == charpoly(adj(sides[1][i]))
    place = [ring(7, 1, 1.95, .85), ring(7, 3, 1.95, .85)]
    spectra = [np.linalg.eigvalsh(adj(sides[0][i]).astype(float)) for i in (0, 1)]

    def draw(ax, T, t):
        for (X, Y), pos in zip(sides, place):
            for Z, w, c in ((X, 1 - t, T["a"]), (Y, t, T["b"])):
                if w > 0:
                    for u, v in Z.edges():
                        edge(ax, pos[u], pos[v], T, c, 2.2, alpha=w)
            for p in pos:
                node(ax, p, T, r=.1)
        edge(ax, (.3, .48), (3.7, .48), T, lw=1.5)
        for lam in spectra[0] * (1 - t) + spectra[1] * t:
            x = 2 + lam * .42
            node(ax, (x, .48), T, T["a"] if t < .5 else T["b"], .07)
        text(ax, 2, .16, "same spectrum", T, 12)
        text(ax, 2, 1.95, "$G$" if t < .5 else r"$\overline{G}$", T, 18, T["a"] if t < .5 else T["b"])
    ts = [ease(i / 10) for i in range(1, 10)]
    return ([(2000, lambda ax, T: draw(ax, T, 0))] + [(60, lambda ax, T, t=t: draw(ax, T, t)) for t in ts] +
            [(2000, lambda ax, T: draw(ax, T, 1))] + [(60, lambda ax, T, t=t: draw(ax, T, 1 - t)) for t in ts])


def determinantal():
    """2 x 2 minors of the generalized Laplacian matrix of the paw graph."""
    x = sp.symbols("x1:5")
    G = nx.Graph([(0, 1), (0, 2), (1, 2), (2, 3)])
    M = sp.diag(*x) - sp.Matrix(adj(G))
    rows = [[f"$x_{i + 1}$" if i == j else str(M[i, j]).replace("-", "−") for j in range(4)] for i in range(4)]
    minors = [((0, 1), (0, 1)), ((0, 1), (1, 2)), ((0, 2), (1, 2)), ((1, 2), (1, 2)), ((2, 3), (0, 3)),
              ((2, 3), (2, 3)), ((0, 3), (0, 3)), ((0, 2), (2, 3))]
    value = [sp.expand(M.extract(list(r), list(c)).det()) for r, c in minors]
    assert value[-1] in (1, -1)  # so the second determinantal ideal is trivial
    pos = {0: (.3, 2.4), 1: (.3, 1.3), 2: (1.0, 1.85), 3: (1.0, 1.05)}

    def draw(ax, T, k):
        r, c = minors[k]
        unit = value[k] in (1, -1)
        for u, v in G.edges():
            edge(ax, pos[u], pos[v], T)
        for v in G:
            node(ax, pos[v], T, T["a"] if v in r + c else T["mut"], .16, str(v + 1), 13)
        hot = T["b"] if unit else T["a"]
        matrix(ax, rows, 1.6, 2.75, .52, T, 15, lambda i, j: hot if i in r and j in c else None,
               lambda i, j: T["on"] if i in r and j in c else T["fg"])
        text(ax, 2, .3, "$" + sp.latex(value[k]).replace("x_{", "x_{") + "$" + (r"  $\Rightarrow\ I_2=\langle 1\rangle$" if unit else ""),
             T, 17, hot)
    return [(2600 if k == len(minors) - 1 else 900, lambda ax, T, k=k: draw(ax, T, k)) for k in range(len(minors))]


def digraphs():
    """Distances in a directed circuit fill its distance matrix."""
    n = 5
    C = nx.cycle_graph(n, create_using=nx.DiGraph)
    D = [[nx.shortest_path_length(C, i, j) for j in range(n)] for i in range(n)]
    assert D[0] == [0, 1, 2, 3, 4] and D[1][0] == 4
    pos = ring(n, .95, 1.6, .72)

    def draw(ax, T, k, t):
        src, dist = divmod(k, n)
        for i in range(n):
            lit = (i - src) % n < dist
            arrow(ax, pos[i], pos[(i + 1) % n], T, T["a"] if lit else None, 2.8 if lit else 2, 11)
        for i in range(n):
            node(ax, pos[i], T, T["b"] if i == src else T["a"] if (i - src) % n <= dist else T["mut"], .15,
                 str((i - src) % n) if (i - src) % n <= dist else None, 13)
        shown = lambda i, j: i < src or (i == src and (j - i) % n <= dist)
        matrix(ax, [[str(D[i][j]) if shown(i, j) else "" for j in range(n)] for i in range(n)], 2.05, 2.5, .36, T, 14,
               lambda i, j: T["pale"] if i == src else None)
    return [(2200 if k == n * n - 1 else 420 if k % n == n - 1 else 190, lambda ax, T, k=k: draw(ax, T, k, 0)) for k in range(n * n)]


def two_trivial_issac():
    """Distance matrix with variables of a graph with two trivial distance ideals."""
    G = nx.Graph(TWO_TRIVIAL)
    n = len(G)
    D = [[nx.shortest_path_length(G, i, j) for j in range(n)] for i in range(n)]
    # If D + diag(x) has rank 2 at a point over a finite field, the third ideal is not trivial.
    assert any(rank_mod(np.array(D) + np.diag(x), p) <= 2 for p in (2, 3) for x in itertools.product(range(p), repeat=n))
    # The second one is trivial because G is neither complete nor complete bipartite.
    assert not nx.is_bipartite(G) and G.number_of_edges() < n * (n - 1) // 2
    pos = {0: (.3, .85), 1: (.95, .95), 2: (.95, 1.6), 3: (.5, 2.3), 4: (1.4, 2.3)}

    def draw(ax, T, src):
        shade = {0: T["b"], 1: T["a"], 2: T["c"], 3: T["fg"]}
        for u, v in G.edges():
            edge(ax, pos[u], pos[v], T, T["a"] if src in (u, v) else None, 2.8 if src in (u, v) else 2)
        for v in G:
            node(ax, pos[v], T, shade[D[src][v]], .16, str(D[src][v]) if v != src else None, 13)
        matrix(ax, [[f"$x_{i + 1}$" if i == j else str(D[i][j]) for j in range(n)] for i in range(n)], 2.05, 2.5, .36, T, 14,
               lambda i, j: shade[D[i][j]] if i == src else None, lambda i, j: T["on"] if i == src else T["fg"])
    return [(1100, lambda ax, T, s=s: draw(ax, T, s)) for s in range(n)]


TWO_TRIVIAL = [(0, 1), (1, 2), (2, 3), (2, 4), (3, 4)]


def rank_mod(M, p):
    M, r = np.array(M) % p, 0
    for c in range(M.shape[1]):
        piv = next((i for i in range(r, len(M)) if M[i, c]), None)
        if piv is None:
            continue
        M[[r, piv]] = M[[piv, r]]
        M[r] = M[r] * pow(int(M[r, c]), -1, p) % p
        for i in range(len(M)):
            if i != r:
                M[i] = (M[i] - M[i, c] * M[r]) % p
        r += 1
    return r


def odd_holes():
    """Odd holes of length at least seven are forbidden."""
    frames, sizes = [], [7, 9, 11, 13]
    for s, n in enumerate(sizes):
        pts, m = ring(n, 2, 1.75, 1.0), n // 2
        if s:
            old = ring(sizes[s - 1], 2, 1.75, 1.0)
            # the two new vertices grow out of the vertex on top
            start = [old[0]] + [old[0]] + old[1:] + [old[0]]
            for t in (.2, .4, .6, .8):
                mid = [lerp(a, b, ease(t)) for a, b in zip(start, pts)]
                frames.append((60, lambda ax, T, mid=mid: holes(ax, T, mid, -1, "")))
        for k in range(m + 1):
            frames.append((1100 if k == m else 130, lambda ax, T, pts=pts, k=k, n=n: holes(ax, T, pts, k, f"$C_{{{n}}}$")))
    return frames


def holes(ax, T, pts, k, label):
    n = len(pts)
    dist = [min(i, n - i) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        lit = max(dist[i], dist[j]) <= k
        edge(ax, pts[i], pts[j], T, T["a"] if lit else None, 3 if lit else 2)
    for i, p in enumerate(pts):
        node(ax, p, T, T["b"] if i == 0 and k >= 0 else T["a"] if dist[i] <= k else T["mut"], .15,
             str(dist[i]) if 0 < dist[i] <= k else None, 12)
    text(ax, 2, 1.75, label, T, 24)
    text(ax, 2, .25, "forbidden odd holes", T, 13)


def skirting():
    """Five triples such that every triple differs from one of them in all coordinates."""
    S = [(0, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 0), (2, 2, 2)]
    X = list(itertools.product(range(3), repeat=3))
    far = {x: {y for y in X if all(a != b for a, b in zip(x, y))} for x in X}
    assert set().union(*(far[s] for s in S)) == set(X)
    assert not any(set().union(*(far[s] for s in c)) == set(X) for c in itertools.combinations(X, 4))

    def draw(ax, T, k, fresh):
        done = set().union(*(far[s] for s in S[:k - fresh])) if k else set()
        new = far[S[k - 1]] - done if k else set()
        c = .37
        for x in X:
            px, py = .2 + x[0] * 1.25 + x[2] * c, 2.3 - x[1] * c
            color = T["b"] if fresh and x in new else T["a"] if x in done | new else T["pale"]
            if fresh == 1 and k == 1 and x not in new:
                color = T["pale"]
            ax.add_patch(Rectangle((px, py), c * .9, c * .9, fc=color, ec="none"))
            if x in S[:k]:
                ax.add_patch(Circle((px + c * .45, py + c * .45), .085, fc=T["fg"], ec=T["bg"], lw=1.5, zorder=5))
        n = len(set().union(*(far[s] for s in S[:k]))) if k else 0
        text(ax, 2, .85, f"{k} chosen,  {n} / 27", T, 16)
    frames = [(700, lambda ax, T: draw(ax, T, 0, 0))]
    for k in range(1, 6):
        frames += [(800, lambda ax, T, k=k: draw(ax, T, k, 1)), (2600 if k == 5 else 350, lambda ax, T, k=k: draw(ax, T, k, 0))]
    return frames


def annuli():
    """A simplicial annulus built from triangles, with its adjacency graph."""
    m = 8
    out, inn = ring(m, 2, 1.5, 1.4), ring(m, 2, 1.5, .68, 90 - 180 / m)
    tri = []
    for i in range(m):
        tri += [("o%d" % i, "o%d" % ((i + 1) % m), "i%d" % i), ("i%d" % i, "i%d" % ((i + 1) % m), "o%d" % ((i + 1) % m))]
    P = {**{"o%d" % i: out[i] for i in range(m)}, **{"i%d" % i: inn[i] for i in range(m)}}
    A = nx.Graph((s, t) for s, t in itertools.combinations(range(2 * m), 2) if len(set(tri[s]) & set(tri[t])) == 2)
    assert nx.is_isomorphic(A, nx.cycle_graph(2 * m))
    mid = [tuple(np.mean([P[v] for v in t], axis=0)) for t in tri]

    def draw(ax, T, k, dual, faded=False):
        for t in tri[:k]:
            ax.add_patch(Polygon([P[v] for v in t], fc=T["pale"], ec=T["mut"] if faded else T["fg"], lw=1.6, joinstyle="round"))
        for s, t in A.edges():
            if max(s, t) < dual:
                edge(ax, mid[s], mid[t], T, T["b"], 2.6, zorder=3)
        for s in range(min(dual, 2 * m)):
            node(ax, mid[s], T, T["b"], .075)
    n = 2 * m
    return ([(130, lambda ax, T, k=k: draw(ax, T, k, 0)) for k in range(1, n)] + [(700, lambda ax, T: draw(ax, T, n, 0))] +
            [(90, lambda ax, T, k=k: draw(ax, T, n, k)) for k in range(1, n)] +
            [(1300, lambda ax, T: draw(ax, T, n, n)), (1700, lambda ax, T: draw(ax, T, n, n, True))])


def two_matrices():
    """Adjacency spectra agree, Laplacian spectra do not."""
    G = nx.Graph([(0, 1), (1, 4), (1, 5), (2, 3), (2, 4), (2, 5), (4, 5)])
    K = nx.Graph([(0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (2, 3), (4, 5)])
    assert charpoly(adj(G)) == charpoly(adj(K)) and charpoly(lap(G)) != charpoly(lap(K))
    pG, pK = layout(G, .3, 1.75, 1.75, 2.75), layout(K, 2.35, 3.7, 1.75, 2.75)
    spec = [[np.linalg.eigvalsh(f(X).astype(float)) for X in (G, K)] for f in (adj, lap)]

    def draw(ax, T, row, t):
        for X, pos, c in ((G, pG, T["a"]), (K, pK, T["b"])):
            for u, v in X.edges():
                edge(ax, pos[u], pos[v], T)
            for v in X:
                node(ax, pos[v], T, c, .1)
        for i, (y, name) in enumerate(((1.1, "$A$"), (.45, "$L$"))):
            if i > row:
                continue
            s = t if i == row else 1
            text(ax, .22, y, name, T, 17)
            edge(ax, (.5, y), (3.8, y), T, lw=1.5)
            for vals, pos, c, up in zip(spec[i], (pG, pK), (T["a"], T["b"]), (.075, -.075)):
                for v, lam in zip(sorted(pos), vals):
                    x = .7 + (lam + (2.2 if i == 0 else 0)) * (.6 if i == 0 else .5)
                    node(ax, lerp(pos[v], (x, y + up), s), T, c, .07)
        if t == 1:
            text(ax, 3.45, 1.1 + .28, "same", T, 13)
            if row == 1:
                text(ax, 3.45, .45 + .3, "different", T, 13)
    ts = [ease(i / 10) for i in range(1, 10)]
    return ([(600, lambda ax, T: draw(ax, T, -1, 0))] + [(60, lambda ax, T, t=t: draw(ax, T, 0, t)) for t in ts] +
            [(1500, lambda ax, T: draw(ax, T, 0, 1))] + [(60, lambda ax, T, t=t: draw(ax, T, 1, t)) for t in ts] +
            [(2800, lambda ax, T: draw(ax, T, 1, 1))])


ANIMATIONS = {
    "few-trivial-ideals": few_trivial, "outerplanar-sandpile": outerplanar, "sandpile-generators": generators,
    "arithmetical-structures": arithmetical, "zero-forcing": zero_forcing, "hadamard": hadamard,
    "dominated-polynomials": dominated, "barbell-partition": barbell, "evolutive-sandpiles": evolutive,
    "graphs-and-complements": complements, "determinantal-ideals": determinantal, "distance-digraphs": digraphs,
    "distance-matrix": two_trivial_issac, "odd-holes": odd_holes, "skirting": skirting,
    "simplicial-annulus": annuli, "two-matrices": two_matrices,
}


# --------------------------------------------------------------------- output

def render(draw, T):
    fig = plt.figure(figsize=(W, H), dpi=100, facecolor=T["bg"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_aspect("equal", adjustable="box")
    draw(ax, T)
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=T["bg"])
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def make(name):
    frames = ANIMATIONS[name]()
    for theme, T in (("light", LIGHT), ("dark", DARK)):
        images = [render(draw, T) for _, draw in frames]
        # one palette for all frames, so that colours do not flicker
        some = images[::max(1, len(images) // 12)] + images[-1:]
        strip = Image.new("RGB", (some[0].width, some[0].height * len(some)))
        for i, im in enumerate(some):
            strip.paste(im, (0, i * im.height))
        palette = strip.quantize(64, method=Image.Quantize.MEDIANCUT)
        # keep the background exactly equal to the page's
        bg, colors = matplotlib.colors.to_rgb(T["bg"]), palette.getpalette()[:192]
        bg = [round(255 * c) for c in bg]
        near = min(range(len(colors) // 3), key=lambda i: sum((colors[3 * i + j] - bg[j]) ** 2 for j in range(3)))
        colors[3 * near:3 * near + 3] = bg
        palette.putpalette(colors)
        small = []
        for im in images:
            index = np.array(im.quantize(palette=palette, dither=Image.Dither.NONE))
            index[(np.array(im) == bg).all(axis=2)] = near
            small.append(Image.fromarray(index, "P"))
            small[-1].putpalette(colors)
        path = os.path.join(OUT, f"{name}-{theme}")
        small[0].save(path + ".gif", save_all=True, append_images=small[1:], loop=0,
                      duration=[ms for ms, _ in frames], optimize=False, disposal=1)
        still = max(range(len(frames)), key=lambda i: (frames[i][0], i))  # the frame shown longest
        small[still].save(path + ".png", optimize=True)
    print(f"{name}: {len(frames)} frames, {sum(ms for ms, _ in frames) / 1000:.1f} s, "
          f"{os.path.getsize(path + '.gif') // 1024} KB")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or ANIMATIONS:
        make(name)
