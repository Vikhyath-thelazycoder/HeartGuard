"""Build the HeartGuard anatomy assets with Blender (P12): a realistic, cut-open heart + skeleton.

Source: BodyParts3D release 4.0, PART-OF and IS-A trees, polygon reduction 99%
(https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html). Licence: "BodyParts3D,
© The Database Center for Life Science licensed under CC Attribution 4.0 International".

BodyParts3D models the ventricles as casts of their cavities, with no muscle wall. This script
grows the ventricular muscle outward from the cavities (WALL_MM), hollows the great vessels, cuts
every structure along the four-chamber plane into a front and a back half (the cut faces get the
"cut" material, so the section shows muscle), adds "systole" and "atrial" shape keys for a real
contraction, and stores per-vertex masks in COLOR_0: R fat, G cavity shading, B the heart-muscle
area downstream of the plaque. The skeleton is exported in the same coordinate frame, so the heart
sits where it belongs inside the chest.

Run with Blender 5.2 (no other dependencies):
    blender -b --factory-startup --python tools/anatomy_model/build_anatomy.py -- \
        --bp3d <dir with *_element_parts.txt and partof_BP3D_4.0_obj_99/> --out <dir>
Writes <out>/heart_raw.glb, <out>/skeleton_raw.glb and <out>/anatomy.blend.
Then compress both GLBs with gltf-transform (see frontend/ASSETS.md).
"""

from __future__ import annotations

import argparse
import collections
import csv
import math
import re
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

# ---- anatomy ------------------------------------------------------------------------------
CAVITY = {
    "left_ventricle": "FJ2422",
    "right_ventricle": "FJ2423",
    "right_atrium": "FJ2424",
    "left_atrium": "FJ2425",
}
ATRIAL_WALL = {"right_atrium": "FJ2439", "left_atrium": "FJ2438"}
VALVES = {
    "mitral": ["FJ2420", "FJ2432"],
    "tricuspid": ["FJ2421", "FJ2433", "FJ2436"],
    "aortic": ["FJ2426", "FJ2431", "FJ2435"],
    "pulmonary": ["FJ2417", "FJ2427", "FJ2434"],
}
PAPILLARY = ["FJ2418", "FJ2429", "FJ2419", "FJ2430", "FJ2437"]
VESSELS = {
    "venae_cavae": {"concepts": ["FMA4720", "FMA10951"]},
    "pulmonary_artery": {"concepts": ["FMA8612"], "files": ["FJ3019", "FJ2924"]},
    "aorta": {"concepts": ["FMA3736", "FMA3768"]},
}
CORONARY_ARTERIES = ["FMA50039", "FMA50040"]
CARDIAC_VEINS = ["FJ2655", "FJ2656", "FJ2724", "FJ2727", "FJ2728", "FJ2729", "FJ2731"]
LAD_TRUNK = "FJ2631"  # trunk of the anterior interventricular (LAD) branch
LCA_TRUNK = "FJ2737"  # trunk of the left coronary artery, where the LAD starts

WALL_MM = {"left_ventricle": 9.5, "right_ventricle": 4.0}
VESSEL_WALL_MM = 1.8
VEIN_CROP_MM = 25.0  # keep this much of each vena cava beyond the atria
AV_CLIP_MM = 5.0  # ventricular muscle ends this far above the valve plane
VOXEL_MM = 0.7
PLAQUE_AT = 0.32  # plaque position along the LAD, 0 = origin

# Triangles per exported part (both halves together); heart ~200k, skeleton ~130k.
HEART_TRIANGLES = {
    "left_ventricle": 46000,
    "right_ventricle": 30000,
    "right_atrium": 22000,
    "left_atrium": 20000,
    "aorta": 12000,
    "pulmonary_artery": 10000,
    "venae_cavae": 9000,
    "coronary_arteries": 22000,
    "cardiac_veins": 7000,
    "valves": 18000,
}
SKELETON_TRIANGLES = 130000

# Base colours (linear RGB) and roughness; the website replaces these with its own tissue shader.
MATERIALS = {
    "myocardium": ((0.42, 0.05, 0.05), 0.42),
    "atrium": ((0.46, 0.07, 0.08), 0.40),
    "aorta": ((0.62, 0.30, 0.26), 0.38),
    "pulmonary": ((0.50, 0.22, 0.26), 0.38),
    "vein": ((0.16, 0.05, 0.10), 0.35),
    "coronary_artery": ((0.55, 0.04, 0.05), 0.30),
    "coronary_vein": ((0.10, 0.05, 0.16), 0.30),
    "valve": ((0.80, 0.62, 0.52), 0.50),
    "plaque": ((0.80, 0.60, 0.20), 0.60),
    "cut": ((0.30, 0.03, 0.04), 0.55),
    "bone": ((0.72, 0.64, 0.50), 0.62),
    "cartilage": ((0.70, 0.68, 0.62), 0.45),
}
PART_MATERIAL = {
    "left_ventricle": "myocardium",
    "right_ventricle": "myocardium",
    "right_atrium": "atrium",
    "left_atrium": "atrium",
    "aorta": "aorta",
    "pulmonary_artery": "pulmonary",
    "venae_cavae": "vein",
    "coronary_arteries": "coronary_artery",
    "cardiac_veins": "coronary_vein",
    "valves": "valve",
}

SKELETON_IS_A = [
    "FMA5018",
    "FMA7591",
    "FMA10446",
]  # bone organ, costal cartilage, intervertebral disk
FOOT_HAND = re.compile(
    r"calcaneus|talus|navicular|cuboid|cuneiform|scaphoid|lunate|triquetr|pisiform|trapezi|capitate|hamate|coccyx",
    re.I,
)
NOT_BONE = re.compile(
    r"lens|choroid|sclera|cornea|iris|vitreous|suspensory|chamber|gland|eyelid|artery|vein|nerve",
    re.I,
)
RIBCAGE = re.compile(r"\brib\b|costal|sternum|manubrium|xiphoid", re.I)
CARTILAGE = re.compile(r"costal cartilage|intervertebral", re.I)


# ---- helpers -----------------------------------------------------------------------------
def element_index(path: Path) -> dict[str, list[str]]:
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.reader(handle, delimiter="\t"))[1:]
    index: dict[str, list[str]] = collections.defaultdict(list)
    for concept, _name, element in rows:
        index[concept].append(element)
    return index


def english_name(obj_path: Path) -> str:
    with obj_path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("# English name"):
                return line.split(":", 1)[1].strip()
            if line.startswith("v "):
                break
    return ""


def load(name: str, paths: list[Path]) -> bpy.types.Object:
    """Read OBJ files (BodyParts3D mm, z up, y posterior) into one Blender mesh object."""
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    for path in paths:
        base = len(verts)
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("v "):
                    x, y, z = line.split()[1:4]
                    verts.append((float(x), float(y), float(z)))
                elif line.startswith("f "):
                    faces.append([base + int(t.split("/")[0]) - 1 for t in line.split()[1:]])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def copy(obj: bpy.types.Object, name: str) -> bpy.types.Object:
    new = obj.copy()
    new.data = obj.data.copy()
    new.name = new.data.name = name
    bpy.context.scene.collection.objects.link(new)
    return new


def remove(*objs: bpy.types.Object) -> None:
    for obj in objs:
        mesh = obj.data
        bpy.data.objects.remove(obj)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def apply_modifiers(obj: bpy.types.Object) -> bpy.types.Object:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
    old = obj.data
    obj.modifiers.clear()
    obj.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)
    mesh.name = obj.name
    return obj


def remesh(obj: bpy.types.Object, voxel: float = VOXEL_MM, smooth: int = 2) -> bpy.types.Object:
    mod = obj.modifiers.new("remesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = voxel
    if smooth:
        sm = obj.modifiers.new("smooth", "SMOOTH")
        sm.factor = 0.5
        sm.iterations = smooth
    return apply_modifiers(obj)


def offset(src: bpy.types.Object, name: str, distance: float) -> bpy.types.Object:
    """Closed surface moved `distance` mm along its normals (negative shrinks), re-meshed clean."""
    obj = remesh(copy(src, name), smooth=4)
    mod = obj.modifiers.new("offset", "DISPLACE")
    mod.mid_level = 0.0
    mod.strength = distance
    apply_modifiers(obj)
    return remesh(obj, smooth=3)


def union(name: str, objs: list[bpy.types.Object]) -> bpy.types.Object:
    """Volume union of closed meshes: concatenate them, then voxel re-mesh."""
    bm = bmesh.new()
    for obj in objs:
        bm.from_mesh(obj.data)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    joined = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(joined)
    return remesh(joined, smooth=0)


def boolean_solver() -> str:
    items = [i.identifier for i in bpy.types.BooleanModifier.bl_rna.properties["solver"].enum_items]
    return "MANIFOLD" if "MANIFOLD" in items else "EXACT"


def boolean(obj: bpy.types.Object, other: bpy.types.Object, operation: str) -> bpy.types.Object:
    mod = obj.modifiers.new("boolean", "BOOLEAN")
    mod.operation = operation
    mod.object = other
    mod.solver = boolean_solver()
    if hasattr(mod, "material_mode"):
        mod.material_mode = "TRANSFER"
    other.hide_viewport = other.hide_render = True
    apply_modifiers(obj)
    other.hide_viewport = other.hide_render = False
    return obj


def half_space(
    name: str, point: Vector, normal: Vector, material: bpy.types.Material | None = None
):
    """A large box filling the side of the plane that `normal` points to."""
    size = 2000.0
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    rot = normal.to_track_quat("Z", "Y").to_matrix().to_4x4()
    obj.matrix_world = Matrix.Translation(point + normal * (size / 2)) @ rot
    if material:
        mesh.materials.append(material)
    return obj


def coords(obj: bpy.types.Object) -> np.ndarray:
    out = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def fit_plane(points: np.ndarray) -> tuple[Vector, Vector]:
    centre = points.mean(axis=0)
    _, _, vt = np.linalg.svd(points - centre)
    return Vector(centre), Vector(vt[2]).normalized()


def kdtree(points: np.ndarray) -> KDTree:
    tree = KDTree(len(points))
    for i, p in enumerate(points):
        tree.insert(p, i)
    tree.balance()
    return tree


def material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    colour, roughness = MATERIALS[name]
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    return mat


def set_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    """Make `mat` slot 0 and keep any transferred slots (the cut faces) after it."""
    mats = [m for m in obj.data.materials if m and m != mat]
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for m in mats:
        obj.data.materials.append(m)


def decimate(obj: bpy.types.Object, triangles: int) -> None:
    faces = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if faces > triangles:
        mod = obj.modifiers.new("decimate", "DECIMATE")
        mod.ratio = triangles / faces
        apply_modifiers(obj)
    tri = obj.modifiers.new("triangulate", "TRIANGULATE")
    tri.keep_custom_normals = False
    apply_modifiers(obj)


def shade(obj: bpy.types.Object) -> None:
    """Smooth shading with sharp edges only where the material changes (the cut rim)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for face in bm.faces:
        face.smooth = True
    for edge in bm.edges:
        faces = edge.link_faces
        edge.smooth = not (len(faces) == 2 and faces[0].material_index != faces[1].material_index)
    bm.to_mesh(obj.data)
    bm.free()


def cavity_shading(obj: bpy.types.Object, rounds: int = 3) -> np.ndarray:
    """Cheap ambient-occlusion stand-in: 1 on convex/flat areas, darker in creases (0.35..1)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    concave = np.zeros(len(bm.verts))
    for v in bm.verts:
        if v.link_edges:
            mean = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            span = max((e.calc_length() for e in v.link_edges), default=1.0) or 1.0
            concave[v.index] = (mean - v.co).dot(v.normal) / span
    neighbours = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    bm.free()
    for _ in range(rounds):
        concave = np.array(
            [(concave[i] + concave[n].sum()) / (1 + len(n)) for i, n in enumerate(neighbours)]
        )
    return np.clip(1.0 - 2.2 * np.clip(concave, 0, None), 0.35, 1.0)


def write_colours(obj: bpy.types.Object, rgb: np.ndarray) -> None:
    mesh = obj.data
    attr = mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    rgba = np.concatenate([rgb, np.ones((len(rgb), 1))], axis=1).astype(np.float32)
    attr.data.foreach_set("color", rgba.ravel())
    mesh.color_attributes.active_color = attr
    mesh.color_attributes.render_color_index = mesh.color_attributes.find("Col")


def export(path: Path, objs: list[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    wanted = {
        "filepath": str(path),
        "export_format": "GLB",
        "use_selection": True,
        "export_apply": False,
        "export_yup": True,
        "export_normals": True,
        "export_texcoords": False,
        "export_morph": True,
        "export_morph_normal": False,
        "export_vertex_color": "ACTIVE",
        "export_all_vertex_colors": False,
        "export_extras": True,
        "export_cameras": False,
        "export_lights": False,
        "export_materials": "EXPORT",
    }
    valid = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    bpy.ops.export_scene.gltf(**{k: v for k, v in wanted.items() if k in valid})


# ---- heart -------------------------------------------------------------------------------
def build_heart(bp3d: Path, obj_dir: Path):
    partof = element_index(bp3d / "partof_element_parts.txt")
    files = lambda ids: [obj_dir / f"{e}.obj" for e in sorted(set(ids))]  # noqa: E731

    cavity = {k: remesh(load(f"{k}_cavity", files([e])), smooth=3) for k, e in CAVITY.items()}
    walls = {
        k: remesh(load(f"{k}_wall", files([e])), voxel=0.5, smooth=1)
        for k, e in ATRIAL_WALL.items()
    }
    vessel_solid = {}
    for name, spec in VESSELS.items():
        ids = list(spec.get("files", []))
        for concept in spec.get("concepts", []):
            ids += partof[concept]
        vessel_solid[name] = remesh(load(f"{name}_solid", files(ids)), smooth=2)

    # landmarks: LV long axis (apex -> mitral valve), valve (AV) plane, four-chamber cut plane
    valve_objs = {k: load(f"valve_{k}", files(v)) for k, v in VALVES.items()}
    mitral = Vector(coords(valve_objs["mitral"]).mean(axis=0))
    av_point = Vector(
        np.vstack([coords(valve_objs["mitral"]), coords(valve_objs["tricuspid"])]).mean(axis=0)
    )
    atria_centre = Vector(
        np.vstack([coords(cavity["left_atrium"]), coords(cavity["right_atrium"])]).mean(axis=0)
    )
    lv = coords(cavity["left_ventricle"])
    _, _, vt = np.linalg.svd(lv - lv.mean(axis=0))
    axis = Vector(vt[0]).normalized()
    if axis.dot(mitral - Vector(lv.mean(axis=0))) < 0:
        axis = -axis  # points from the apex to the base
    apex = Vector(lv[np.argmin(lv @ np.array(axis))])
    length = (mitral - apex).dot(axis)
    av_normal = axis
    centres = [coords(c).mean(axis=0) for c in cavity.values()]
    cut_point, cut_normal = fit_plane(np.vstack([*centres, np.array(apex)]))
    if cut_normal.y > 0:  # BodyParts3D +y is posterior; the normal must face the viewer (anterior)
        cut_normal = -cut_normal
    print(f"LV long axis {length:.1f} mm; cut normal {tuple(round(c, 3) for c in cut_normal)}")

    # venae cavae: crop near the atria (capped ends show the lumen once hollowed)
    chambers = np.vstack([coords(walls["left_atrium"]), coords(walls["right_atrium"])])
    zmin, zmax = chambers[:, 2].min() - VEIN_CROP_MM, chambers[:, 2].max() + VEIN_CROP_MM
    lower = half_space("crop_low", Vector((0, 0, zmin)), Vector((0, 0, -1)))
    upper = half_space("crop_high", Vector((0, 0, zmax)), Vector((0, 0, 1)))
    boolean(vessel_solid["venae_cavae"], lower, "DIFFERENCE")
    boolean(vessel_solid["venae_cavae"], upper, "DIFFERENCE")
    remove(lower, upper)

    # ventricular muscle grown from the cavities, kept out of everything else
    blockers = union("blockers", [*cavity.values(), *walls.values(), *vessel_solid.values()])
    lv_out = offset(cavity["left_ventricle"], "lv_out", WALL_MM["left_ventricle"])
    rv_out = offset(cavity["right_ventricle"], "rv_out", WALL_MM["right_ventricle"])
    lv_myo = boolean(copy(lv_out, "left_ventricle"), blockers, "DIFFERENCE")
    rv_block = union("rv_block", [blockers, lv_out])
    rv_myo = boolean(copy(rv_out, "right_ventricle"), rv_block, "DIFFERENCE")
    av_clip = half_space("av_clip", av_point + av_normal * AV_CLIP_MM, av_normal)
    for myo in (lv_myo, rv_myo):
        boolean(myo, av_clip, "DIFFERENCE")
    remove(av_clip, blockers, rv_block, lv_out, rv_out)

    # hollow great vessels
    solids = {}
    for name, solid in vessel_solid.items():
        lumen = offset(solid, f"{name}_lumen", -VESSEL_WALL_MM)
        solids[name] = boolean(copy(solid, name), lumen, "DIFFERENCE")
        remove(lumen)
    solids["left_ventricle"], solids["right_ventricle"] = lv_myo, rv_myo
    for k, wall in walls.items():
        wall.name = wall.data.name = k
        solids[k] = wall

    # cut every solid along the four-chamber plane; cut faces get the "cut" material
    cut_mat = material("cut")
    front_box = half_space("front_box", cut_point, cut_normal, cut_mat)
    back_box = half_space("back_box", cut_point, -cut_normal, cut_mat)
    halves: dict[str, list[bpy.types.Object]] = {}
    for name, solid in solids.items():
        set_material(solid, material(PART_MATERIAL[name]))
        front = boolean(copy(solid, f"{name}_front"), back_box, "DIFFERENCE")
        back = boolean(copy(solid, f"{name}_back"), front_box, "DIFFERENCE")
        halves[name] = [front, back]
        remove(solid)
    remove(front_box, back_box)

    # small structures are split element by element (thin leaflets and vessels do not cut cleanly)
    def split(name: str, paths: list[Path]):
        front, back = [], []
        for path in paths:
            centre = Vector(coords(tmp := load("tmp", [path])).mean(axis=0))
            remove(tmp)
            (front if (centre - cut_point).dot(cut_normal) > 0 else back).append(path)
        mat = material(PART_MATERIAL[name])
        out = []
        for side, group in (("front", front), ("back", back)):
            obj = load(f"{name}_{side}", group)
            set_material(obj, mat)
            out.append(obj)
        halves[name] = out

    coronary_ids = sorted({e for c in CORONARY_ARTERIES for e in partof[c]})
    split("coronary_arteries", files(coronary_ids))
    split("cardiac_veins", files(CARDIAC_VEINS))
    split("valves", files([e for v in VALVES.values() for e in v] + PAPILLARY))
    for obj in valve_objs.values():
        remove(obj)

    # plaque: a lumpy collar around the LAD, a third of the way from its origin
    lad = load("lad", files([LAD_TRUNK]))
    lad_pts = coords(lad)
    origin = coords(lca := load("lca", files([LCA_TRUNK]))).mean(axis=0)
    remove(lca)
    dist = np.linalg.norm(lad_pts - origin, axis=1)
    order = np.argsort(dist)
    target = dist[order[-1]] * PLAQUE_AT
    near = lad_pts[np.abs(dist - target) < 2.5]
    plaque_centre = Vector(near.mean(axis=0))
    ahead = lad_pts[np.abs(dist - target - 6) < 2.5].mean(axis=0)
    direction = (Vector(ahead) - plaque_centre).normalized()
    radius = float(np.median(np.linalg.norm(near - np.array(plaque_centre), axis=1))) + 0.9
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1.0)
    rng = np.random.default_rng(7)
    for v in bm.verts:
        bump = (
            1
            + 0.18 * math.sin(5 * v.co.x + 2) * math.cos(4 * v.co.y)
            + 0.06 * rng.standard_normal()
        )
        v.co = Vector((v.co.x * radius * bump, v.co.y * radius * bump, v.co.z * 5.5))
    mesh = bpy.data.meshes.new("plaque")
    bm.to_mesh(mesh)
    bm.free()
    plaque = bpy.data.objects.new("plaque", mesh)
    bpy.context.scene.collection.objects.link(plaque)
    plaque.matrix_world = (
        Matrix.Translation(plaque_centre) @ direction.to_track_quat("Z", "Y").to_matrix().to_4x4()
    )
    apply_transform(plaque)
    set_material(plaque, material("plaque"))
    downstream = lad_pts[dist > target + 4]
    remove(lad)

    # decimate, then masks (R fat, G cavity shading, B infarct zone)
    vessel_tree = kdtree(
        np.vstack([coords(o) for k in ("coronary_arteries", "cardiac_veins") for o in halves[k]])
    )
    cavity_tree = kdtree(np.vstack([coords(c) for c in cavity.values()]))
    lad_tree = kdtree(downstream)
    total = 0
    for name, (front, back) in halves.items():
        n_front = sum(len(p.vertices) - 2 for p in front.data.polygons)
        n_back = sum(len(p.vertices) - 2 for p in back.data.polygons)
        budget = HEART_TRIANGLES[name]
        for obj, n in ((front, n_front), (back, n_back)):
            decimate(obj, max(200, int(budget * n / max(1, n_front + n_back))))
            pts = coords(obj)
            muscle = name in ("left_ventricle", "right_ventricle", "left_atrium", "right_atrium")
            fat = np.zeros(len(pts))
            infarct = np.zeros(len(pts))
            if muscle:
                for i, p in enumerate(pts):
                    d_vessel = vessel_tree.find(p)[2]
                    inner = cavity_tree.find(p)[2] < 2.5
                    fat[i] = 0.0 if inner else float(np.clip(1 - (d_vessel - 0.6) / 3.2, 0, 1))
                    if name in ("left_ventricle", "right_ventricle"):
                        infarct[i] = float(np.clip(1 - (lad_tree.find(p)[2] - 5.0) / 9.0, 0, 1))
            shade(obj)
            write_colours(obj, np.column_stack([fat, cavity_shading(obj), infarct]))
            total += sum(len(p.vertices) - 2 for p in obj.data.polygons)
            print(
                f"  {obj.name:24s} {len(obj.data.polygons):6d} faces,",
                [m.name for m in obj.data.materials],
            )
    shade(plaque)
    write_colours(
        plaque,
        np.column_stack(
            [
                np.zeros(len(plaque.data.vertices)),
                cavity_shading(plaque),
                np.zeros(len(plaque.data.vertices)),
            ]
        ),
    )
    print(f"heart: {total} triangles + plaque")

    remove(*cavity.values(), *vessel_solid.values())
    objs = [o for pair in halves.values() for o in pair]
    remove(*[o for o in objs if not len(o.data.polygons)])
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    landmarks = {
        "apex": apex,
        "axis": axis,
        "length": length,
        "av_point": av_point,
        "av_normal": av_normal,
        "atria_centre": atria_centre,
        "cut_point": cut_point,
        "cut_normal": cut_normal,
    }
    return objs, landmarks


def apply_transform(obj: bpy.types.Object) -> None:
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)


def add_beat_keys(obj: bpy.types.Object, lm: dict) -> None:
    """Shape keys for one heartbeat: ventricular systole and atrial contraction (mm frame)."""
    apex, axis, length = lm["apex"], lm["axis"], lm["length"]
    pts = coords(obj)
    systole = pts.copy()
    atrial = pts.copy()
    a = np.array(axis)
    rel = pts - np.array(apex)
    h = rel @ a / length  # 0 at the apex, 1 at the valve plane
    radial = rel - np.outer(rel @ a, a)
    ventricle = np.clip((1.12 - h) / 0.12, 0, 1)  # 1 below the valve plane, fading just above it
    # ventricles: walls move in, the base descends towards the apex, the apex twists
    systole -= radial * (0.11 * ventricle)[:, None]
    systole -= np.outer(
        0.10 * length * np.clip(h, 0, 1.0) * ventricle
        + 0.06 * length * (1 - ventricle) * np.exp(-np.clip(h - 1, 0, None) * 3),
        a,
    )
    angle = 0.10 * (1 - np.clip(h, 0, 1)) * ventricle
    cos, sin = np.cos(angle), np.sin(angle)
    cross = np.cross(a, radial)
    systole += radial * (cos - 1)[:, None] + cross * sin[:, None]
    # atria contract towards their centre just before ventricular systole
    atria = np.clip((h - 0.95) / 0.15, 0, 1) * np.exp(-np.clip(h - 1.6, 0, None) * 4)
    atrial -= (pts - np.array(lm["atria_centre"])) * (0.08 * atria)[:, None]
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    for name, data in (("systole", systole), ("atrial", atrial)):
        key = obj.shape_key_add(name=name, from_mix=False)
        key.data.foreach_set("co", data.ravel())


# ---- skeleton ----------------------------------------------------------------------------
def build_skeleton(bp3d: Path, obj_dir: Path):
    isa = element_index(bp3d / "isa_element_parts.txt")
    partof = element_index(bp3d / "partof_element_parts.txt")
    ids = {e for c in SKELETON_IS_A for e in isa[c]}
    ids |= {e for es in partof.values() for e in es}  # candidates for the foot/hand regex below
    groups: dict[str, list[tuple[Path, str]]] = {"ribcage": [], "skeleton": []}
    seen = set()
    for e in sorted(ids):
        path = obj_dir / f"{e}.obj"
        if not path.exists() or e in seen:
            continue
        name = english_name(path)
        is_bone = any(e in isa[c] for c in SKELETON_IS_A) or FOOT_HAND.search(name)
        if not is_bone or NOT_BONE.search(name):
            continue
        seen.add(e)
        groups["ribcage" if RIBCAGE.search(name) else "skeleton"].append((path, name))
    faces = {
        p: sum(1 for line in p.open(encoding="utf-8") if line.startswith("f "))
        for g in groups.values()
        for p, _ in g
    }
    ratio = SKELETON_TRIANGLES / sum(faces.values())
    bone, cartilage = material("bone"), material("cartilage")
    out = []
    for group, items in groups.items():
        objs = []
        for path, name in items:
            obj = load(name, [path])
            decimate(obj, max(80, int(faces[path] * ratio)))
            obj.data.materials.append(cartilage if CARTILAGE.search(name) else bone)
            objs.append(obj)
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objs:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        joined.name = joined.data.name = group
        shade(joined)
        shade_all = cavity_shading(joined, rounds=4)
        write_colours(
            joined, np.column_stack([np.zeros(len(shade_all)), shade_all, np.zeros(len(shade_all))])
        )
        out.append(joined)
        print(
            f"{group}: {len(items)} bones,",
            sum(len(p.vertices) - 2 for p in joined.data.polygons),
            "triangles",
        )
    return out


# ---- main --------------------------------------------------------------------------------
def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--bp3d", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--skip-skeleton", action="store_true")
    args = parser.parse_args(argv)
    obj_dir = args.bp3d / "obj" / "partof_BP3D_4.0_obj_99"
    if not obj_dir.exists():
        obj_dir = args.bp3d / "partof_BP3D_4.0_obj_99"
    args.out.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    heart, landmarks = build_heart(args.bp3d, obj_dir)

    # one frame for everything: heart centred on the origin, 2 units across (as before)
    lo = np.min([coords(o).min(axis=0) for o in heart], axis=0)
    hi = np.max([coords(o).max(axis=0) for o in heart], axis=0)
    centre = Vector((lo + hi) / 2)
    scale = 2.0 / float(np.max(hi - lo))
    frame = Matrix.Scale(scale, 4) @ Matrix.Translation(-centre)
    for obj in heart:
        obj.data.transform(frame)  # before the shape keys: transform() leaves keys behind
    for key in ("apex", "av_point", "atria_centre", "cut_point"):
        landmarks[key] = frame @ landmarks[key]
    landmarks["length"] *= scale
    for obj in heart:
        add_beat_keys(obj, landmarks)

    # the cut plane as an empty: its +Z (glTF +Y) is the plane normal, towards the viewer
    plane = bpy.data.objects.new("cut_plane", None)
    bpy.context.scene.collection.objects.link(plane)
    plane.matrix_world = (
        Matrix.Translation(landmarks["cut_point"])
        @ landmarks["cut_normal"].to_track_quat("Z", "Y").to_matrix().to_4x4()
    )
    export(args.out / "heart_raw.glb", [*heart, plane])

    if not args.skip_skeleton:
        skeleton = build_skeleton(args.bp3d, obj_dir)
        for obj in skeleton:
            obj.data.transform(frame)
        export(args.out / "skeleton_raw.glb", skeleton)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out / "anatomy.blend"))


if __name__ == "__main__":
    main()
