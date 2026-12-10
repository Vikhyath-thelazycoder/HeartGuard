"""Render the HeartGuard heart with Blender (P12): preview stills and the home-page hero video.

Uses <build>/anatomy.blend from build_anatomy.py. Tissue materials are procedural (wet muscle with
subsurface scattering and a clear coat, fat along the vessels from the COLOR_0 mask, fibrous cut
surface), so nothing here needs textures or a licence beyond BodyParts3D (CC BY 4.0).

    blender -b --factory-startup --python tools/anatomy_model/render_heart.py -- \
        --build <dir> --mode stills|video --out <dir> [--frames N] [--size 1280x720]
Video frames are PNGs; encode them with ffmpeg (see frontend/ASSETS.md).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

FPS = 25
BEAT_FRAMES = 20  # 75 beats per minute


def heartbeat(phase: float) -> tuple[float, float]:
    """(atrial, systole) shape-key weights over one beat, phase 0..1. Mirrors frontend heartMath."""

    def bump(centre: float, width: float) -> float:
        return math.exp(-((phase - centre) ** 2) / (2 * width * width))

    def smooth(a: float, b: float, x: float) -> float:
        t = min(1.0, max(0.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)

    atrial = bump(0.06, 0.045)
    systole = smooth(0.12, 0.3, phase) * (1 - smooth(0.42, 0.62, phase))
    return atrial, systole


def node(tree, kind: str, **inputs):
    n = tree.nodes.new(kind)
    for key, value in inputs.items():
        n.inputs[key].default_value = value
    return n


def tissue(
    name: str, base, *, fat=None, coat=0.6, roughness=0.38, sss=0.12, bump_scale=60.0, fibres=False
):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    tree.links.new(bsdf.outputs[0], out.inputs["Surface"])
    attr = tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    sep = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(attr.outputs["Color"], sep.inputs[0])

    # base colour with a little mottling, darkened in creases (G), fat blended in (R)
    noise = node(tree, "ShaderNodeTexNoise", Scale=bump_scale * 0.08, Detail=6.0)
    mottle = tree.nodes.new("ShaderNodeMix")
    mottle.data_type = "RGBA"
    mottle.inputs["A"].default_value = (*base, 1)
    mottle.inputs["B"].default_value = (base[0] * 0.62, base[1] * 0.5, base[2] * 0.55, 1)
    tree.links.new(noise.outputs["Fac"], mottle.inputs["Factor"])
    colour = mottle.outputs["Result"]
    if fat:
        fatmix = tree.nodes.new("ShaderNodeMix")
        fatmix.data_type = "RGBA"
        lobules = node(tree, "ShaderNodeTexVoronoi", Scale=bump_scale * 0.9)
        fatcol = tree.nodes.new("ShaderNodeMix")
        fatcol.data_type = "RGBA"
        fatcol.inputs["A"].default_value = (*fat, 1)
        fatcol.inputs["B"].default_value = (fat[0] * 0.8, fat[1] * 0.7, fat[2] * 0.5, 1)
        tree.links.new(lobules.outputs["Distance"], fatcol.inputs["Factor"])
        ramp = tree.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.3
        ramp.inputs["From Max"].default_value = 0.85
        tree.links.new(sep.outputs[0], ramp.inputs["Value"])
        tree.links.new(ramp.outputs[0], fatmix.inputs["Factor"])
        tree.links.new(colour, fatmix.inputs["A"])
        tree.links.new(fatcol.outputs["Result"], fatmix.inputs["B"])
        colour = fatmix.outputs["Result"]
    ao = tree.nodes.new("ShaderNodeMix")
    ao.data_type = "RGBA"
    ao.blend_type = "MULTIPLY"
    ao.inputs["Factor"].default_value = 1.0
    tree.links.new(colour, ao.inputs["A"])
    tree.links.new(sep.outputs[1], ao.inputs["B"])
    tree.links.new(ao.outputs["Result"], bsdf.inputs["Base Color"])

    # surface detail: fine bump, plus muscle-fibre striations on the cut
    detail = node(tree, "ShaderNodeTexNoise", Scale=bump_scale, Detail=8.0, Roughness=0.6)
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.01
    if fibres:
        wave = tree.nodes.new("ShaderNodeTexWave")
        wave.inputs["Scale"].default_value = bump_scale * 0.35
        wave.inputs["Distortion"].default_value = 6.0
        wave.inputs["Detail"].default_value = 4.0
        mix = tree.nodes.new("ShaderNodeMix")
        mix.inputs["Factor"].default_value = 0.6
        tree.links.new(detail.outputs["Fac"], mix.inputs["A"])
        tree.links.new(wave.outputs["Fac"], mix.inputs["B"])
        tree.links.new(mix.outputs["Result"], bump.inputs["Height"])
        bump.inputs["Strength"].default_value = 0.45
    else:
        tree.links.new(detail.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.25, 0.15)
    bsdf.inputs["Subsurface Scale"].default_value = 0.03
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    return mat


def materials() -> None:
    fat = (0.78, 0.55, 0.22)
    tissue("myocardium", (0.16, 0.012, 0.016), fat=fat, sss=0.06)
    tissue("atrium", (0.19, 0.02, 0.026), fat=fat, roughness=0.34, sss=0.06)
    tissue("aorta", (0.42, 0.16, 0.13), coat=0.55, roughness=0.4, sss=0.12, bump_scale=30)
    tissue("pulmonary", (0.32, 0.10, 0.11), coat=0.55, roughness=0.4, sss=0.12, bump_scale=30)
    tissue("vein", (0.14, 0.04, 0.08), coat=0.7, roughness=0.3)
    tissue("coronary_artery", (0.40, 0.03, 0.035), coat=0.8, roughness=0.25)
    tissue("coronary_vein", (0.09, 0.04, 0.12), coat=0.8, roughness=0.25)
    tissue("valve", (0.78, 0.62, 0.52), coat=0.5, roughness=0.45, sss=0.3)
    tissue("plaque", (0.78, 0.58, 0.22), coat=0.3, roughness=0.6, sss=0.2, bump_scale=120)
    tissue(
        "cut", (0.13, 0.012, 0.014), coat=0.5, roughness=0.48, sss=0.05, bump_scale=90, fibres=True
    )


def stage(size: tuple[int, int], samples: int) -> bpy.types.Object:
    scene = bpy.context.scene
    # Cycles on the GPU: EEVEE has no GPU context in background mode on macOS (renders black)
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("METAL", "OPTIX", "CUDA", "HIP"):
        try:
            prefs.compute_device_type = backend
            break
        except TypeError:
            continue
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
    scene.cycles.device = "GPU" if any(d.type != "CPU" for d in prefs.devices) else "CPU"
    scene.cycles.samples = samples
    print("Cycles device:", scene.cycles.device, [d.name for d in prefs.devices if d.use])
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.fps = FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = (
        "AgX - Punchy"
        if "AgX - Punchy"
        in [
            i.identifier
            for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["look"].enum_items
        ]
        else "None"
    )

    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.006, 0.003, 0.004, 1)
    bg.inputs["Strength"].default_value = 1.0

    def area(name, location, energy, colour, size):
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.color, light.size = energy, colour, size
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (
            (Vector((0, 0, 0)) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
        )

    area("key", (-3.5, -4.5, 3.5), 900, (1.0, 0.93, 0.88), 3.0)
    area("rim", (4.0, 3.5, 2.0), 1400, (1.0, 0.45, 0.42), 2.0)
    area("fill", (3.5, -4.0, -1.5), 180, (0.75, 0.82, 1.0), 4.0)
    area("top", (0, 0, 6), 250, (1.0, 0.95, 0.9), 4.0)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 85
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def look_at(cam: bpy.types.Object, eye: Vector, target: Vector | None = None) -> None:
    target = Vector((0, 0, 0)) if target is None else target
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=["stills", "video"], default="stills")
    parser.add_argument("--frames", type=int, default=200)
    parser.add_argument("--size", default="1280x720")
    parser.add_argument("--samples", type=int, default=48)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(args.build / "anatomy.blend"))
    plane = bpy.data.objects["cut_plane"]
    plane_normal = (plane.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or obj.name in ("ribcage", "skeleton"):
            bpy.data.objects.remove(obj)
    materials()
    size = tuple(int(v) for v in args.size.split("x"))
    cam = stage(size, args.samples)
    heart = [o for o in bpy.data.objects if o.type == "MESH"]

    def set_beat(atrial: float, systole: float) -> None:
        for obj in heart:
            keys = obj.data.shape_keys
            if keys:
                keys.key_blocks["atrial"].value = atrial
                keys.key_blocks["systole"].value = systole

    if args.mode == "stills":
        views = {
            "front": (Vector((0, -7.5, 0.6)), None, 0, 0),
            "three_quarter": (Vector((4.6, -5.6, 1.6)), None, 0, 0),
            "systole": (Vector((0, -7.5, 0.6)), None, 0, 1),
            "cut_back": (plane_normal * 7.5, "_front", 0, 0),
            "cut_front": (-plane_normal * 7.5, "_back", 0, 0),
        }
        for name, (eye, hide, atrial, systole) in views.items():
            for obj in heart:
                obj.hide_render = bool(hide and obj.name.endswith(hide)) or (
                    hide == "_front" and obj.name == "plaque"
                )
            set_beat(atrial, systole)
            look_at(cam, eye)
            bpy.context.scene.render.filepath = str(args.out / f"{name}.png")
            bpy.ops.render.render(write_still=True)
        return

    # video: a seamless loop, one full turn over N frames, beating at 75/min
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, args.frames
    radius, height, offset = 11.5, 0.6, 1.0  # heart whole, at ~70% of the width
    for f in range(args.frames):
        target = args.out / f"frame_{f:04d}.png"
        if target.exists():  # resume after an interrupted run
            continue
        scene.frame_set(f + 1)
        atrial, systole = heartbeat((f % BEAT_FRAMES) / BEAT_FRAMES)
        set_beat(atrial, systole)
        angle = -math.pi / 2 + 0.55 * math.sin(2 * math.pi * f / args.frames)
        look_at(
            cam,
            Vector((radius * math.cos(angle) - offset, radius * math.sin(angle), height)),
            Vector((-offset, 0, 0.05)),
        )
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
