"""One material table drives both the Cycles reference and the real-time renderer.
Each entry: src (Poly Haven id or 'proc:<fn>'), size px, metres covered by one repeat, desat, tint (linear mult),
rough = (scale, offset), nrm strength, metal. Output: <name>_a.png (sRGB albedo + alpha), <name>_n.png (nx, ny, rough, ao).
"""

MATS = {
    "oak_floor": dict(
        src="oak_veneer_04", px=2048, m=1.5, desat=0.28, tint=(0.72, 0.66, 0.60), rough=(0.75, 0.08), nrm=0.8
    ),
    "oak_cab": dict(
        src="oak_veneer_05", px=2048, m=1.6, desat=0.34, tint=(0.92, 0.86, 0.78), rough=(0.8, 0.12), nrm=0.7
    ),
    "walnut": dict(
        src="oak_veneer_01", px=2048, m=0.8, desat=0.1, tint=(0.42, 0.33, 0.27), rough=(0.75, 0.10), nrm=0.7
    ),
    "linen": dict(
        src="rough_linen",
        px=1024,
        m=0.78,
        desat=1.0,
        level=(0.58, 0.53, 0.455),
        rough=(0.6, 0.40),
        nrm=1.9,
        contrast=2.1,
    ),
    "linen_throw": dict(
        src="knitted_fleece",
        px=1024,
        m=0.72,
        desat=1.0,
        level=(0.35, 0.185, 0.105),
        rough=(0.5, 0.50),
        nrm=1.7,
        contrast=1.3,
    ),
    "linen_grey": dict(
        src="rough_linen",
        px=1024,
        m=0.66,
        desat=1.0,
        level=(0.29, 0.31, 0.265),
        rough=(0.6, 0.40),
        nrm=1.9,
        contrast=2.1,
    ),
    "rug": dict(
        src="hessian_380",
        px=1024,
        m=0.95,
        desat=0.8,
        level=(0.40, 0.36, 0.30),
        rough=(0.4, 0.60),
        nrm=1.8,
        contrast=1.7,
    ),
    "plaster": dict(
        src="beige_wall_001",
        px=1024,
        m=1.6,
        desat=0.9,
        level=(0.79, 0.765, 0.72),
        rough=(0.3, 0.58),
        nrm=0.55,
        flat=0.35,
    ),
    "render": dict(
        src="white_stucco",
        px=1024,
        m=1.6,
        desat=0.8,
        level=(0.74, 0.71, 0.66),
        rough=(0.3, 0.62),
        nrm=0.8,
        flat=0.5,
    ),
    "soil": dict(
        src="bark_debris",
        px=1024,
        m=1.4,
        desat=0.2,
        tint=(0.6, 0.55, 0.5),
        rough=(1.0, 0.0),
        nrm=1.0,
        alt="wood_chips",
    ),
    "lawn": dict(
        src="leafy_grass", px=1024, m=1.6, desat=0.1, tint=(0.50, 0.56, 0.34), rough=(1.0, 0.0), nrm=1.0
    ),
    "bark": dict(
        src="bark_willow_02", px=2048, m=0.9, desat=0.35, tint=(0.92, 0.92, 0.90), rough=(0.8, 0.2), nrm=1.0
    ),
    "fence": dict(
        src="weathered_planks", px=1024, m=1.6, desat=0.65, tint=(3.5, 3.25, 2.9), rough=(0.8, 0.2), nrm=1.0
    ),
    "leather": dict(
        src="brown_leather", px=1024, m=0.6, desat=0.0, tint=(1.0, 1.0, 1.0), rough=(1.0, 0.0), nrm=1.0
    ),
    "travertine": dict(src="proc:travertine", px=2048, m=1.8, rough=(1.0, 0.0), nrm=1.0),
    "limestone": dict(src="proc:limestone", px=1024, m=1.6, rough=(1.0, 0.0), nrm=1.0),
    "art": dict(src="proc:art", px=1024, m=1.0, rough=(1.0, 0.0), nrm=1.0),
    "mags": dict(src="proc:mags", px=1024, m=1.0, rough=(1.0, 0.0), nrm=1.0),
}
# untextured: linear albedo, roughness, metal
FLAT = {
    "paint_white": ((0.78, 0.765, 0.73), 0.42, 0),
    "ceiling": ((0.80, 0.79, 0.765), 0.75, 0),
    "dark_gap": ((0.02, 0.018, 0.016), 0.9, 0),
    "alu_dark": ((0.055, 0.052, 0.048), 0.54, 1),
    "brushed": ((0.58, 0.56, 0.53), 0.27, 1),
    "black_glass": ((0.012, 0.012, 0.013), 0.05, 0),
    "ceramic": ((0.70, 0.665, 0.60), 0.16, 0),
    "ceramic_dark": ((0.09, 0.08, 0.07), 0.35, 0),
    "plastic_white": ((0.76, 0.75, 0.72), 0.33, 0),
    "rubber": ((0.02, 0.02, 0.02), 0.8, 0),
    "paper": ((0.80, 0.78, 0.73), 0.62, 0),
    "lemon": ((0.80, 0.56, 0.05), 0.42, 0),
    "lamp_shade": ((0.72, 0.66, 0.56), 0.8, 0),
    "planter": ((0.50, 0.465, 0.415), 0.78, 0),
    "steel_black": ((0.030, 0.029, 0.028), 0.48, 0),
    "twig_dry": ((0.46, 0.35, 0.20), 0.8, 0),
    "book_a": ((0.50, 0.46, 0.39), 0.6, 0),
    "book_b": ((0.10, 0.125, 0.12), 0.55, 0),
    "book_c": ((0.42, 0.20, 0.11), 0.6, 0),
    "pebble": ((0.42, 0.39, 0.34), 0.75, 0),
}
