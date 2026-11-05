"""One combined fade/decay update from installed PET operator 0x10270870.

Finite positive lifetimes only. The caller owns tick scheduling and removal.
Division approximates SSE reciprocal instructions; bitwise parity is not claimed.
"""
import math


def update(parameters, age, lifetime, current, initial):
    """Return (opacity, expired), preserving current outside active fade windows."""
    defaults={'start_fade_in_time':0.,'end_fade_in_time':.5,
              'start_fade_out_time':.5,'end_fade_out_time':1.,
              'start_alpha':1.,'end_alpha':0.}
    p={key:float(parameters.get(key,value)) for key,value in defaults.items()}
    age,lifetime,current,initial=map(float,(age,lifetime,current,initial))
    if not all(math.isfinite(v) for v in (*p.values(),age,lifetime,current,initial)) or lifetime<=0:
        raise ValueError('Combined particle fade requires finite values and a positive lifetime')
    if age>=lifetime:return current,True
    fraction=age/lifetime
    for start,end,low,high in (
        (p['start_fade_in_time'],p['end_fade_in_time'],initial*p['start_alpha'],initial),
        (p['start_fade_out_time'],p['end_fade_out_time'],initial,initial*p['end_alpha'])):
        # Empty/reversed windows never write. Outgoing fade wins when windows overlap.
        if start<=fraction<end:
            t=min(1.,max(0.,(fraction-start)/(end-start)))
            smooth=t*t*(3.-2.*t)
            current=low+(high-low)*smooth
    return current,False
