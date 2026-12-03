"""Approximate ordered scalar remaps that write particle rotation speed.

Only the installed field-8 creation-time to field-5 rotation-speed mapping is
handled here. A remap after Rotation Basic takes effect on the next simulation
tick; the one-tick correction is an explicit 120 Hz approximation.
"""
import math


def basic_rotation_fades(parameters):
    """Validate collection-clock strength used by Rotation Basic."""
    from particle_birth_passes import SHARED
    from particle_chronological_emission import strength, unconditional_strength
    from particle_emitter_fade import KEYS
    from particle_scalar_oscillation import f32

    if any(float(parameters.get(key, default)) != default
           for key, default in SHARED.items() if key not in (*KEYS, 'operator fade oscillate')):
        raise ValueError('Rotation Basic uses unsupported shared timing or strength')
    fades = tuple(f32(parameters.get(key, 0.)) for key in KEYS)
    if any(not math.isfinite(value) or value < 0. for value in fades):
        raise ValueError('Invalid Rotation Basic fade times')
    strength(parameters, 0.)
    if unconditional_strength(parameters):
        return (0., 0., 0., 0.)
    period = f32(parameters.get('operator fade oscillate', 0.))
    return (*fades, period) if period else fades


def rotation_elapsed(fades, creation_time, start, end):
    """Integrate rotation strength between two particle ages."""
    if end <= start:
        return 0.
    if not any(fades):
        return end - start
    from particle_chronological_emission import strength
    from particle_emitter_fade import KEYS

    lower, upper = creation_time + start, creation_time + end
    boundaries = fades[:4]
    parameters = dict(zip(KEYS, boundaries))

    def integral(a, b):
        cuts = sorted({a, b, *(point for point in boundaries if a < point < b)})
        return sum((right - left) * strength(parameters, (left + right) * .5)
                   for left, right in zip(cuts, cuts[1:]))

    if len(fades) == 4:
        return integral(lower, upper)
    period = fades[4]
    if lower < 0.:
        raise ValueError('Oscillating rotation strength requires nonnegative collection time')
    lower_cycle, lower_phase = divmod(lower, period)
    upper_cycle, upper_phase = divmod(upper, period)
    whole_cycles = (upper_cycle - lower_cycle) * integral(0., 1.)
    return period * (whole_cycles + integral(0., upper_phase / period) - integral(0., lower_phase / period))


def remap_speed(parameters, creation_time, current_speed):
    if int(parameters.get('input field', -1)) != 8 or int(parameters.get('output field', -1)) != 5:
        raise ValueError('Only creation-time to rotation-speed remaps are supported')
    from particle_scalar_remap import remap
    # Native field 5 is radians/second. The bake state exposes degrees/second
    # for Rotation Basic, so interpolate at the native boundary and convert once.
    value = math.degrees(remap(parameters, creation_time, math.radians(current_speed)))
    if not math.isfinite(value):
        raise ValueError('Invalid remapped particle rotation speed')
    return value


def late_write_angle_correction(previous_speed, updated_speed, age, rotation_basic_seen, step=1/120,
                                *, fades=(), creation_time=0.):
    """Compensate an ordered speed write that follows Rotation Basic."""
    values = tuple(map(float, (previous_speed, updated_speed, age, step)))
    if not all(math.isfinite(value) for value in values) or age < 0 or step <= 0:
        raise ValueError('Invalid rotation-speed remap history')
    if not rotation_basic_seen:
        return 0.0
    return math.radians(updated_speed - previous_speed) * rotation_elapsed(fades, creation_time, step, age)
