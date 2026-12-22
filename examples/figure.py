# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the plain mannequin used in the examples: one mesh, quads, mirror symmetric, no UVs, no seams.

    blender -b --factory-startup --python examples/figure.py -- figure.blend
"""
import sys
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
J = dict(hip=(0, 0, .98, .115, .1), waist=(0, 0, 1.14, .095, .075), chest=(0, 0, 1.33, .13, .1), collar=(0, .01, 1.46, .07, .06), neck=(0, .01, 1.54, .045, .045), head=(0, -.01, 1.66, .085, .1), crown=(0, 0, 1.76, .06, .07),
         thigh=(.1, 0, .86, .078, .08), knee=(.115, .005, .5, .05, .055), shin=(.12, .02, .34, .05, .055), ankle=(.125, .03, .1, .032, .036), ball=(.13, -.06, .045, .04, .03), toe=(.135, -.14, .03, .035, .02),
         shoulder=(.17, .01, 1.42, .05, .05), elbow=(.42, .02, 1.41, .036, .036), wrist=(.65, .005, 1.4, .024, .028), palm=(.72, 0, 1.395, .02, .042), tips=(.82, -.005, 1.39, .012, .03))
B = "hip waist,waist chest,chest collar,collar neck,neck head,head crown,hip thigh,thigh knee,knee shin,shin ankle,ankle ball,ball toe,collar shoulder,shoulder elbow,elbow wrist,wrist palm,palm tips"
names = list(J)
m = bpy.data.meshes.new("Figure")
m.from_pydata([J[n][:3] for n in names], [tuple(names.index(x) for x in b.split()) for b in B.split(",")], [])
o = bpy.data.objects.new("Figure", m)
bpy.context.collection.objects.link(o)
bpy.context.view_layer.objects.active = o
o.select_set(True)
mi = o.modifiers.new("Mirror", "MIRROR")
mi.use_clip = True
o.modifiers.new("Skin", "SKIN").use_smooth_shade = True
o.modifiers.new("Subdivision", "SUBSURF").levels = 2
for s, n in zip(m.skin_vertices[0].data, names):
    s.radius = J[n][3:]
    s.use_root = n == "hip"
for x in list(o.modifiers):
    bpy.ops.object.modifier_apply(modifier=x.name)
# the skin modifier is symmetric only up to rounding: rebuild the left side as an exact reflection
import bmesh
bm = bmesh.new()
bm.from_mesh(m)
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True, dist=1e-4)
bmesh.ops.mirror(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], axis="X", merge_dist=1e-4)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(m)
print("faces", len(m.polygons), "quads", sum(len(p.vertices) == 4 for p in m.polygons), "size", [round(x, 2) for x in o.dimensions])
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
