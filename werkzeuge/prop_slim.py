"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  werkzeuge.prop_slim
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Prop-GLBs fuer den VPet verschlanken: Texturen raus, die der Renderer nicht liest.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Prop-GLBs fuer den VPet verschlanken: Texturen raus, die der Renderer nicht liest.

Der VPet-Renderer nutzt pro Material nur Grundfarbe und Grundfarb-Textur. Rauheits-, Metall-, Normal-,
Occlusion- und Emissions-Texturen werden nur mitgeladen und kosten Platz (die Kimi-Props tragen je eine
1-MB-Rauschtextur fuer die Rauheit). Das Skript entfernt diese Verweise, wirft dann alle Bilder, Texturen,
Sampler und bufferViews weg, auf die nichts mehr zeigt, und schreibt das GLB kompakt neu. Geometrie,
Materialfarben, Knoten und Namen bleiben unveraendert.

Aufruf (VPet-venv): prop_slim.py <eingabe.glb> <ausgabe.glb>
                    prop_slim.py <eingabe-ordner> <ausgabe-ordner>     (alle *.glb)

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import json
import logging
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from exceptions import Model3DLoadError  # noqa: E402

logger = logging.getLogger("tools.prop_slim")

UNUSED_TEXTURES = ("normalTexture", "occlusionTexture", "emissiveTexture")
UNUSED_PBR_TEXTURES = ("metallicRoughnessTexture",)


def read_glb(path):
    with open(path, "rb") as handle:
        raw = handle.read()
    magic, version = struct.unpack_from("<II", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise Model3DLoadError("Keine glTF-2.0-Binaerdatei.", model_file=os.path.basename(path))
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:20 + jlen])
    blob = b""
    if len(raw) > 20 + jlen:
        blen = struct.unpack_from("<I", raw, 20 + jlen)[0]
        blob = raw[28 + jlen:28 + jlen + blen]
    return gltf, blob


def write_glb(path, gltf, blob):
    blob = bytes(blob) + b"\0" * (-len(blob) % 4)
    gltf["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    with open(path, "wb") as handle:
        handle.write(struct.pack("<III", 0x46546C67, 2, total))
        handle.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        handle.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def _remap(items, keep):
    """Nur die Eintraege mit Index in keep behalten; liefert (neue Liste, alt -> neu)."""
    order = sorted(keep)
    return [items[i] for i in order], {old: new for new, old in enumerate(order)}


def slim(gltf, blob):
    for mat in gltf.get("materials", []):
        for key in UNUSED_TEXTURES:
            mat.pop(key, None)
        pbr = mat.get("pbrMetallicRoughness", {})
        for key in UNUSED_PBR_TEXTURES:
            pbr.pop(key, None)
    used_tex = {m["pbrMetallicRoughness"]["baseColorTexture"]["index"] for m in gltf.get("materials", [])
                if "baseColorTexture" in m.get("pbrMetallicRoughness", {})}
    textures, tex_map = _remap(gltf.get("textures", []), used_tex)
    for mat in gltf.get("materials", []):
        ref = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if ref is not None:
            ref["index"] = tex_map[ref["index"]]
    used_img = {t["source"] for t in textures if "source" in t}
    used_smp = {t["sampler"] for t in textures if "sampler" in t}
    images, img_map = _remap(gltf.get("images", []), used_img)
    samplers, smp_map = _remap(gltf.get("samplers", []), used_smp)
    for tex in textures:
        if "source" in tex:
            tex["source"] = img_map[tex["source"]]
        if "sampler" in tex:
            tex["sampler"] = smp_map[tex["sampler"]]
    for key, items in (("textures", textures), ("images", images), ("samplers", samplers)):
        if items:
            gltf[key] = items
        else:
            gltf.pop(key, None)
    # bufferViews: nur behalten, was Accessoren oder Bilder noch brauchen, dicht neu packen
    views = gltf.get("bufferViews", [])
    users = [a for a in gltf.get("accessors", []) if "bufferView" in a] + [i for i in images if "bufferView" in i]
    for accessor in gltf.get("accessors", []):
        sparse = accessor.get("sparse")
        if sparse:
            users += [sparse["indices"], sparse["values"]]
    kept, view_map = _remap(views, {u["bufferView"] for u in users})
    out = bytearray()
    for view in kept:
        start = view.get("byteOffset", 0)
        chunk = blob[start:start + view["byteLength"]]
        out += b"\0" * (-len(out) % 16)       # 16 statt 4: sicher fuer jede Accessor-Ausrichtung
        view["byteOffset"] = len(out)
        view["buffer"] = 0
        out += chunk
    for user in users:
        user["bufferView"] = view_map[user["bufferView"]]
    gltf["bufferViews"] = kept
    return gltf, out


def slim_file(src, dst):
    gltf, blob = read_glb(src)
    gltf, out = slim(gltf, blob)
    write_glb(dst, gltf, out)
    return os.path.getsize(src), os.path.getsize(dst)


def main():
    if len(sys.argv) != 3:
        sys.exit("Aufruf (VPet-venv): prop_slim.py <eingabe.glb> <ausgabe.glb>\n"
                 "                    prop_slim.py <eingabe-ordner> <ausgabe-ordner>     (alle *.glb)")
    src, dst = sys.argv[1], sys.argv[2]
    if os.path.isdir(src):
        os.makedirs(dst, exist_ok=True)
        pairs = [(os.path.join(src, n), os.path.join(dst, n)) for n in sorted(os.listdir(src)) if n.endswith(".glb")]
    else:
        pairs = [(src, dst)]
    before = after = 0
    for a, b in pairs:
        size_a, size_b = slim_file(a, b)
        before, after = before + size_a, after + size_b
        logger.info("%-24s %6d KB -> %5d KB", os.path.basename(a), size_a // 1024, size_b // 1024)
    logger.info("%d Datei(en): %d KB -> %d KB", len(pairs), before // 1024, after // 1024)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
