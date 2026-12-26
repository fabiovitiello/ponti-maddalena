"""Terreno, mare, edifici, strada e ponti -> output/scena.npz + output/foto.jpg (metri, origine O, Z = quota sul mare)."""
import heapq, json, pathlib
import numpy as np, tifffile, shapely
from PIL import Image
from pyproj import Transformer
from scipy import ndimage as ndi
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

R = pathlib.Path(__file__).resolve().parent.parent; D, OUT = R / "data", R / "output"; OUT.mkdir(exist_ok=True)
X0, Y0, X1, Y1 = 531700, 4558400, 535700, 4563200
OX, OY = 533700, 4560800
UTM = Transformer.from_crs(4326, 32632, always_xy=True); LL = Transformer.from_crs(32632, 4326, always_xy=True)
rng = np.random.default_rng(7)

# ------------------------------------------------------------ raccoglitore di maglie, una per materiale
M = {}
def add(mat, V, F):
    V, F = np.asarray(V, float).reshape(-1, 3), np.asarray(F, int).reshape(-1, 3)
    m = M.setdefault(mat, [[], [], 0]); m[0].append(V); m[1].append(F + m[2]); m[2] += len(V)
def quads(q): q = np.asarray(q).reshape(-1, 4); return np.vstack([q[:, :3], q[:, [0, 2, 3]]])
def spazzata(mat, S, tappi=True):
    """S: (n sezioni, k punti, 3), sezione chiusa percorsa in senso antiorario vista da chi avanza al contrario."""
    S = np.asarray(S, float); n, k = S.shape[:2]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(k), indexing="ij"); j2 = (j + 1) % k
    F = [quads(np.stack([i * k + j, i * k + j2, (i + 1) * k + j2, (i + 1) * k + j], -1))]
    if tappi:
        t = np.array([(0, a + 1, a) for a in range(1, k - 1)]); F += [t, t[:, ::-1] + (n - 1) * k]
    add(mat, S.reshape(-1, 3), np.vstack(F))
def tubo(mat, p, q, r, k=6, r2=None):
    p, q = np.asarray(p, float), np.asarray(q, float); d = q - p; d /= np.linalg.norm(d)
    a = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); a /= np.linalg.norm(a); b = np.cross(d, a)
    t = np.arange(k) * 2 * np.pi / k; c = np.cos(t)[:, None] * a + np.sin(t)[:, None] * b
    spazzata(mat, [p + c * r, q + c * (r if r2 is None else r2)])
def nastro(mat, A, B):
    n = len(A); i = np.arange(n - 1)
    add(mat, np.vstack([A, B]), quads(np.stack([i, i + n, i + n + 1, i + 1], -1)))

# ------------------------------------------------------------ quote e coste
dem = tifffile.imread(D / "cop30_N41_E009.tif").astype(np.float32); NY, NX = dem.shape
def cop(x, y, ordine=1, a=dem):
    lo, la = LL.transform(x, y)
    return ndi.map_coordinates(a, [(42 - la) * NY - .5, (lo - 9) * NX - .5], order=ordine, mode="nearest")
righe = [LineString([UTM.transform(g["lon"], g["lat"]) for g in e["geometry"]])
         for e in json.load(open(D / "coste.json", encoding="utf8"))["elements"]]
bb = box(X0 - 500, Y0 - 500, X1 + 500, Y1 + 500)
facce = polygonize(unary_union([l.intersection(bb) for l in righe] + [bb.exterior]))
terra = []
for p in facce:
    c = p.representative_point(); bx = p.bounds
    gx, gy = np.meshgrid(np.linspace(bx[0], bx[2], 40), np.linspace(bx[1], bx[3], 40))
    ok = shapely.contains_xy(p, gx, gy)
    f = (cop(gx[ok], gy[ok], 0) != 0).mean() if ok.any() else 1
    if f > .4 or p.area < 3000: terra.append(p)
terra = unary_union(terra); shapely.prepare(terra)
C = 5.0
gx = np.arange(X0, X1 + 1, C); gy = np.arange(Y1, Y0 - 1, -C); GX, GY = np.meshgrid(gx, gy)
T = shapely.contains_xy(terra, GX, GY)
dt = ndi.distance_transform_edt(T) * C; dm = ndi.distance_transform_edt(~T) * C
liscio = ndi.gaussian_filter(ndi.minimum_filter(dem, 3), 1.0) * .6 + ndi.gaussian_filter(dem, .8) * .4
H = cop(GX, GY, 3, liscio)
H = np.where(T, np.minimum(np.maximum(H, .9 + np.minimum(dt, 30) * .02), 1.0 + dt * .45), -.35 * dm)

# ------------------------------------------------------------ tracciati dei ponti
class Ponte:
    def __init__(s, a, b, za, zb, zm):
        s.a, b = np.array(a, float), np.array(b, float); s.L = np.hypot(*(b - s.a)); s.u = (b - s.a) / s.L
        s.n = np.array([s.u[1], -s.u[0]]); s.za, s.zb, s.c = za, zb, zm - (za + zb) / 2
    def z(s, d): t = np.asarray(d) / s.L; return s.za * (1 - t) + s.zb * t + 4 * s.c * t * (1 - t)
    def p(s, d, n=0., dz=0.):
        d, n, dz = np.broadcast_arrays(np.asarray(d, float), n, dz)
        xy = s.a + d[..., None] * s.u + n[..., None] * s.n
        return np.concatenate([xy, (s.z(d) + dz)[..., None]], -1)
    def q(s, d, n, z): xy = s.a + d * s.u + n * s.n; return np.array([xy[0], xy[1], z])
def quota(x, y):
    r = ndi.map_coordinates(H, [np.atleast_1d(Y1 - np.asarray(y)) / C, np.atleast_1d(np.asarray(x) - X0) / C], order=1, mode="nearest")
    return r if np.ndim(x) else float(r[0])
u = np.array([660, 1060.]); u /= np.hypot(*u)
a0 = np.array([532980, 4558940]) - 150 * u; a1 = np.array([533640, 4560000]) + 220 * u
A = Ponte(a0, a1, float(quota(*a0)) + 1.2, float(quota(*a1)) + 1.2, 38)
b0, b1 = np.array([534566, 4561762.]), np.array([534500, 4562655.])
B = Ponte(b0, b1, float(quota(*b0)) + 1.0, 3.2, 18)
print("A %.0f m, quote %.1f/%.1f; B %.0f m, quote %.1f/%.1f" % (A.L, A.za, A.zb, B.L, B.za, B.zb))

# ------------------------------------------------------------ strade: grafo OSM e collegamento fra i ponti
vie = [e for e in json.load(open(D / "strade.json", encoding="utf8"))["elements"] if "geometry" in e]
G, tipo = {}, {}
for e in vie:
    pts = [tuple(np.round(UTM.transform(g["lon"], g["lat"]), 1)) for g in e["geometry"]]
    k = e["tags"]["highway"]
    for p, q in zip(pts, pts[1:]):
        w = np.hypot(p[0] - q[0], p[1] - q[1]); peso = w * (1.6 if k in ("path", "footway", "steps") else 1)
        G.setdefault(p, []).append((q, peso)); G.setdefault(q, []).append((p, peso))
        if k not in ("path", "footway", "steps", "track"): tipo[p] = tipo[q] = 1
nodi = np.array(list(G))
def vicino(p, filtro=None):
    n = nodi if filtro is None else np.array([q for q in G if filtro(q)])
    return tuple(n[np.argmin(np.hypot(*(n - p).T))])
def cammino(p, q):
    d, prima, coda = {p: 0}, {}, [(0, p)]
    while coda:
        c, x = heapq.heappop(coda)
        if x == q: break
        if c > d[x]: continue
        for y, w in G[x]:
            if c + w < d.get(y, 1e18): d[y] = c + w; prima[y] = x; heapq.heappush(coda, (c + w, y))
    r = [q]
    while r[-1] != p: r.append(prima[r[-1]])
    return r[::-1]
def curva(pts, passo=8., giri=3):
    P = np.array(pts, float)
    l = LineString(P).simplify(6); P = np.array(l.coords)
    for _ in range(giri):
        P = np.vstack([P[:1], np.stack([P[:-1] * .75 + P[1:] * .25, P[:-1] * .25 + P[1:] * .75], 1).reshape(-1, 2), P[-1:]])
    l = LineString(P); n = max(int(l.length / passo), 2); return np.array([l.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, n + 1)])
fine_a, ini_b = a1 + 45 * A.u, b0 - 40 * B.u
n1, n2 = vicino(fine_a + 40 * A.u), vicino(ini_b)
via_isola = cammino(n1, n2)
# lascia la pista quando il ponte e' vicino e ben allineato, senza tornare indietro
taglio = next(i for i, p in enumerate(via_isola) if (ini_b - p) @ B.u > 0 and np.hypot(*(ini_b - p)) < 190)
via_isola = via_isola[:taglio + 1]
isola = curva([a1, fine_a] + via_isola + [ini_b, b0])
ini_a = a0 - 35 * A.u
palau = curva([vicino(ini_a - 25 * A.u, lambda q: q in tipo), ini_a, a0])
chiara = curva([b1, vicino(b1 + 12 * B.u, lambda q: q in tipo)], 4)
print("strada isola %.0f m, raccordo Palau %.0f m, raccordo Punta Chiara %.0f m" % tuple(LineString(p).length for p in (isola, palau, chiara)))
nuove = []
for P, za, zb, w in ((isola, A.zb, B.za, 4.5), (palau, None, A.za, 4.5), (chiara, B.zb, None, 4.0)):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; z = quota(*P.T) + .5
    z = ndi.gaussian_filter1d(z, 5, mode="nearest") if len(z) > 8 else z
    for zz, dd in ((za, d), (zb, d[-1] - d)):
        if zz is not None: k = np.clip(1 - dd / max(min(90, d[-1]), 1), 0, 1); k = k * k * (3 - 2 * k); z = z * (1 - k) + zz * k
    nuove.append((P, z, w))
    # spiana il terreno sotto la strada
    fitti = np.array([LineString(P).interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, int(d[-1] / 2) + 2)])
    zf = np.interp(np.linspace(0, d[-1], len(fitti)), d, z)
    I = np.full(H.shape, True); ZR = np.zeros(H.shape)
    r, c = ((Y1 - fitti[:, 1]) / C).round().astype(int), ((fitti[:, 0] - X0) / C).round().astype(int)
    ZR[r, c] = zf; I[r, c] = False
    dd, (ri, ci) = ndi.distance_transform_edt(I, return_indices=True); dd = dd * C
    k = np.clip((dd - 9) / 16, 0, 1); k = k * k * (3 - 2 * k)
    H = np.where(T & (dd < 25), (ZR[ri, ci] - .35) * (1 - k) + H * k, H)
def lato(P):
    t = np.gradient(P, axis=0); t /= np.hypot(*t.T)[:, None]; return np.stack([t[:, 1], -t[:, 0]], 1)
def striscia(mat, P, z, n, a, b, dz=0.): nastro(mat, np.c_[P + n * a, z + dz], np.c_[P + n * b, z + dz])
for P, z, w in nuove:
    n = lato(P); striscia("asfalto", P, z, n, -w, w)
    for s in (-1, 1): striscia("righe", P, z, n, s * (w - .55) - .1, s * (w - .55) + .1, .04)
    m = len(P)
    for i in range(0, m - 1, 2): striscia("righe", P[i:i+2], z[i:i+2], n[i:i+2], -.1, .1, .04)
# il terreno non deve spuntare sopra gli impalcati
for br, hw in ((A, 9), (B, 7)):
    dx, dy = GX - br.a[0], GY - br.a[1]; s = dx * br.u[0] + dy * br.u[1]; n = np.abs(dx * br.n[0] + dy * br.n[1])
    q = (s > 0) & (s < br.L) & (n < hw + 8); H = np.where(q, np.minimum(H, br.z(np.clip(s, 0, br.L)) - .6), H)

# ------------------------------------------------------------ ponti
def impalcato(br, sez, passo=10.):
    d = np.linspace(0, br.L, int(br.L / passo) + 1); return d, np.stack([br.p(d, n, z) for n, z in sez], 1)
def lungo(mat, br, a, b, dz, passo=10.):
    d = np.linspace(0, br.L, int(br.L / passo) + 1); nastro(mat, br.p(d, a, dz), br.p(d, b, dz))
def barra(mat, br, n0, n1, z0, z1, d0=0, d1=None):
    d = np.linspace(d0, br.L if d1 is None else d1, int(br.L / 10) + 1)
    spazzata(mat, np.stack([br.p(d, n0, z0), br.p(d, n1, z0), br.p(d, n1, z1), br.p(d, n0, z1)], 1))
def arredo(br, strada, bordo):
    lungo("asfalto", br, -strada, strada, .03)
    for s in (-1, 1):
        a, b = sorted((s * (strada + .45), s * (bordo - .25))); lungo("ciclabile", br, a, b, .05)
        lungo("righe", br, s * (strada - .5) - .1, s * (strada - .5) + .1, .06)
        barra("acciaio", br, *sorted((s * (strada + .1), s * (strada + .35))), .02, .8)
        for h in (.55, 1.25): barra("acciaio", br, *sorted((s * (bordo - .12), s * (bordo - .04))), h - .05, h + .05)
        for d in np.arange(2, br.L, 4.): barra2(br, d, s * (bordo - .08), .05, 0, 1.25)
        for d in np.arange(20 + 10 * (s > 0), br.L - 5, 40.):
            n = s * (strada + .22); tubo("lampioni", br.p(d, n), br.p(d, n, 8.5), .11, 6, .07)
            tubo("lampioni", br.p(d, n, 8.5), br.p(d, n - s * 2.2, 8.9), .06, 5); tubo("luci", br.p(d, n - s * 1.4, 8.72), br.p(d, n - s * 2.3, 8.86), .13, 6)
    for d in np.arange(3, br.L - 4, 9.): nastro("righe", br.p([d, d + 3.], -.09, .06), br.p([d, d + 3.], .09, .06))
def barra2(br, d, n, r, z0, z1):
    spazzata("acciaio", [[br.p(d + i, n + j, z) for i, j in ((-r, -r), (r, -r), (r, r), (-r, r))][::-1] for z in (z0, z1)], False)
def blocco(mat, br, d, n, z0, z1, a, b, a2=None, b2=None, k=16):
    """pilastro a pianta arrotondata; a = lungo il ponte, b = trasversale"""
    t = np.arange(k) * 2 * np.pi / k; c, s = np.cos(t), np.sin(t); e = .55
    X, Y = np.sign(c) * np.abs(c) ** e, np.sign(s) * np.abs(s) ** e
    S = [[br.q(d + x * aa / 2, n + y * bb / 2, z) for x, y in zip(X, Y)][::-1] for z, aa, bb in ((z0, a, b), (z1, a2 or a, b2 or b))]
    spazzata(mat, S)
def suolo(br, d): x, y = br.a + d * br.u; return float(quota(x, y))
def pile(br, dove, sotto, larg):
    for d in dove:
        g = suolo(br, d); z = float(br.z(d)) - sotto
        if z - g < 2.5: continue
        if g < 0: blocco("calcestruzzo", br, d, 0, -4, 2.2, 7, larg + 3)
        blocco("calcestruzzo", br, d, 0, max(g - 3, -4), z - 1.6, 2.6, larg * .62); blocco("calcestruzzo", br, d, 0, z - 1.8, z + .1, 2.6, larg * .62, 3.2, larg)
def spalla(br, d0, d1, w):
    P = []
    for d in np.linspace(d0, d1, 6): P.append([br.q(d, n, z) for n, z in ((-w, float(br.z(d)) - .4), (w, float(br.z(d)) - .4), (w, suolo(br, d) - 3), (-w, suolo(br, d) - 3))][::-1])
    spazzata("granito", P)

# A - strallato
d, S = impalcato(A, [(-9, 0), (-9, -.6), (-5, -2.8), (5, -2.8), (9, -.6), (9, 0)]); spazzata("impalcato", S); arredo(A, 4.6, 9)
TA = (A.L / 2 - 260, A.L / 2 + 260); LAT = 240
def gamba(br, d, p0, p1, l0, l1):   # da (n,z) a (n,z), sezione rettangolare smussata
    S = []
    for (n, z), (a, b) in ((p0, l0), (p1, l1)):
        c = .5; S.append([br.q(d + x, n + y, z) for x, y in ((-a+c, -b), (a-c, -b), (a, -b+c), (a, b-c), (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c))][::-1])
    spazzata("torri", S)
for t in TA:
    zi = float(A.z(t)); blocco("calcestruzzo", A, t, 0, -5, 4, 18, 36)
    for s in (-1, 1):
        gamba(A, t, (s * 9.5, 3.5), (s * 12.6, zi), (3.4, 2.1), (3., 1.7)); gamba(A, t, (s * 12.6, zi), (s * 1.5, zi + 66), (3., 1.7), (2.6, 1.6))
    gamba(A, t, (0, zi + 63), (0, zi + 116), (2.6, 3.1), (2.0, 1.9))
    spazzata("torri", [[A.q(t + x, n, z) for x, z in ((-2, zi - 3), (2, zi - 3), (2, zi - 6), (-2, zi - 6))][::-1] for n in (-12.4, 12.4)][::-1])
    tubo("luci_rosse", A.q(t, 0, zi + 116), A.q(t, 0, zi + 117.5), .5)
    for v in (-1, 1):
        for k in range(12):
            q = 20 + k * (LAT - 20) / 11 if (v < 0) == (t == TA[0]) else 20 + k * 20.9
            for s in (-1, 1): tubo("stralli", A.q(t, s * .9, zi + 70 + k * 3.8), A.p(t + v * q, s * 8.6, .1), .15, 6)
pile(A, np.r_[TA[0] - LAT - np.arange(0, 6) * 55, TA[1] + LAT + np.arange(0, 6) * 55].clip(8, A.L - 8), 2.8, 12)
spalla(A, 0, 26, 8.6); spalla(A, A.L - 26, A.L, 8.6)

# B - arco
d, S = impalcato(B, [(-7, 0), (-7, -.6), (-4, -2.2), (4, -2.2), (7, -.6), (7, 0)]); spazzata("impalcato", S); arredo(B, 3.9, 7)
c0, LU, FR = 392., 240., 44.
s0, s1 = c0 - LU / 2, c0 + LU / 2
t = np.linspace(0, 1, 41); fz = 4 * FR * t * (1 - t); dd = s0 + LU * t
costa = {}
for s in (-1, 1):
    n = s * (7.9 - 4.2 * fz / FR); base = np.linspace(float(B.z(s0)), float(B.z(s1)), 41) - 1.
    asse = np.array([B.q(a, b, z) for a, b, z in zip(dd, n, base + fz)]); costa[s] = asse
    h = 1.9 - .5 * fz / FR; S = []
    tg = np.gradient(asse, axis=0); tg /= np.linalg.norm(tg, axis=1)[:, None]; nn = np.array([*B.n, 0]); up = np.cross(nn, tg)
    for i in range(41): S.append([asse[i] + nn * x * .75 + up[i] * y * h[i] / 1.5 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    spazzata("arco", S)
    for i in range(3, 38):
        for v in (-9, 9):
            q = dd[i] + v
            if s0 + 6 < q < s1 - 6: tubo("stralli", asse[i], B.p(q, s * 6.8, .1), .07, 5)
for i in range(8, 33, 4): tubo("arco", costa[-1][i], costa[1][i], .55, 8)
for q in (s0, s1):
    blocco("calcestruzzo", B, q, 0, -5, 3, 12, 24)
    for s in (-1, 1): blocco("calcestruzzo", B, q, s * 6.6, 0, float(B.z(q)) - 1.4, 4, 3.6, 3.4, 3.)
    blocco("calcestruzzo", B, q, 0, float(B.z(q)) - 4.2, float(B.z(q)) - 2.1, 3, 15)
pile(B, np.r_[s0 - np.arange(1, 6) * 42, s1 + np.arange(1, 9) * 42].clip(8, B.L - 8), 2.2, 9)
spalla(B, 0, 22, 6.6); spalla(B, B.L - 45, B.L, 6.6)

# traffico, per dare la scala
def auto(br, d, corsia, col, lung=4.4, alt=1.5, larg=1.8):
    def scatola(mat, d0, d1, z0, z1, w0, w1, r=0):
        spazzata(mat, [[br.p(a, corsia + n, z) for a, n in ((d0+q, -w), (d1-q, -w), (d1-q, w), (d0+q, w))][::-1] for z, w, q in ((z0, w0, 0), (z1, w1, r))])
    if alt > 2.5: scatola(col, d, d + lung * .8, .6, alt, larg/2, larg/2); scatola("auto_bianca", d + lung * .82, d + lung, .5, alt * .8, larg/2, larg/2); return
    scatola(col, d, d + lung, .3, .85, larg/2, larg/2); scatola("vetri", d + .7, d + lung - 1.0, .85, alt, larg/2 - .05, larg/2 - .3, .5)
for br, c in ((A, 2.2), (B, 1.9)):
    for v in (-1, 1):
        d = 30.
        while d < br.L - 25:
            q = rng.random(); auto(br, d, v * c, *(("auto_bianca", 11, 3.4, 2.4) if q < .1 else (rng.choice(["auto_rossa", "auto_bianca", "auto_blu", "auto_grigia"]),)))
            d += rng.uniform(35, 120)
def scafo(x, y, ang, L, W, z, mat, livelli=()):
    c, s = np.cos(ang), np.sin(ang); f = np.array([(-.5, -.42), (.2, -.5), (.38, -.33), (.5, 0), (.38, .33), (.2, .5), (-.5, .42)])
    def anello(sc, zz, sp=0): P = f * [L, W] * sc + [sp, 0]; return np.c_[x + P[:, 0]*c - P[:, 1]*s, y + P[:, 0]*s + P[:, 1]*c, np.full(7, zz)][::-1]
    spazzata(mat, [anello(np.array([.95, .85]), -1), anello(np.array([1, 1]), z)])
    for (z0, z1, sl, sw, sp, m) in livelli: spazzata(m, [anello(np.array([sl, sw]), z0, sp), anello(np.array([sl * .97, sw]), z1, sp)])
scafo(532760, 4560350, 1.12, 88, 16, 6, "nave_blu", [(6, 9.5, .9, .95, -2, "auto_bianca"), (9.5, 12.5, .6, .85, -4, "auto_bianca"), (12.5, 15, .16, .7, 14, "vetri"), (12.5, 17, .08, .25, -16, "auto_rossa")])
for x, y, a in ((533300, 4559300, .4), (533750, 4559450, 2.2), (534250, 4562250, .2), (534850, 4562080, 2.8), (533000, 4561300, 1.), (532400, 4560300, 2.), (534900, 4559150, .7)):
    scafo(x, y, a, 13, 4, 1.4, "auto_bianca"); tubo("lampioni", (x, y, 1), (x, y, 14), .09)
    q = np.array([np.cos(a), np.sin(a)]); add("vele", [(x+q[0]*.3, y+q[1]*.3, 13.5), (x+q[0]*.3, y+q[1]*.3, 2), (x+q[0]*6, y+q[1]*6, 1.8), (x-q[0]*.3, y-q[1]*.3, 13), (x-q[0]*.3, y-q[1]*.3, 2.6), (x-q[0]*5, y-q[1]*5, 2.6)], [(0, 1, 2), (3, 4, 5)])

# ------------------------------------------------------------ edifici
def alt_ed(t, a):
    if "building:levels" in t:
        try: return float(t["building:levels"]) * 3.1 + .6
        except ValueError: pass
    f = dict(church=13, chapel=7, ruins=2.5, roof=3, garage=3, garages=3, shed=2.5, hut=2.5, kiosk=3, industrial=7, warehouse=7, school=9, hospital=12, public=10, bunker=2)
    return f.get(t.get("building"), 3.3 if a < 40 else 6.2 if a < 110 else 8.5 if a < 300 else 10.5)
via = unary_union([LineString([A.a, a1]).buffer(11), LineString([B.a, b1]).buffer(9)] + [LineString(p).buffer(7) for p, _, _ in nuove])
nb = tolti = 0; riq = box(X0 + 5, Y0 + 5, X1 - 5, Y1 - 5)
for e in json.load(open(D / "buildings.json", encoding="utf8"))["elements"]:
    an = [e["geometry"]] if "geometry" in e else [m["geometry"] for m in e.get("members", []) if m.get("role") == "outer" and "geometry" in m]
    for g in an:
        if len(g) < 4: continue
        p = Polygon([UTM.transform(q["lon"], q["lat"]) for q in g])
        if not p.is_valid: p = p.buffer(0)
        if p.geom_type != "Polygon" or p.area < 12 or not riq.contains(p): continue
        if p.intersects(via): tolti += 1; continue
        p = shapely.geometry.polygon.orient(Polygon(p.exterior).simplify(.3)); c = np.array(p.exterior.coords)[:-1]; n = len(c)
        q = quota(*c.T); z0, z1 = q.min() - 1, max(q.mean(), .8) + alt_ed(e.get("tags", {}), p.area) * rng.uniform(.9, 1.12)
        i = np.arange(n); j = (i + 1) % n
        add(f"muro_{rng.choice(5, p=[.34, .24, .18, .14, .10])}", np.vstack([np.c_[c, np.full(n, z0)], np.c_[c, np.full(n, z1)]]), quads(np.stack([i, j, j + n, i + n], -1)))
        tr = [t for t in shapely.constrained_delaunay_triangles(p).geoms]
        v = np.array([np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3] for t in tr])
        add("tetti", np.c_[v.reshape(-1, 2), np.full(len(v) * 3, z1)], np.arange(len(v) * 3)); nb += 1
print("edifici", nb, "tolti sotto i ponti", tolti)

# ------------------------------------------------------------ terreno (solo celle emerse e battigia), contorno lontano
def griglia(nome, X, Y, Z, tieni):
    ny, nx = Z.shape; idx = np.arange(ny * nx).reshape(ny, nx)
    q = tieni[:-1, :-1] | tieni[1:, :-1] | tieni[:-1, 1:] | tieni[1:, 1:]
    F = quads(np.stack([idx[:-1, :-1][q], idx[1:, :-1][q], idx[1:, 1:][q], idx[:-1, 1:][q]], -1))
    us, inv = np.unique(F, return_inverse=True); add(nome, np.stack([X, Y, Z], -1).reshape(-1, 3)[us], inv.reshape(-1, 3))
griglia("terreno", GX, GY, H, H > 0)
griglia("terreno_web", GX[::2, ::2], GY[::2, ::2], H[::2, ::2] , H[::2, ::2] > 0)
lx = np.arange(X0 - 12000, X1 + 12001, 50.); ly = np.arange(Y1 + 12000, Y0 - 12001, -50.); FX, FY = np.meshgrid(lx, ly)
FZ = cop(FX, FY); dentro = (FX > X0) & (FX < X1) & (FY > Y0) & (FY < Y1)
FZ = np.where(FZ < .3, -6, FZ); FZ[(FX > X0 - 1) & (FX < X1 + 1) & (FY > Y0 - 1) & (FY < Y1 + 1) & dentro] = -30
griglia("lontano", FX, FY, FZ, (FZ > .3) & ~dentro)

# ------------------------------------------------------------ foto: mare al largo uniforme (via le macchie di sole)
W = Image.new("RGB", (6400, 7680))
for i in range(4):
    for j in range(5): W.paste(Image.open(D / "tasselli" / f"foto_{i}_{j}.jpg"), (i * 1600, j * 1536))
FOTO = np.array(W); fondo = np.array([14, 44, 66.])
sm = lambda x, a, b: (lambda k: k * k * (3 - 2 * k))(np.clip((x - a) / (b - a), 0, 1))
grandi = unary_union([p for p in terra.geoms if p.area > 4000]); dg = ndi.distance_transform_edt(~shapely.contains_xy(grandi, GX, GY)) * C
pic = np.asarray(Image.fromarray(FOTO).resize((801, 961), Image.BOX)).astype(float)
sat = ndi.gaussian_filter(1 - pic.min(2) / np.maximum(pic.max(2), 1), 3)
blu = ndi.gaussian_filter(pic[..., 2] - pic[..., 1], 3)
riflesso = np.clip((.66 - sat) / .2, 0, 1) * np.clip((blu - 1) / 6, 0, 1) * sm(dm, 6, 40)          # chiazze di sole: grigie, lontane dalla riva
K = np.maximum(np.minimum(sm(dg, 50, 200), sm(dm, 4, 22)), riflesso)
K = Image.fromarray(ndi.gaussian_filter(K, 1.5).astype(np.float32)).resize((6400, 7680), Image.BILINEAR)
for r in range(0, 7680, 256):
    k = np.asarray(K.crop((0, r, 6400, r + 256)))[..., None]
    FOTO[r:r+256] = (FOTO[r:r+256] * (1 - k) + fondo * k).astype(np.uint8)
im = Image.fromarray(FOTO); im.save(OUT / "foto.jpg", quality=88); im.resize((3200, 3840), Image.LANCZOS).save(OUT / "foto_web.jpg", quality=80)

# contorno: 28,8 km a 8 m per pixel; dove l'ortofoto manca ripete un tratto di macchia della terraferma
L = np.array(Image.open(D / "tasselli" / "largo.png").convert("RGB")); pezza = L[1420:1620, 920:1110]
pezza = np.concatenate([pezza, pezza[::-1]]); pezza = np.concatenate([pezza, pezza[:, ::-1]], 1)
F_ = np.tile(pezza, (10, 10, 1))[:3600, :3600].copy(); buco = ndi.binary_dilation(L.min(2) > 235, iterations=1) & (ndi.uniform_filter((L.min(2) > 235).astype(np.float32), 9) > .5)
F_[800:2800, 800:2800][~buco] = L[~buco]
Image.fromarray(F_).save(OUT / "largo.jpg", quality=85); Image.fromarray(F_).resize((1800, 1800), Image.LANCZOS).save(OUT / "largo_web.jpg", quality=75)

ris = {}
for k, (v, f, _) in M.items():
    v = np.vstack(v); ris["V_" + k] = (v - [OX, OY, 0]).astype(np.float32); ris["F_" + k] = np.vstack(f).astype(np.int32)
np.savez_compressed(OUT / "scena.npz", **ris)
print({k[2:]: len(v) for k, v in ris.items() if k[0] == "F"})
giro = [A.p(np.linspace(0, A.L, 80), 2.2), np.c_[isola + lato(isola) * 2.2, nuove[0][1]][1:-1], B.p(np.linspace(0, B.L, 50), 1.9)]
giro = np.round(np.vstack(giro) - [OX, OY, 0], 1).tolist()
json.dump(dict(giro=giro, A=[*(A.a - [OX, OY]), *A.u, A.L, A.za, A.zb, A.c], B=[*(B.a - [OX, OY]), *B.u, B.L, B.za, B.zb, B.c]), open(OUT / "ponti.json", "w"))
