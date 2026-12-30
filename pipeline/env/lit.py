"""env.blend with the shared shading, sun and sky applied, for generators that do not import look.py: build/env_lit.blend"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from look import *

B = ROOT + "/build/"
bpy.ops.wm.open_mainfile(filepath=B + "env.blend")
for o in list(bpy.context.scene.collection.objects):
    bpy.data.objects.remove(o)
shade()
lights()
setup(512, 384, 32, 4)
for o in bpy.data.collections["mug"].objects:
    o.matrix_world = Matrix.Translation(P(-0.62, 0.36, 3.12)) @ o.matrix_world
bpy.ops.wm.save_as_mainfile(filepath=B + "env_lit.blend", compress=False)
