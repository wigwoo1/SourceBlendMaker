"""Optional chronological translation attachment with native update ordering.

Static PositionLock paths establish the scalar equations and per-step draws.
Converter RNG streams and exact SIMD reciprocal rounding remain approximate.
Rotation, distance fades and unusual collection timing require other adapters.
"""
import math
import random
from particle_scalar_oscillation import f32


def settings(parameters):
    control = parameters.get('control_point_number', 0)
    if isinstance(control, bool) or not isinstance(control, int) or not 0 <= control < 64:
        raise ValueError('Invalid chronological attachment control point')
    if parameters.get('lock rotation', False) or float(parameters.get('distance fade range', 0)) != 0:
        raise ValueError('Chronological fading locks require translation with no distance fade')
    threshold = f32(float(parameters.get('instant jump threshold', 512.)))
    if not math.isfinite(threshold) or threshold < 0:
        raise ValueError('Invalid chronological attachment jump threshold')
    result = {'control_point': control, 'threshold': threshold}
    for prefix in ('start', 'end'):
        for suffix in ('min', 'max', 'exponent'):
            key = prefix + '_fadeout_' + suffix
            value = parameters.get(key, 1.)
            if isinstance(value, bool):
                raise ValueError('Invalid chronological attachment fade value')
            result[key] = f32(float(value))
        exponent = result[prefix + '_fadeout_exponent']
        if not math.isfinite(exponent) or exponent < 0 or exponent > (2**31-1)/4:
            raise ValueError('Chronological attachment requires a finite nonnegative exponent')
        quarter = int(f32(exponent * 4.))
        if quarter >= 2**31:
            raise ValueError('Chronological attachment exponent exceeds native integer range')
        result[prefix + '_quarter'] = quarter
    bounds = [result[k] for k in ('start_fadeout_min', 'start_fadeout_max',
                                 'end_fadeout_min', 'end_fadeout_max')]
    if not all(map(math.isfinite, bounds)) or not 0 <= bounds[0] <= bounds[1] <= bounds[2] <= bounds[3] <= 1:
        raise ValueError('Chronological attachment requires ordered nonoverlapping fade ranges in [0,1]')
    return result


def powered_unit(unit, quarter):
    """Mirror the helper's sqrt and square/multiply path for positive quarters."""
    if not math.isfinite(unit) or not 0 <= unit <= 1 or not 0 <= quarter < 2**31:
        raise ValueError('Invalid chronological attachment random sample')
    unit = f32(unit)
    result = 1.
    if quarter & 3:
        root = f32(math.sqrt(unit))
        if quarter & 1:
            result = f32(math.sqrt(root))
        if quarter & 2:
            result = f32(result * root)
    integer = quarter >> 2
    while integer:
        if integer & 1:
            result = f32(result * unit)
        integer >>= 1
        if integer:
            unit = f32(unit * unit)
    return result


def threshold(config, prefix, unit):
    low, high = config[prefix+'_fadeout_min'], config[prefix+'_fadeout_max']
    fraction = powered_unit(unit, config[prefix+'_quarter'])
    return f32(f32(f32(high-low)*fraction)+low)


def attachment(age, lifetime, start, end, bypass=False):
    """Native fade mask with a scalar reciprocal in place of RCPPS."""
    if not all(map(math.isfinite, (age, lifetime, start, end))) or age < 0 or lifetime < 0:
        raise ValueError('Invalid chronological attachment particle state')
    if bypass:
        return 1.
    # 0 * reciprocal(0) is NaN; native comparison masks this lane out.
    if lifetime == 0 and age == 0:
        return 0.
    normalized = min(1., max(0., f32(age*f32(1./lifetime)))) if lifetime else 1.
    difference = f32(end-start)
    if difference == 0:
        # At the coincident boundary the native divide is NaN and its lane
        # mask suppresses the write. Other ages form an instantaneous step.
        return float(normalized < start)
    amount = f32(f32(normalized-start)/difference)
    return f32(1.-min(1., max(0., amount)))


class FadingTranslationStep:
    """One collection operator context, using fresh draws each update."""
    def __init__(self, parameters, seed, maximum_step):
        self.config = settings(parameters)
        self.control_point = self.config['control_point']
        self.previous_control = (0., 0., 0.)
        self.rng = random.Random(seed)
        self.maximum_step = f32(maximum_step)
        self.random_draws = 0

    def apply(self, particles, control, time, interval):
        old = self.previous_control if any(self.previous_control) else control
        self.previous_control = control
        motion = tuple(f32(a-b) for a, b in zip(control, old))
        squares = [f32(v*v) for v in motion]
        length = f32(math.sqrt(f32(f32(squares[0]+squares[1])+squares[2])))
        jump = self.config['threshold'] > 0 and length > self.config['threshold']
        # Supported collections have minimum simulation step and clock54=0.
        bypass = jump or f32(interval) == self.maximum_step
        reciprocal = f32(1./interval)
        # Source draws two four-lane vectors per block, including padded lanes.
        # This scalar stream retains the draw schedule, not Source RNG identity.
        for base in range(0, len(particles), 4):
            starts = [self.rng.random() for _ in range(4)]
            ends = [self.rng.random() for _ in range(4)]
            self.random_draws += 8
            for lane, particle in enumerate(particles[base:base+4]):
                start = threshold(self.config, 'start', starts[lane])
                end = threshold(self.config, 'end', ends[lane])
                age = f32(time-particle['creation'])
                amount = attachment(age, particle['lifetime'], start, end, bypass)
                if amount <= 0:
                    continue
                fraction = f32(min(age, interval)*reciprocal)
                shift = tuple(f32(f32(delta*fraction)*amount) for delta in motion)
                for field in ('current', 'previous'):
                    particle[field] = tuple(f32(x+dx) for x, dx in zip(particle[field], shift))
