"""Installed roll spin step for linked particles and an analytic fallback.

The linked step follows the inspected Source 1 setup and operator arithmetic
on the converter's fixed clock. The analytic path preserves legacy behavior.
"""
import math
from particle_scalar_oscillation import f32

_TAU32 = f32(math.tau)

def settings(parameters):
    values=tuple(float(parameters.get(key,0)) for key in
                 ('spin_rate_degrees','spin_stop_time','spin_rate_min'))
    if not all(math.isfinite(v) for v in values) or values[1]<0:
        raise ValueError('Invalid particle spin parameters')
    return values


def tick(config, angle, age, lifetime, interval, strength):
    """Apply the installed Spin Roll step for an ordinary active collection."""
    rate, stop, minimum = config
    # PET converts the authored degrees in setup, then multiplies by 2*pi
    # while converting the rate to a per-step delta in Operate.
    rate = f32(f32(math.radians(rate)) * strength)
    if not rate:
        return angle
    delta = f32(f32(2. * abs(rate)) * math.pi * interval)
    if stop:
        if lifetime == 0:
            if age == 0:
                raise ValueError('Zero-lifetime stop-time spin at zero age produces an unverified native NaN angle')
            remaining = 0.  # max(0, 1 - positive_age / zero) in the native SIMD path.
        else:
            remaining = f32(1. - f32(f32(age) / f32(lifetime * stop)))
        delta = f32(delta * max(0., remaining))
    else:
        delta = f32(math.fmod(delta, _TAU32))
    limit = f32(f32(2. * f32(math.radians(minimum))) * math.pi * interval)
    delta = min(-delta, limit) if rate < 0. else max(delta, limit)
    angle = f32(angle + delta)
    if angle >= _TAU32:
        return f32(angle - _TAU32)
    if angle <= -_TAU32:
        return f32(angle + _TAU32)
    return angle

def angle(parameters,age,creation_time=0.):
    rate,stop,minimum=settings(parameters)
    if not math.isfinite(age) or age<0:
        raise ValueError('Invalid particle spin age')
    from particle_emitter_fade import settings as fade_settings,strength
    fades=fade_settings(parameters)
    if any(fades):
        if not math.isfinite(creation_time) or creation_time<0:
            raise ValueError('Invalid particle spin creation time')
        points=sorted({0.,age,*([stop] if 0<stop<age else []),
                       *[v-creation_time for v in fades if 0<v-creation_time<age]})
        def value(t):
            speed=rate if stop==0 else rate+(minimum-rate)*min(t/stop,1.)
            return speed*strength(fades,creation_time+t)
        # Each interval is a product of two linear functions. Simpson's rule
        # integrates it exactly; one-sided endpoints preserve step fades.
        total=0.
        for a,b in zip(points,points[1:]):
            total+=(b-a)*(value(math.nextafter(a,b))+4*value((a+b)/2)+value(math.nextafter(b,a)))/6
        return math.radians(total)
    if stop==0:return math.radians(rate*age)
    ramp=min(age,stop)
    degrees=rate*ramp+(minimum-rate)*ramp*ramp/(2*stop)
    return math.radians(degrees+minimum*max(0,age-stop))
