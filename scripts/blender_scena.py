"""blender -b -P scripts/blender_scena.py -- scena            -> output/ponti_maddalena.blend
   blender -b -P scripts/blender_scena.py -- glb              -> output/ponti_maddalena.glb (per la pagina HTML)
   blender -b -P scripts/blender_scena.py -- vista NOME [perc] [campioni]  -> docs/NOME.png"""
import bpy, json, math, pathlib, sys
import numpy as np
from mathutils import Vector
R = pathlib.Path(__file__).resolve().parent.parent; OUT = R / "output"
arg = sys.argv[sys.argv.index("--") + 1:]; modo = arg[0]; WEB = modo == "glb"
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
X0, Y0, X1, Y1 = -2000, -2400, 2000, 2400

COL = {"asfalto": (.055, .057, .06, .9), "righe": (.8, .8, .78, .6), "ciclabile": (.36, .10, .06, .85), "impalcato": (.72, .73, .72, .5),
       "calcestruzzo": (.46, .44, .41, .85), "torri": (.78, .77, .74, .55), "stralli": (.85, .86, .88, .35), "arco": (.86, .87, .88, .35),
       "acciaio": (.50, .53, .56, .4), "lampioni": (.30, .33, .36, .4), "luci": (1, .85, .6, .3), "luci_rosse": (.9, .05, .03, .3), "granito": (.42, .33, .27, .9),
       "auto_rossa": (.5, .02, .02, .3), "auto_bianca": (.8, .8, .8, .3), "auto_blu": (.02, .08, .3, .3), "auto_grigia": (.2, .21, .22, .3),
       "vetri": (.02, .03, .04, .1), "nave_blu": (.02, .07, .22, .4), "vele": (.9, .9, .86, .8),
       "muro_0": (.72, .68, .60, .9), "muro_1": (.70, .52, .32, .9), "muro_2": (.68, .40, .28, .9), "muro_3": (.76, .62, .42, .9), "muro_4": (.62, .54, .46, .9)}
foto = bpy.data.images.load(str(OUT / ("foto_web.jpg" if WEB else "foto.jpg")))
def nuovo(nome):
    m = bpy.data.materials.new(nome); m.use_nodes = True; return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]
def mat_foto(nome, rough):
    m, t, b = nuovo(nome); i = t.nodes.new("ShaderNodeTexImage"); i.image = foto; i.extension = "EXTEND"
    t.links.new(i.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = .2
    return m, t, b, i
def rumore(t, scala, det=6):
    c = t.nodes.new("ShaderNodeTexCoord"); n = t.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scala; n.inputs["Detail"].default_value = det
    t.links.new(c.outputs["Object"], n.inputs["Vector"]); return n
def rilievo(t, b, uscita, forza, dist):
    u = t.nodes.new("ShaderNodeBump"); u.inputs["Strength"].default_value = forza; u.inputs["Distance"].default_value = dist
    t.links.new(uscita, u.inputs["Height"]); t.links.new(u.outputs[0], b.inputs["Normal"])
MAT = {}
for k, (r, g, b_, ro) in COL.items():
    if k[:4] == 'muro': r, g, b_ = r * .75, g * .72, b_ * .68
    m, t, b = nuovo(k); b.inputs["Base Color"].default_value = (r, g, b_, 1); b.inputs["Roughness"].default_value = ro; m.diffuse_color = (r, g, b_, 1)
    if k in ("luci", "luci_rosse"): b.inputs["Emission Color"].default_value = (r, g, b_, 1); b.inputs["Emission Strength"].default_value = 1.5
    MAT[k] = m
m, t, b, i = mat_foto("terreno", .95); MAT["terreno"] = MAT["terreno_web"] = m
if not WEB: rilievo(t, b, i.outputs[0], .7, 2.0)
MAT["tetti"] = mat_foto("tetti", .9)[0]
m, t, b, i = mat_foto("mare", .12); MAT["mare"] = m; b.inputs["Specular IOR Level"].default_value = .5
def acqua(t, b):
    if WEB: return
    n = rumore(t, .09, 9); rilievo(t, b, n.outputs[0], .55, 1.1)
acqua(t, b)
LARGO = tuple(((v / 255 + .055) / 1.055) ** 2.4 for v in (14, 44, 66))
m, t, b = nuovo("mare_largo"); b.inputs["Base Color"].default_value = (*LARGO, 1); b.inputs["Roughness"].default_value = .12; acqua(t, b); MAT["mare_largo"] = m
m, t, b, i = mat_foto("lontano", 1.0); i.image = bpy.data.images.load(str(OUT / ("largo_web.jpg" if WEB else "largo.jpg"))); largo = i.image; MAT["lontano"] = m

def oggetto(nome, V, F, uv=False, liscio=False):
    me = bpy.data.meshes.new(nome); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    if uv:
        l = me.uv_layers.new(name="UV"); p = V[F.ravel()]; a, b, c, d = (-14400, -14400, 14400, 14400) if nome == "lontano" else (X0, Y0, X1, Y1)
        l.data.foreach_set("uv", np.c_[(p[:, 0] - a) / (c - a), (p[:, 1] - b) / (d - b)].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.full(len(F), liscio)); me.update(calc_edges=True)
    me.materials.append(MAT[nome]); o = bpy.data.objects.new(nome, me); sc.collection.objects.link(o); return o
Z = np.load(OUT / "scena.npz"); ogg = {}
for k in [k[2:] for k in Z.files if k[0] == "V"]:
    if k == ("terreno" if WEB else "terreno_web"): continue
    ogg[k] = oggetto(k, Z["V_" + k], Z["F_" + k], uv=k in ("terreno", "terreno_web", "tetti", "lontano"), liscio=k in ("terreno", "terreno_web", "lontano"))
def rett(a, b, c, d, z): return [(a, b, z), (c, b, z), (c, d, z), (a, d, z)]
def piano(nome, rr, z, uv=False):
    V = np.array([p for r in rr for p in rett(*r, z)], float); F = np.array([f for i in range(len(rr)) for f in ((4*i, 4*i+1, 4*i+2), (4*i, 4*i+2, 4*i+3))])
    return oggetto(nome, V, F, uv=uv)
piano("mare", [(X0, Y0, X1, Y1)], 0, True); g = 200000 if not WEB else 14000
piano("mare_largo", [(-g, -g, X0, g), (X1, -g, g, g), (X0, -g, X1, Y0), (X0, Y1, X1, g)], 0)

if WEB:
    bpy.ops.export_scene.gltf(filepath=str(OUT / "ponti_maddalena.glb"), export_format="GLB", export_image_format="AUTO", export_yup=True, export_animations=False, export_cameras=False, export_lights=False)
    print("GLB", (OUT / "ponti_maddalena.glb").stat().st_size // 1024, "KB"); sys.exit()

# ---------------- luce, cielo, foschia
w = bpy.data.worlds.new("cielo"); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]
cielo = nt.nodes.new("ShaderNodeTexSky"); tipi = [i.identifier for i in cielo.bl_rna.properties["sky_type"].enum_items]
cielo.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in tipi else "NISHITA"
cielo.sun_disc = False; cielo.sun_elevation = math.radians(38); cielo.sun_rotation = math.radians(125)
nt.links.new(cielo.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .11
az = math.radians(125); el = math.radians(38); verso = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
s = bpy.data.objects.new("sole", bpy.data.lights.new("sole", "SUN")); sc.collection.objects.link(s); s.data.energy = 3.6; s.data.angle = .009; s.data.color = (1, .94, .85)
s.rotation_euler = verso.to_track_quat("Z", "Y").to_euler()
P = json.load(open(OUT / "ponti.json"))
def sul(br, d, n=0, dz=0):
    ax, ay, ux, uy, L, za, zb, c = P[br]; t = d / L; return Vector((ax + d*ux + n*uy, ay + d*uy - n*ux, za*(1-t) + zb*t + 4*c*t*(1-t) + dz))
LA, LB = P["A"][4], P["B"][4]
VISTE = {  # posizione, bersaglio, focale
    "panoramica": ((-2450, -3000, 1050), (330, 180, 0), 38),
    "ponte_palau": (tuple(sul("A", LA*.34, -620, 60)), tuple(sul("A", LA*.53, 0, 25)), 30),
    "ponte_punta_chiara": (tuple(sul("B", 250, -430, 75)), tuple(sul("B", 480, 0, 2)), 30),
    "in_auto": (tuple(sul("A", LA/2 - 420, 2.2, 3.2)), tuple(sul("A", LA/2, 0, 24)), 24),
    "dal_mare": (tuple(sul("A", LA*.22, 330, -14)[:2]) + (5,), tuple(sul("A", LA*.55, 0, 28)), 26),
    "verso_maddalena": (tuple(sul("B", -170, 110, 60)), tuple(sul("B", 560, 0, 0)), 30),
    "dall_alto": ((0, -1, 7200), (0, 0, 0), 50)}
for n, (p, q, f) in VISTE.items():
    c = bpy.data.objects.new(n, bpy.data.cameras.new(n)); sc.collection.objects.link(c); c.data.lens = f; c.data.clip_start = .5; c.data.clip_end = 400000
    c.location = p; c.rotation_euler = (Vector(q) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
sc.camera = bpy.data.objects["panoramica"]
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5; sc.cycles.use_adaptive_sampling = True
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080; sc.cycles.samples = 96
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"; sc.view_settings.exposure = -.05
if modo == "vista":
    n = arg[1]; sc.camera = bpy.data.objects[n]; sc.render.resolution_percentage = int(arg[2]) if len(arg) > 2 else 100
    if len(arg) > 3: sc.cycles.samples = int(arg[3])
    if n == "dall_alto": sc.render.resolution_x, sc.render.resolution_y = 1500, 1800
    sc.render.filepath = str(R / "docs" / f"{n}.png"); bpy.ops.render.render(write_still=True)
else:
    foto.pack(); largo.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "ponti_maddalena.blend"), compress=True)
print("fatto")
