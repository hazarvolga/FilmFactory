"""Blender icinde calisir: bir karttaki .glb'yi sahneye alir (`Blender --python _blender_ac.py -- job.json`).

GUI modunda sahne acik kalir, duzenleme bitince kullanici Dosya > Disa Aktar > glTF 2.0 (.glb) ile `export_yolu`na kaydeder;
`sinema.py blender glb-al` onu karta kilitler. `arka` modunda (testler/otomasyon) icine alir ve kendisi disa aktarip kapanir."""
import json
import sys
from pathlib import Path

import bpy


def main():
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=job["glb"])
    print(f"GLB ICE ALINDI: {job['glb']}")
    cikis = Path(job["export_yolu"])
    if job.get("arka"):
        cikis.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=str(cikis), export_format="GLB")
        print(f"GLB DISA AKTARILDI: {cikis}")
    else:
        print(f"DUZENLEDIKTEN SONRA: Dosya > Disa Aktar > glTF 2.0 (.glb) ile su yola kaydedin: {cikis}")


if __name__ == "__main__":
    main()
