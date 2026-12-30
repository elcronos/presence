"""NOAA solar position (standard low-precision equations). Returns azimuth (deg from N, clockwise) and elevation."""

import math
from datetime import datetime, timedelta


def noaa(lat, lon, local, tz):
    ut = local - timedelta(hours=tz)
    jd = ut.toordinal() + 1721424.5 + (ut.hour + ut.minute / 60 + ut.second / 3600) / 24
    T = (jd - 2451545) / 36525
    r = math.radians
    s = lambda d: math.sin(r(d))
    L0 = (280.46646 + T * (36000.76983 + 0.0003032 * T)) % 360
    M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 1.267e-7 * T)
    C = (
        s(M) * (1.914602 - T * (0.004817 + 0.000014 * T))
        + s(2 * M) * (0.019993 - 0.000101 * T)
        + s(3 * M) * 0.000289
    )
    om = 125.04 - 1934.136 * T
    lam = L0 + C - 0.00569 - 0.00478 * s(om)
    eps = (
        23
        + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60
        + 0.00256 * math.cos(r(om))
    )
    dec = math.asin(s(eps) * s(lam))
    y = math.tan(r(eps / 2)) ** 2
    eot = 4 * math.degrees(
        y * s(2 * L0)
        - 2 * e * s(M)
        + 4 * e * y * s(M) * math.cos(r(2 * L0))
        - 0.5 * y * y * s(4 * L0)
        - 1.25 * e * e * s(2 * M)
    )
    tst = (local.hour * 60 + local.minute + local.second / 60 + eot + 4 * lon - 60 * tz) % 1440
    ha = r(tst / 4 - 180)
    la = r(lat)
    cz = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)
    el = math.asin(cz)
    az = (
        math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(dec) * math.cos(la)))
        + 180
    )
    refr = 0.0 if el > r(85) else 58.1 / math.tan(el) / 3600 if el > r(5) else 0
    return az % 360, math.degrees(el) + refr


def spec():
    """Direction *towards* the sun in the runtime frame for the SPEC site/time (facade azimuth 295)."""
    az, el = noaa(-31.994, 115.752, datetime(2026, 1, 15, 16, 30), 8)
    a, e = math.radians(az - 295), math.radians(el)
    return az, el, (math.cos(e) * math.sin(a), math.sin(e), -math.cos(e) * math.cos(a))


if __name__ == "__main__":
    print(spec())
