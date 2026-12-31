"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_sit
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Hinsetzen, Hocken und Aufstehen beim Start: Fuesse, Haende, Schweife, Bildrand; der Rock verdeckt, was er soll.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Hinsetzen, Hocken und Aufstehen beim Start: Fuesse, Haende, Schweife, Bildrand; der Rock verdeckt, was er soll.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import _harness as H
from _harness import check, info

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V
from render3d import thigh_keys

# --- Ueberblenden der Rock-Formen (ohne Modell) ---
keys = thigh_keys.find({"ThighUp90_L", "ThighUp60_L", "ThighUp60_R", "Blink_L", "ThighUp0_L", "ThighUpX_L"})
check("Rock-Formen: Namen werden erkannt und sortiert",
      keys == {"L": [(60.0, "ThighUp60_L"), (90.0, "ThighUp90_L")], "R": [(60.0, "ThighUp60_R")]}, keys)
LEFT = keys["L"]
check("Rock-Formen: beim Stehen und Gehen aus", thigh_keys.weights(LEFT, -20) == {} == thigh_keys.weights(LEFT, 30))
check("Rock-Formen: dazwischen wird ueberblendet",
      thigh_keys.weights(LEFT, 45) == {"ThighUp60_L": 0.5} and thigh_keys.weights(LEFT, 60) == {"ThighUp60_L": 1.0, "ThighUp90_L": 0.0}
      and thigh_keys.weights(LEFT, 75) == {"ThighUp60_L": 0.5, "ThighUp90_L": 0.5})
check("Rock-Formen: ueber dem letzten Winkel bleibt er an", thigh_keys.weights(LEFT, 170) == {"ThighUp90_L": 1.0})
check("Rock-Formen: Modelle ohne diese Keys gehen auch", thigh_keys.find({"Blink_L"}) == {})

H.fake_clock(V)
reg = mod_loader.load_mods()
fin = H.finja3d(reg, 256)
fin.set_props(reg.props())
STEP = 1 / 30
NAMES = np.array([fin.model.nodes[n].name for n in fin.model.skin_joints])
BODY = next(p for mesh in fin.model.meshes for p in mesh if fin.model.materials[p.material].name == "Finja_Koerper")
check("Finjas Modell hat die Rock-Formen auf beiden Seiten",
      set(fin._thigh_keys) == {"L", "R"} and len(fin._thigh_keys["L"]) == len(fin._thigh_keys["R"]) >= 4, fin._thigh_keys)


def skin(*bones):
    """Hautpunkte, die vor allem an diesen Knochen haengen: [(Gelenke, Gewichte, Punkte)]."""
    out = []
    for mesh in fin.model.meshes:
        for p in mesh:
            joints = p.joints.astype(int)
            owner = NAMES[joints[np.arange(len(joints)), p.weights.argmax(axis=1)]]
            keep = np.isin(owner, bones)
            if keep.any():
                out.append((joints[keep], p.weights[keep], np.c_[p.positions[keep], np.ones(keep.sum())]))
    return out


def posed(part):
    m = fin.pose.joint_matrices()
    return np.concatenate([sum(w[:, k, None] * np.einsum("nij,nj->ni", m[j[:, k]], x) for k in range(4))
                           for j, w, x in part])[:, :3]


REST = BODY.positions.astype(float)
TRIS = BODY.indices.reshape(-1, 3).astype(int)
# Punkte zwischen den Beinen, die immer verdeckt sein sollen (eng am Koerper, der Rock steht dort weiter ab)
SECRET = np.flatnonzero((np.abs(REST[:, 0]) < 0.04) & (REST[:, 1] > 0.585) & (REST[:, 1] < 0.66)
                        & (np.hypot(REST[:, 0], REST[:, 2]) < 0.10))
SECRET = SECRET[np.linspace(0, len(SECRET) - 1, 90).astype(int)]
NEAR = TRIS[(REST[TRIS][:, :, 1] < 0.80).all(axis=1)]


def exposed():
    """Anteil der Punkte zwischen den Beinen, die man von vorn sieht (nichts vom Koerper davor)."""
    morphs, rows = fin._face_morphs(), BODY.morph.rows
    points = REST.copy()
    for name, amount in morphs.items():
        if name in BODY.morph.names:
            points[rows] += amount * BODY.morph.positions[BODY.morph.names.index(name)]
    world = posed([(BODY.joints.astype(int), BODY.weights, np.c_[points, np.ones(len(points))])])
    world = world @ (fin._tilt() @ fin.model_matrix())[:3, :3].T       # die Kamera schaut entlang -z
    eyes = world[SECRET]
    a, b, c = (world[NEAR[:, k]] for k in range(3))
    low, high = eyes.min(axis=0), eyes.max(axis=0)
    keep = ((np.maximum(np.maximum(a, b), c)[:, :2] >= low[:2]) & (np.minimum(np.minimum(a, b), c)[:, :2] <= high[:2])).all(axis=1)
    a, b, c = a[keep], b[keep], c[keep]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    area = np.where(np.abs(area) < 1e-12, np.inf, area)
    dx, dy = eyes[:, None, 0] - a[None, :, 0], eyes[:, None, 1] - a[None, :, 1]
    u = (dx * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * dy) / area
    v = ((b[:, 0] - a[:, 0]) * dy - dx * (b[:, 1] - a[:, 1])) / area
    depth = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
    hidden = ((u >= 0) & (v >= 0) & (u + v <= 1) & (depth > eyes[:, None, 2] + 0.003)).any(axis=1)
    return float(1 - hidden.mean())


feet = [skin(s + "Foot", s + "ToeBase") for s in ("Left", "Right")]
tails = skin(*[n for n in NAMES if n.startswith("Schwanz")])
FINGERS = ("Index", "Middle", "Ring", "Little", "Thumb")
hands = {s: skin(s + "Hand", *[n for n in NAMES if n.startswith(FINGERS) and f".{s[0]}." in n]) for s in ("Left", "Right")}
knees = {s: skin(s + "UpLeg", s + "Leg") for s in ("Left", "Right")}
# Animation: (ab wann geprueft wird, Zeiten, in denen die Fuesse huepfen duerfen; vom Ende gezaehlt negativ)
SCENES = {"sit": (0.0, (0.78, 1.12), (-1.2, -0.75)), "squat": (0.0, None, None), "startup": (0.5, (1.6, 9.0), None)}

for anim, (since, hop, hop_back) in SCENES.items():
    a, b, c = (fin.phase_seconds(anim, p) or 0.0 for p in "ABC")
    for direction, label in ((1, f"{anim}, rechts"), (-1, f"{anim}, links")):
        fin.stop()
        for _ in range(60):
            fin.frame(STEP, "idle", direction, (64, 64))
        ground = min(posed(f)[:, 1].min() for f in feet)
        fin.play(anim)
        sole, seen, tail, palm, edge, low = [], [], [], [], 0, []
        for i in range(int((a + b + c) / STEP) + 30):
            if i * STEP >= a + b and not fin.finishing:
                fin.finish(anim)
            big = i % 5 == 0
            image = fin.frame(STEP, "idle", direction, (200, 200) if big else (64, 64))
            t = (i + 1) * STEP
            if big and anim != "startup":
                raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
                alpha = raw[:, 3:4 * image.width():4]
                edge = max(edge, alpha[0].max(), alpha[:, 0].max(), alpha[:, -1].max())
            if fin.action == anim and t > since and i % 3 == 0:
                # Was nah an der Kamera ist, wird tiefer gezeichnet: Schuhe duerfen unten nicht aus dem Bild ragen
                view = (fin._tilt() @ fin.model_matrix())[1]
                low.append(min((posed(f) @ view[:3]).min() + view[3] for f in feet) - fin.view_box(200, 200)[2])
            if fin.action != anim or not since < t < a + b + c - 0.05 or (a < t < a + b and i % 9):
                continue
            free = (hop and hop[0] < t < hop[1]) or (hop_back and hop_back[0] < t - (a + b + c) < hop_back[1])
            if not free:
                sole += [posed(f)[:, 1].min() - ground for f in feet]
            if i % 3 == 0 or a < t < a + b:
                seen.append((round(exposed(), 2), round(t, 2)))
            if a < t < a + b and anim != "startup":
                tail.append(posed(tails)[:, 1].min() - ground)
                for s in hands:
                    hand = posed(hands[s])
                    if anim == "sit":
                        palm.append(hand[:, 1].min() - ground)
                    else:
                        leg = posed(knees[s])[::7]
                        palm.append(np.linalg.norm(hand[::5, None] - leg[None], axis=2).min())
        info(label, "Sohle (mm)", round(min(sole) * 1000), round(max(sole) * 1000), "zu sehen", max(seen),
             "Haende (mm)", [round(f(palm) * 1000) for f in (min, max)] if palm else "-",
             "Schweif (mm)", round(min(tail) * 1000) if tail else "-", "Rand", edge, "Schuhe ueber dem unteren Bildrand (mm)", round(min(low) * 1000))
        check(f"Fuesse ({label}): bleiben auf dem Boden", min(sole) > -0.015 and max(sole) < 0.025,
              (round(float(min(sole)), 3), round(float(max(sole)), 3)))
        # Finja schafft hoechstens 0.07; ohne die Rock-Formen sind es 0.17 bis 0.36
        check(f"Rock ({label}): verdeckt alles", max(seen)[0] <= 0.10, sorted(seen)[-4:])
        check(f"Schuhe ({label}): bleiben unten ganz im Bild", min(low) > -0.004, round(float(min(low)), 3))
        if anim == "startup":
            continue
        check(f"Haende ({label}): liegen auf " + ("dem Boden" if anim == "sit" else "den Knien"),
              min(palm) > -0.012 and max(palm) < 0.02, [round(float(f(palm)), 3) for f in (min, max)])
        check(f"Schweife ({label}): sinken nicht in den Boden", min(tail) > -0.022, round(float(min(tail)), 3))
        check(f"Bildrand ({label}): nichts wird abgeschnitten", edge < 40, edge)
        check(f"Ende ({label}): danach ist sie wieder frei", fin.action is None, fin.action)

fin.close()
H.finish()
