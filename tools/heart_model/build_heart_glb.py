"""Build frontend/public/assets/heart.glb from BodyParts3D anatomy meshes (T-9.2).

Source: BodyParts3D release 4.0, PART-OF tree, polygon reduction 99%
(https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html).
Licence: "BodyParts3D, © The Database Center for Life Science licensed under
CC Attribution 4.0 International" (README licence section, updated 2025-02-25).

The script groups the anatomical element meshes into the eight dissection steps
(docs/09 §2), crops the great veins near the heart, smooths and decimates each group,
re-orients to a Y-up anterior view, and writes a GLB with one named mesh per part.

This is a one-off asset tool with its own environment (not a project dependency):
    python3.11 -m venv /tmp/meshenv
    /tmp/meshenv/bin/pip install trimesh==4.5.3 fast-simplification==0.1.9 "numpy<2.3" \
        scipy==1.14.1 shapely==2.0.6 mapbox-earcut==1.0.2
    /tmp/meshenv/bin/python tools/heart_model/build_heart_glb.py \
        --elements <partof_element_parts.txt> --obj-dir <dir with FJ*.obj> --out heart_raw.glb
Then compress with gltf-transform (see frontend/ASSETS.md).
"""

from __future__ import annotations

import argparse
import collections
import csv
from pathlib import Path

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial

# Step -> FMA concepts (or explicit element files) from the PART-OF tree.
GROUPS: dict[str, dict[str, list[str]]] = {
    "venae_cavae": {"concepts": ["FMA4720", "FMA10951"]},  # superior + inferior vena cava
    "right_atrium": {"concepts": ["FMA7096"]},
    "right_ventricle": {"concepts": ["FMA7098"]},
    # pulmonary trunk + extrapulmonary parts of the right/left pulmonary arteries
    "pulmonary_artery": {"concepts": ["FMA8612"], "files": ["FJ3019", "FJ2924"]},
    "left_atrium": {"concepts": ["FMA7097"]},
    "left_ventricle": {"concepts": ["FMA7101"]},
    "aorta": {"concepts": ["FMA3736", "FMA3768"]},  # ascending aorta + arch
    "coronary_arteries": {"concepts": ["FMA50039", "FMA50040"]},
    # coronary sinus and cardiac veins: shown with the coronary step, not a labelled step
    "cardiac_veins": {
        "files": ["FJ2655", "FJ2656", "FJ2724", "FJ2727", "FJ2728", "FJ2729", "FJ2731"]
    },
}

# Display colours (linear-ish sRGB 0-1) and roughness; the site adds clearcoat at runtime.
MATERIALS: dict[str, tuple[tuple[float, float, float], float]] = {
    "venae_cavae": ((0.16, 0.22, 0.55), 0.35),
    "right_atrium": ((0.55, 0.12, 0.14), 0.42),
    "right_ventricle": ((0.60, 0.15, 0.15), 0.45),
    "pulmonary_artery": ((0.22, 0.25, 0.62), 0.33),
    "left_atrium": ((0.58, 0.13, 0.15), 0.42),
    "left_ventricle": ((0.66, 0.17, 0.16), 0.45),
    "aorta": ((0.78, 0.16, 0.18), 0.30),
    "coronary_arteries": ((0.90, 0.12, 0.12), 0.28),
    "cardiac_veins": ((0.20, 0.28, 0.70), 0.30),
}
# Triangle budget per group after decimation (total well under the 150k budget, docs/08 §5).
TRIANGLES: dict[str, int] = {
    "venae_cavae": 6000, "right_atrium": 14000, "right_ventricle": 16000,
    "pulmonary_artery": 8000, "left_atrium": 14000, "left_ventricle": 18000,
    "aorta": 9000, "coronary_arteries": 16000, "cardiac_veins": 6000,
}  # fmt: skip
VEIN_CROP_MM = 25.0  # keep this much of each vena cava beyond the atria


def element_files(elements_path: Path) -> dict[str, set[str]]:
    with elements_path.open(encoding="utf-8") as handle:
        rows = list(csv.reader(handle, delimiter="\t"))[1:]
    concepts: dict[str, set[str]] = collections.defaultdict(set)
    for concept, _name, element in rows:
        concepts[concept].add(element)
    return concepts


def load_group(obj_dir: Path, files: set[str]) -> trimesh.Trimesh:
    meshes = [
        trimesh.load(obj_dir / f"{name}.obj", force="mesh", process=True) for name in sorted(files)
    ]
    return trimesh.util.concatenate(meshes)


def to_y_up_anterior(vertices: np.ndarray) -> np.ndarray:
    """BodyParts3D (x: patient left, y: posterior, z: up) -> three.js (y up, +z to viewer)."""
    return np.column_stack([vertices[:, 0], vertices[:, 2], -vertices[:, 1]])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--elements", type=Path, required=True)
    parser.add_argument("--obj-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    concepts = element_files(args.elements)
    raw: dict[str, trimesh.Trimesh] = {}
    for group, spec in GROUPS.items():
        files = set(spec.get("files", []))
        for concept in spec.get("concepts", []):
            files |= concepts[concept]
        raw[group] = load_group(args.obj_dir, files)

    chambers = trimesh.util.concatenate([raw[g] for g in ("right_atrium", "left_atrium")])
    zmin, zmax = chambers.bounds[0][2] - VEIN_CROP_MM, chambers.bounds[1][2] + VEIN_CROP_MM
    # clean planar cuts (capped) so the veins end in neat round openings
    veins = raw["venae_cavae"].slice_plane([0, 0, zmin], [0, 0, 1], cap=True)
    raw["venae_cavae"] = veins.slice_plane([0, 0, zmax], [0, 0, -1], cap=True)

    whole = trimesh.util.concatenate(list(raw.values()))
    centre = whole.bounds.mean(axis=0)
    scale = 2.0 / float(np.max(whole.extents))  # fit the heart into a 2-unit box

    scene = trimesh.Scene()
    total = 0
    for group, mesh in raw.items():
        mesh = mesh.copy()
        if len(mesh.faces) > TRIANGLES[group]:
            mesh = mesh.simplify_quadric_decimation(face_count=TRIANGLES[group])
        while len(mesh.faces) * 4 <= TRIANGLES[group]:  # low-detail source meshes
            mesh = mesh.subdivide()  # midpoint split keeps the shape; taubin smooths after
        trimesh.smoothing.filter_taubin(mesh, iterations=8)
        mesh.vertices = to_y_up_anterior((mesh.vertices - centre) * scale)
        mesh.fix_normals()
        colour, roughness = MATERIALS[group]
        mesh.visual = trimesh.visual.TextureVisuals(
            material=PBRMaterial(
                name=group,
                baseColorFactor=[*colour, 1.0],
                metallicFactor=0.0,
                roughnessFactor=roughness,
            )
        )
        total += len(mesh.faces)
        scene.add_geometry(mesh, node_name=group, geom_name=group)
        print(f"{group:18s} {len(mesh.faces):6d} triangles")
    print(f"total {total} triangles")
    args.out.write_bytes(scene.export(file_type="glb", include_normals=True))


if __name__ == "__main__":
    main()
