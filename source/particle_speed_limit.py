"""Source Movement Max Velocity parameters and position-buffer update."""
import math

from particle_chronological_emission import strength
from particle_scalar_oscillation import f32


OPERATOR = 'Movement Max Velocity'


def settings(parameters):
    control = parameters.get('Override Max Velocity from this CP', -1)
    field = parameters.get('Override CP field', 0)
    speed = float(parameters.get('Maximum Velocity', 0.))
    if (isinstance(control, bool) or control not in range(-1, 64)
            or isinstance(field, bool) or not isinstance(field, (int, float))
            or not math.isfinite(field) or field != int(field)
            or not math.isfinite(speed) or abs(speed) > 3.4028234663852886e38):
        raise ValueError('Invalid particle speed limit or control-point component')
    strength(parameters, 0.)
    return {'maximum_velocity': speed, 'control_point': int(control),
            'component': max(0, min(2, int(field)))}


def position(current, previous, maximum_velocity, dt, units=1.):
    """Replace current position and preserve the previous position buffer."""
    if not math.isfinite(maximum_velocity) or not math.isfinite(units) or units <= 0.:
        raise ValueError('Invalid particle speed limit sample')
    displacement = [f32(f32(a - b) / units) for a, b in zip(current, previous)]
    distance = math.hypot(*displacement)
    # The native normalizer adds FLT_EPSILON before reciprocal square root.
    # Approximate the refined hardware reciprocal with a scalar square root.
    distance_limit = min(distance, f32(f32(maximum_velocity) * f32(dt)))
    factor = distance_limit / math.sqrt(distance * distance + 1.1920928955078125e-07)
    return tuple(f32(b + d * factor * units) for b, d in zip(previous, displacement))
