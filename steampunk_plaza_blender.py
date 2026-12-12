"""
Steampunk Astrolabe Boulevard — High-Detail Procedural Blender Cycles Scene
Designed for headless Cycles rendering (GitHub Actions / Local PC) & Unreal Engine export.
Zero external assets: all geometry, PBR shaders, volumetrics, and compositor glare are 100% procedural.
"""

import bpy
import bmesh
import math
import os
import random

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for col in list(bpy.data.collections):
    bpy.data.collections.remove(col)

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 48
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.02
scene.cycles.use_denoising = True
if hasattr(scene.cycles, 'denoiser'):
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 3
scene.cycles.volume_bounces = 1

scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.abspath("renders/render_0001.png")

vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items]
scene.view_settings.view_transform = 'AgX' if 'AgX' in vt_items else 'Filmic'
scene.view_settings.look = 'AgX - Medium High Contrast' if 'AgX' in vt_items else 'Medium High Contrast'
scene.view_settings.exposure = -0.35

scene.use_nodes = True
cn = scene.node_tree.nodes
cl = scene.node_tree.links
cn.clear()
c_rl = cn.new("CompositorNodeRLayers")
c_glare = cn.new("CompositorNodeGlare")
c_glare.glare_type = 'FOG_GLOW'
c_glare.quality = 'HIGH'
c_glare.threshold = 1.15
c_glare.size = 7
c_glare.mix = -0.25
c_comp = cn.new("CompositorNodeComposite")
cl.new(c_rl.outputs['Image'], c_glare.inputs['Image'])
cl.new(c_glare.outputs['Image'], c_comp.inputs['Image'])

world = bpy.data.worlds.new("SteampunkSky")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()

w_out = wn.new("ShaderNodeOutputWorld")
w_bg = wn.new("ShaderNodeBackground")
w_sky = wn.new("ShaderNodeTexSky")
w_sky.sky_type = 'NISHITA'
w_sky.sun_disc = True
w_sky.sun_size = math.radians(1.6)
w_sky.sun_intensity = 1.4
w_sky.sun_elevation = math.radians(9.5)
w_sky.sun_rotation = math.radians(187.0)
w_sky.air_density = 1.15
w_sky.dust_density = 1.65
w_sky.ozone_density = 1.2
w_bg.inputs['Strength'].default_value = 0.75
wl.new(w_sky.outputs['Color'], w_bg.inputs['Color'])
wl.new(w_bg.outputs['Background'], w_out.inputs['Surface'])

def make_pbr_mat(name, base_color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission:
        key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[key].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat

def make_wet_cobble_mat():
    mat = bpy.data.materials.new("WetCobblestone")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    tex_coord = nodes.new("ShaderNodeTexCoord")
    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 34.0
    vor.inputs['Randomness'].default_value = 0.42
    links.new(tex_coord.outputs['Object'], vor.inputs['Vector'])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = 4.2
    noise.inputs['Detail'].default_value = 7.0
    noise.inputs['Roughness'].default_value = 0.6
    links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])

    puddle_ramp = nodes.new("ShaderNodeValToRGB")
    puddle_ramp.color_ramp.elements[0].position = 0.45
    puddle_ramp.color_ramp.elements[0].color = (0.015, 0.015, 0.015, 1.0)
    puddle_ramp.color_ramp.elements[1].position = 0.56
    puddle_ramp.color_ramp.elements[1].color = (0.28, 0.28, 0.28, 1.0)
    links.new(noise.outputs['Fac'], puddle_ramp.inputs['Fac'])
    links.new(puddle_ramp.outputs['Color'], bsdf.inputs['Roughness'])

    col_ramp = nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].position = 0.03
    col_ramp.color_ramp.elements[0].color = (0.015, 0.015, 0.02, 1.0)
    col_ramp.color_ramp.elements[1].position = 0.22
    col_ramp.color_ramp.elements[1].color = (0.12, 0.11, 0.10, 1.0)
    links.new(vor.outputs['Distance'], col_ramp.inputs['Fac'])
    links.new(col_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    bump_mask = nodes.new("ShaderNodeMath")
    bump_mask.operation = 'MULTIPLY'
    links.new(vor.outputs['Distance'], bump_mask.inputs[0])
    links.new(puddle_ramp.outputs['Color'], bump_mask.inputs[1])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 1.2
    bump.inputs['Distance'].default_value = 0.04
    links.new(bump_mask.outputs['Value'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

def make_stone_mat(name, col_a, col_b, roughness=0.78):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    tc = nodes.new("ShaderNodeTexCoord")
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs['Scale'].default_value = 3.5
    n.inputs['Detail'].default_value = 6.0
    links.new(tc.outputs['Object'], n.inputs['Vector'])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (*col_a, 1.0)
    mix.inputs[2].default_value = (*col_b, 1.0)
    links.new(n.outputs['Fac'], mix.inputs['Fac'])
    links.new(mix.outputs['Color'], bsdf.inputs['Base Color'])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs['Strength'].default_value = 0.22
    bump.inputs['Distance'].default_value = 0.02
    links.new(n.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

def make_volume_fog_mat():
    mat = bpy.data.materials.new("AtmosphereVolume")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    vol = nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs['Color'].default_value = (0.95, 0.88, 0.76, 1.0)
    vol.inputs['Density'].default_value = 0.0065
    vol.inputs['Anisotropy'].default_value = 0.62
    links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat

def make_steam_mat():
    mat = bpy.data.materials.new("SteamVolume")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    vol = nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs['Color'].default_value = (0.96, 0.96, 0.98, 1.0)
    vol.inputs['Anisotropy'].default_value = 0.35
    tc = nodes.new("ShaderNodeTexCoord")
    grad = nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = 'SPHERICAL'
    map_n = nodes.new("ShaderNodeMapping")
    map_n.inputs['Location'].default_value = (-0.5, -0.5, -0.5)
    map_n.inputs['Scale'].default_value = (2.0, 2.0, 2.0)
    links.new(tc.outputs['Generated'], map_n.inputs['Vector'])
    links.new(map_n.outputs['Vector'], grad.inputs['Vector'])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs['Scale'].default_value = 4.5
    noise.inputs['Detail'].default_value = 5.0
    links.new(tc.outputs['Object'], noise.inputs['Vector'])
    mult = nodes.new("ShaderNodeMath")
    mult.operation = 'MULTIPLY'
    links.new(grad.outputs['Fac'], mult.inputs[0])
    links.new(noise.outputs['Fac'], mult.inputs[1])
    gain = nodes.new("ShaderNodeMath")
    gain.operation = 'MULTIPLY'
    gain.inputs[1].default_value = 3.2
    links.new(mult.outputs['Value'], gain.inputs[0])
    links.new(gain.outputs['Value'], vol.inputs['Density'])
    links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat

MAT_COBBLE = make_wet_cobble_mat()
MAT_BRASS = make_pbr_mat("Brass", (0.76, 0.54, 0.19), metallic=0.96, roughness=0.22)
MAT_COPPER = make_pbr_mat("Copper", (0.74, 0.38, 0.20), metallic=0.92, roughness=0.25)
MAT_IRON = make_pbr_mat("DarkIron", (0.06, 0.065, 0.075), metallic=0.82, roughness=0.36)
MAT_RAIL = make_pbr_mat("SteelRail", (0.74, 0.77, 0.80), metallic=0.98, roughness=0.12)
MAT_STONE = make_stone_mat("Stone", (0.28, 0.26, 0.24), (0.40, 0.37, 0.33))
MAT_DARK_STONE = make_stone_mat("DarkStone", (0.12, 0.12, 0.13), (0.22, 0.21, 0.20))
MAT_GREEN_WOOD = make_pbr_mat("EmeraldWood", (0.025, 0.065, 0.05), metallic=0.05, roughness=0.38)
MAT_OAK = make_pbr_mat("OakWood", (0.16, 0.09, 0.05), roughness=0.60)
MAT_ROOF = make_pbr_mat("RoofSlate", (0.07, 0.08, 0.11), metallic=0.10, roughness=0.48)
MAT_CYAN = make_pbr_mat("CyanCrystal", (0.15, 0.92, 0.95), roughness=0.08, emission=(0.20, 0.95, 1.0), emission_strength=16.0)
MAT_WARM = make_pbr_mat("WarmWindow", (1.0, 0.78, 0.38), roughness=0.15, emission=(1.0, 0.76, 0.34), emission_strength=7.5)
MAT_HEADLIGHT = make_pbr_mat("Headlight", (1.0, 0.92, 0.75), roughness=0.1, emission=(1.0, 0.86, 0.52), emission_strength=18.0)
MAT_RED_BANNER = make_pbr_mat("RedBanner", (0.58, 0.08, 0.07), roughness=0.75)
MAT_TEAL_BANNER = make_pbr_mat("TealBanner", (0.07, 0.30, 0.28), roughness=0.75)
MAT_CAR_BODY = make_pbr_mat("CarCrimson", (0.30, 0.06, 0.06), metallic=0.65, roughness=0.24)
MAT_STEAM = make_steam_mat()

POTION_MATS = [
    make_pbr_mat("PotionAmber", (1.0, 0.55, 0.12), roughness=0.1, emission=(1.0, 0.55, 0.12), emission_strength=4.5),
    make_pbr_mat("PotionRuby", (0.95, 0.12, 0.20), roughness=0.1, emission=(0.95, 0.12, 0.20), emission_strength=4.5),
    make_pbr_mat("PotionCyan", (0.15, 0.85, 0.95), roughness=0.1, emission=(0.15, 0.85, 0.95), emission_strength=4.5),
    make_pbr_mat("PotionEmerald", (0.15, 0.88, 0.35), roughness=0.1, emission=(0.15, 0.88, 0.35), emission_strength=4.5),
]

def add_bevel(obj, width=0.03, segments=2):
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = width
    bev.segments = segments

def add_box(name, mat, loc, scale, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    if bevel > 0:
        add_bevel(obj, bevel, 2)
    return obj

def add_cyl(name, mat, loc, radius, depth, rot=(0, 0, 0), verts=28):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj

def add_cone(name, mat, loc, r1, r2, depth, rot=(0, 0, 0), verts=24):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj

def add_torus(name, mat, loc, major_r, minor_r, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major_r, minor_radius=minor_r, major_segments=64, minor_segments=16, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj

def create_toothed_gear(name, mat, loc, outer_r, inner_r, depth, teeth=20):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    segs = teeth * 4
    hz = depth * 0.5
    v_front_in, v_front_out, v_back_in, v_back_out = [], [], [], []
    for i in range(segs):
        ang = (i / segs) * math.pi * 2
        phase = i % 4
        r_out = outer_r if phase in (1, 2) else outer_r * 0.86
        ca, sa = math.cos(ang), math.sin(ang)
        v_front_in.append(bm.verts.new((ca * inner_r, hz, sa * inner_r)))
        v_front_out.append(bm.verts.new((ca * r_out, hz, sa * r_out)))
        v_back_in.append(bm.verts.new((ca * inner_r, -hz, sa * inner_r)))
        v_back_out.append(bm.verts.new((ca * r_out, -hz, sa * r_out)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((v_front_in[i], v_front_out[i], v_front_out[j], v_front_in[j]))
        bm.faces.new((v_back_in[j], v_back_out[j], v_back_out[i], v_back_in[i]))
        bm.faces.new((v_front_out[i], v_back_out[i], v_back_out[j], v_front_out[j]))
        bm.faces.new((v_back_in[i], v_front_in[i], v_front_in[j], v_back_in[j]))
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    for sp in range(3):
        add_box(f"{name}_Spoke_{sp}", mat, loc, (inner_r * 1.95, depth * 0.65, outer_r * 0.12), (0, sp * math.pi / 3, 0))
    return obj

add_box("BoulevardGround", MAT_COBBLE, (0, 25, -0.05), (42, 105, 0.1))
for rx in (-1.05, 1.05):
    add_box(f"TramRail_{rx}", MAT_RAIL, (rx, 24, 0.025), (0.09, 96, 0.05), bevel=0.01)

add_box("AtmosphereDomain", make_volume_fog_mat(), (0, 42, 18), (64, 120, 48))

AY = 34.0
add_cyl("Plinth_Step1", MAT_DARK_STONE, (0, AY, 0.22), 4.3, 0.44, verts=48)
add_cyl("Plinth_Step2", MAT_DARK_STONE, (0, AY, 0.62), 3.6, 0.36, verts=48)
add_cyl("Plinth_Step3", MAT_DARK_STONE, (0, AY, 1.02), 2.9, 0.44, verts=48)
add_box("Plinth_Core", MAT_DARK_STONE, (0, AY, 2.0), (2.6, 2.6, 1.8), bevel=0.05)
add_box("Plinth_BrassBand", MAT_BRASS, (0, AY, 2.0), (2.75, 2.75, 0.18), bevel=0.02)
add_cyl("Plinth_Pedestal", MAT_BRASS, (0, AY, 3.25), 0.72, 0.7)
add_torus("Plinth_CyanRing", MAT_CYAN, (0, AY, 0.08), 4.8, 0.04)

AZ = 7.2
add_torus("Armillary_Ring1", MAT_BRASS, (0, AY, AZ), 3.6, 0.11, (0.25, 0.4, 0.2))
add_torus("Armillary_Ring2", MAT_BRASS, (0, AY, AZ), 3.1, 0.09, (1.15, 0.2, -0.5))
add_torus("Armillary_Ring3", MAT_BRASS, (0, AY, AZ), 2.55, 0.08, (0.7, 1.1, 0.6))
add_torus("Armillary_Ring4", MAT_BRASS, (0, AY, AZ), 3.7, 0.10, (math.pi/2, 0, 0))
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.95, location=(0, AY, AZ))
crys = bpy.context.active_object
crys.scale = (0.75, 0.75, 1.35)
crys.data.materials.append(MAT_CYAN)

for i, y in enumerate([6.5, 17.5, 28.5, 39.5]):
    for side in (-1, 1):
        lx = side * 7.8
        add_cyl(f"LampBase_{side}_{i}", MAT_IRON, (lx, y, 0.35), 0.23, 0.7)
        add_cyl(f"LampCollar_{side}_{i}", MAT_BRASS, (lx, y, 0.75), 0.17, 0.12)
        add_cyl(f"LampPost_{side}_{i}", MAT_IRON, (lx, y, 2.7), 0.085, 3.9)
        add_box(f"LampBar_{side}_{i}", MAT_IRON, (lx, y, 4.2), (0.56, 0.08, 0.08))
        add_cyl(f"LampCap_{side}_{i}", MAT_BRASS, (lx, y, 4.7), 0.23, 0.14)
        add_cone(f"LampTop_{side}_{i}", MAT_IRON, (lx, y, 5.72), 0.27, 0.0, 0.52)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.35, location=(lx, y, 5.15))
        lc = bpy.context.active_object
        lc.scale = (0.8, 0.8, 1.2)
        lc.data.materials.append(MAT_CYAN)
        for r in range(4):
            a = r * math.pi * 0.5 + 0.4
            add_cyl(f"LampRib_{side}_{i}_{r}", MAT_IRON, (lx + math.cos(a)*0.24, y + math.sin(a)*0.24, 5.15), 0.015, 0.72)
        if i < 3:
            bpy.ops.object.light_add(type='POINT', location=(lx, y, 5.15))
            lt = bpy.context.active_object
            lt.data.energy = 240.0
            lt.data.color = (0.20, 0.92, 0.96)
            lt.data.shadow_soft_size = 0.25

random.seed(42)
def add_building(x_side, y_center, width, height, sign_text, has_banner):
    bx = x_side * (11.5 + width * 0.5)
    face_x = x_side * 11.5
    d = -x_side
    add_box(f"Bldg_{x_side}_{y_center}", MAT_STONE, (bx, y_center, height*0.5), (width, 11.5, height), bevel=0.05)
    add_box(f"ShopFront_{x_side}_{y_center}", MAT_GREEN_WOOD, (face_x - d*0.15, y_center, 2.3), (0.4, 11.2, 4.6), bevel=0.03)
    add_box(f"PilasterA_{x_side}_{y_center}", MAT_DARK_STONE, (face_x + d*0.12, y_center - 5.2, 2.5), (0.65, 0.9, 5.0), bevel=0.04)
    add_box(f"PilasterB_{x_side}_{y_center}", MAT_DARK_STONE, (face_x + d*0.12, y_center + 5.2, 2.5), (0.65, 0.9, 5.0), bevel=0.04)
    add_box(f"ShopBack_{x_side}_{y_center}", MAT_WARM, (face_x - d*0.02, y_center, 2.0), (0.06, 8.0, 2.8))
    for shelf_i in range(3):
        sz = 1.0 + shelf_i * 0.85
        add_box(f"Shelf_{x_side}_{y_center}_{shelf_i}", MAT_OAK, (face_x + d*0.18, y_center, sz), (0.35, 7.8, 0.06))
        for b_i in range(9):
            by = y_center - 3.4 + b_i * 0.85
            pmat = random.choice(POTION_MATS)
            add_cyl(f"Bottle_{x_side}_{y_center}_{shelf_i}_{b_i}", pmat, (face_x + d*0.20, by, sz + 0.22), 0.11, 0.36, verts=12)
    add_box(f"Awning_{x_side}_{y_center}", MAT_ROOF, (face_x + d*1.15, y_center, 3.85), (2.3, 10.6, 0.12), (0, -x_side*0.35, 0))
    if sign_text:
        add_box(f"SignBoard_{x_side}_{y_center}", MAT_IRON, (face_x + d*0.16, y_center, 4.72), (0.14, 8.2, 1.0), bevel=0.02)
        bpy.ops.object.text_add(location=(face_x + d*0.25, y_center, 4.55), rotation=(math.pi/2, 0, -math.pi/2 if x_side > 0 else math.pi/2))
        txt = bpy.context.active_object
        txt.data.body = sign_text
        txt.data.align_x = 'CENTER'
        txt.data.size = 0.56
        txt.data.extrude = 0.03
        txt.data.materials.append(MAT_BRASS)
    add_box(f"BalconyDeck_{x_side}_{y_center}", MAT_DARK_STONE, (face_x + d*0.35, y_center, 5.5), (0.95, 11.5, 0.32), bevel=0.03)
    add_box(f"BalconyRail_{x_side}_{y_center}", MAT_IRON, (face_x + d*0.75, y_center, 6.55), (0.10, 10.8, 0.10))
    for bz in range(-9, 10):
        add_cyl(f"Baluster_{x_side}_{y_center}_{bz}", MAT_IRON, (face_x + d*0.75, y_center + bz*0.55, 6.08), 0.025, 0.95, verts=8)
    for row in range(2):
        for col in (-1, 0, 1):
            wz, wy = 7.4 + row*3.8, y_center + col*3.4
            add_box(f"WinFrame_{x_side}_{y_center}_{row}_{col}", MAT_DARK_STONE, (face_x + d*0.04, wy, wz), (0.32, 1.85, 2.55), bevel=0.03)
            add_box(f"WinGlow_{x_side}_{y_center}_{row}_{col}", MAT_WARM, (face_x + d*0.12, wy, wz), (0.20, 1.45, 2.15))
            add_box(f"WinSill_{x_side}_{y_center}_{row}_{col}", MAT_DARK_STONE, (face_x + d*0.18, wy, wz - 1.25), (0.42, 2.05, 0.20), bevel=0.02)
    add_cyl(f"PipeV_{x_side}_{y_center}", MAT_COPPER, (face_x + d*0.18, y_center - 5.2, height*0.5), 0.12, height)
    add_box(f"Roof_{x_side}_{y_center}", MAT_ROOF, (bx, y_center, height + 1.4), (width*0.92, 11.4, 2.8), bevel=0.06)
    if has_banner:
        add_box(f"BannerR_{x_side}_{y_center}", MAT_RED_BANNER, (face_x + d*0.85, y_center - 1.2, 8.6), (0.08, 1.6, 3.6))
        add_box(f"BannerT_{x_side}_{y_center}", MAT_TEAL_BANNER, (face_x + d*0.85, y_center + 2.4, 11.4), (0.08, 1.5, 3.2))

add_building(-1, 8,  8, 15, "CLOCKWORK SONG", False)
add_building(-1, 20, 8, 16, None, True)
add_building( 1, 8,  8, 15, "ALEMBIC & DAUGHTERS", True)
add_building( 1, 20, 8, 16, "STARGLASS", False)

BY = 17.5
for i in range(-8, 9):
    ang = i * 0.095
    ax = math.sin(ang) * 18.0
    az = 8.8 + (math.cos(ang) - 0.72) * 9.5
    add_box(f"ArchBot_{i}", MAT_IRON, (ax, BY, az), (1.85, 0.9, 0.30), (0, ang, 0), bevel=0.02)
    add_box(f"ArchTop_{i}", MAT_IRON, (ax, BY, az + 1.35), (1.85, 0.9, 0.26), (0, ang, 0), bevel=0.02)
    add_box(f"ArchCyan_{i}", MAT_CYAN, (ax, BY - 0.38, az - 0.24), (1.85, 0.12, 0.12), (0, ang, 0))

for gx, gz, gs in [(-3.0, 12.8, 1.75), (1.0, 13.1, 1.95), (4.4, 12.1, 1.2)]:
    create_toothed_gear(f"BridgeGear_{gx}", MAT_BRASS, (gx, BY, gz), gs, gs*0.72, 0.22, teeth=22)
    add_cyl(f"GearHub_{gx}", MAT_IRON, (gx, BY, gz), gs*0.18, 0.36, (math.pi/2, 0, 0))

CX, CY, CA = 3.8, 14.0, -0.18
def cpos(lx, ly, lz):
    return (CX + lx*math.cos(CA) - ly*math.sin(CA), CY + lx*math.sin(CA) + ly*math.cos(CA), lz)

add_box("Car_Chassis", MAT_CAR_BODY, cpos(0, 0.2, 0.72), (1.65, 3.5, 0.48), (0, 0, CA), bevel=0.04)
add_box("Car_Seat", MAT_OAK, cpos(0, 0.75, 1.15), (1.45, 1.2, 0.42), (0, 0, CA), bevel=0.04)
add_cyl("Car_Boiler", MAT_BRASS, cpos(0, -0.85, 1.32), 0.59, 1.75, (math.pi/2, 0, CA))
for bz in (-0.35, -0.85, -1.35):
    add_cyl(f"Car_Band_{bz}", MAT_IRON, cpos(0, bz, 1.32), 0.61, 0.08, (math.pi/2, 0, CA))
add_cyl("Car_Smokebox", MAT_IRON, cpos(0, -1.74, 1.32), 0.55, 0.08, (math.pi/2, 0, CA))
add_cyl("Car_Chimney", MAT_IRON, cpos(0, -1.22, 2.35), 0.13, 1.35)
add_cyl("Car_ChimneyRim", MAT_BRASS, cpos(0, -1.22, 3.02), 0.17, 0.14)
for hx in (-0.66, 0.66):
    add_cyl(f"Car_Lamp_{hx}", MAT_BRASS, cpos(hx, -1.72, 1.12), 0.14, 0.28, (math.pi/2, 0, CA))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, location=cpos(hx, -1.86, 1.12))
    bpy.context.active_object.data.materials.append(MAT_HEADLIGHT)
for wx, wy in [(-0.95, -1.15), (0.95, -1.15), (-0.95, 1.25), (0.95, 1.25)]:
    rx, ry, rz = cpos(wx, wy, 0.56)
    add_torus(f"Wheel_{wx}_{wy}", MAT_IRON, (rx, ry, rz), 0.50, 0.09, (0, math.pi/2, CA))
    add_cyl(f"Hub_{wx}_{wy}", MAT_BRASS, (rx, ry, rz), 0.11, 0.22, (0, math.pi/2, CA))
    for sp in range(6):
        add_box(f"Spoke_{wx}_{wy}_{sp}", MAT_BRASS, (rx, ry, rz), (0.04, 0.92, 0.04), (sp*math.pi/6, 0, CA))
add_box("Car_Canopy", MAT_ROOF, cpos(0, 0.80, 2.48), (1.82, 1.75, 0.10), (0, 0, CA), bevel=0.02)

for p in range(6):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45 + p*0.28, location=(CX - 0.25 - p*0.15, CY - 1.22 - p*0.12, 3.35 + p*0.85))
    bpy.context.active_object.data.materials.append(MAT_STEAM)

add_box("Cathedral_Base", MAT_STONE, (0, 92, 14), (12, 12, 28), bevel=0.1)
add_cyl("Cathedral_Drum", MAT_STONE, (0, 92, 31), 4.25, 12, verts=32)
add_cone("Cathedral_Spire", MAT_ROOF, (0, 92, 41), 4.5, 0.0, 12)
add_torus("Cathedral_Armillary", MAT_BRASS, (0, 92, 51), 4.2, 0.18, (0.4, 0.3, 0.2))
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.4, location=(0, 92, 51))
bpy.context.active_object.data.materials.append(MAT_CYAN)

for sx, sy, sh in [(-18, 84, 34), (18, 84, 36), (-32, 78, 28), (30, 76, 30)]:
    add_box(f"Spire_{sx}", MAT_STONE, (sx, sy, sh*0.4), (6.5, 6.5, sh*0.8), bevel=0.08)
    add_cone(f"SpireCone_{sx}", MAT_ROOF, (sx, sy, sh*0.8 + 5.5), 3.6, 0.0, 11)
    add_box(f"SpireWin_{sx}", MAT_WARM, (sx, sy - 3.3, sh*0.65), (1.4, 0.3, 2.4))

for ix, iy, iz, sc in [(-26, 75, 36, 1.15), (34, 78, 38, 0.95)]:
    add_cone(f"IslandRock_{ix}", MAT_DARK_STONE, (ix, iy, iz - 3.5*sc), 5.0*sc, 0.0, 7.0*sc, (math.pi, 0, 0))
    add_box(f"IslandKeep_{ix}", MAT_STONE, (ix, iy, iz + 2.8*sc), (5*sc, 5*sc, 4.5*sc))
    add_cone(f"IslandSpire_{ix}", MAT_ROOF, (ix, iy, iz + 6.5*sc), 2.7*sc, 0.0, 5*sc)

bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(16, 68, 26))
zep = bpy.context.active_object
zep.scale = (7.2, 2.6, 2.6)
zep.rotation_euler = (0, 0, -0.35)
zep.data.materials.append(MAT_STONE)

bpy.ops.object.camera_add(location=(0.0, -4.2, 2.35), rotation=(math.radians(83.0), 0.0, 0.0))
cam = bpy.context.active_object
cam.name = "HeroCamera"
cam.data.lens = 26.0
scene.camera = cam

if __name__ == "__main__":
    os.makedirs("renders", exist_ok=True)
    bpy.ops.render.render(write_still=True)
