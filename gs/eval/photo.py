"""Develop linear float images like the offline stills (AgX, same exposure and white balance): photo.py out.jpg in.f32 w h channels [exposure]"""

import bpy, sys, numpy as np

out, src, w, h, ch = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
ex = float(sys.argv[6]) if len(sys.argv) > 6 else 1.55
a = (np.fromfile(src, "<f2").astype(np.float32) if src.endswith(".f16") else np.fromfile(src, "<f4")).reshape(
    h, -1, ch
)[:, :w, :3]
s = bpy.context.scene
v = s.view_settings
v.view_transform = "AgX"
v.look = "AgX - Medium High Contrast"
v.exposure = ex
v.use_white_balance = True
v.white_balance_temperature = 5200
v.white_balance_tint = 10
im = bpy.data.images.new("i", w, h, float_buffer=True, alpha=False)
im.colorspace_settings.name = "Linear Rec.709"
im.pixels.foreach_set(np.dstack([a, np.ones((h, w), np.float32)])[::-1].astype(np.float32).ravel())
im.update()
s.render.image_settings.file_format = "JPEG"
s.render.image_settings.quality = 95
im.save_render(out, scene=s)
