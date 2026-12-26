"""Unisce modello, libreria 3D e pagina in un solo file HTML che funziona anche senza internet."""
import base64, gzip, json, pathlib
R = pathlib.Path(__file__).resolve().parent.parent; W = R / "web"
t = (W / "pagina.html").read_text("utf8"); P = json.loads((R / "output/ponti.json").read_text())
t = t.replace("@LA@", f"{P['A'][4]:.0f}").replace("@LB@", f"{P['B'][4]:.0f}").replace("@PONTI@", json.dumps(P, separators=(",", ":")))
for k, f in (("@THREE@", "three.min.js"), ("@GLTF@", "GLTFLoader.js"), ("@ORBIT@", "OrbitControls.js")):
    t = t.replace(k, (W / f).read_text("utf8").replace("</script", "<\\/script"))
t = t.replace("@GLB@", base64.b64encode(gzip.compress((R / "output/ponti_maddalena.glb").read_bytes(), 9)).decode())
o = R / "docs/ponti_maddalena.html"; o.write_text(t, "utf8"); print(o.name, o.stat().st_size // 1024, "KB")
