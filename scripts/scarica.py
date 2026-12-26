"""Scarica ortofoto 2022 (Regione Sardegna, CC BY 4.0), quote Copernicus GLO-30, coste/strade/edifici OpenStreetMap. Riprende da dove si era fermato."""
import pathlib, sys, time, requests
from concurrent.futures import ThreadPoolExecutor
D = pathlib.Path(__file__).resolve().parent.parent / "data" / "tasselli"; D.mkdir(parents=True, exist_ok=True)
X0, Y0, X1, Y1 = 531700, 4558400, 535700, 4563200      # riquadro UTM 32N
U = "https://webgis.regione.sardegna.it/geoserverraster/ows"
lavori = []
for i in range(4):
    for j in range(5):
        b = (X0 + i * 1000, Y1 - (j + 1) * 960, X0 + (i + 1) * 1000, Y1 - j * 960)
        lavori.append((f"foto_{i}_{j}.jpg", dict(service="WMS", version="1.1.1", request="GetMap", styles="",
            layers="raster:Mosaico_ortofoto_costa_2022", srs="EPSG:32632", bbox="%d,%d,%d,%d" % b,
            width=1600, height=1536, format="image/jpeg", bgcolor="0xFF00FF")))
def uno(l):
    f = D / l[0]
    if f.exists(): return
    for t in range(3):
        try:
            r = requests.get(U, params=l[1], timeout=60, headers={"User-Agent": "modello3d/1.0"})
            if r.ok and r.headers["content-type"].startswith("image"):
                f.write_bytes(r.content); print(l[0], len(r.content) // 1024, "KB", flush=True); return
            print(l[0], r.status_code, r.text[:300], flush=True)
        except requests.RequestException as e: print(l[0], type(e).__name__, flush=True)
        time.sleep(2)
with ThreadPoolExecutor(4) as p: list(p.map(uno, lavori))
print("mancanti:", [l[0] for l in lavori if not (D / l[0]).exists()])
# contorno lontano: stessa ortofoto a 8 m per pixel, 16 x 16 km attorno al centro (533700, 4560800)
from PIL import Image
def largo(a):
    i, j = a; f = D / f"largo_{i}_{j}.png"
    b = (533700 - 8000 + i * 4000, 4560800 + 8000 - (j + 1) * 4000); b = (*b, b[0] + 4000, b[1] + 4000)
    for t in range(3):
        if f.exists(): return
        try:
            r = requests.get(U, timeout=50, params=dict(service="WMS", version="1.1.1", request="GetMap", styles="", srs="EPSG:32632",
                layers="raster:Mosaico_ortofoto_costa_2022", bbox="%d,%d,%d,%d" % b, width=500, height=500, format="image/png", transparent="true"))
            if r.headers["content-type"].startswith("image"): f.write_bytes(r.content)
            else: print(a, r.text[:200])
        except requests.RequestException as e: print(a, type(e).__name__)
with ThreadPoolExecutor(4) as p: list(p.map(largo, [(i, j) for i in range(4) for j in range(4)]))
W = Image.new("RGBA", (2000, 2000))
for i in range(4):
    for j in range(4):
        f = D / f"largo_{i}_{j}.png"
        if f.exists(): W.paste(Image.open(f).convert("RGBA"), (i * 500, j * 500))
W.save(D / "largo.png")
# quote e OpenStreetMap
BASE = D.parent; H = {"User-Agent": "modello3d/1.0"}
f = BASE / "cop30_N41_E009.tif"
if not f.exists():
    n = "Copernicus_DSM_COG_10_N41_00_E009_00_DEM"
    r = requests.get(f"https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif", headers=H, timeout=300); r.raise_for_status(); f.write_bytes(r.content)
for nome, q in (("coste", "way[natural=coastline](41.10,9.25,41.24,9.50);out geom;"), ("strade", "way[highway](41.165,9.355,41.23,9.445);out geom tags;"),
                ("buildings", "(way[building](41.17,9.28,41.34,9.50);relation[building](41.17,9.28,41.34,9.50););out geom tags;")):
    f = BASE / f"{nome}.json"
    if not f.exists():
        r = requests.post("https://overpass-api.de/api/interpreter", data={"data": "[out:json][timeout:300];" + q}, headers=H, timeout=600); r.raise_for_status(); f.write_bytes(r.content)
