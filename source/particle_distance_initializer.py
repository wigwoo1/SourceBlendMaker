"""Supported no-trace path for Remap Initial Distance to CP to Scalar.

The installed PET initializer computes Euclidean particle-to-control-point
distance and maps it to a scalar. Optional line-of-sight tracing remains
unsupported; callers must validate settings before using this adapter.
"""
import math


def settings(parameters):
    """Validate the subset used by verified chronological particle graphs."""
    if any(float(parameters.get(key, 0.)) != 0. for key in (
            'operator start fadein', 'operator end fadein', 'operator start fadeout',
            'operator end fadeout', 'operator fade oscillate')):
        raise ValueError('Distance initializer strength timing is unsupported')
    cp = parameters.get('control point', 0)
    output = parameters.get('output field', 7)
    if (isinstance(cp, bool) or not isinstance(cp, int) or not 0 <= cp < 64
            or isinstance(output, bool) or not isinstance(output, int) or output != 7):
        raise ValueError('Distance initializer currently requires one control point and alpha output')
    if parameters.get('ensure line of sight', False):
        raise ValueError('Distance initializer line-of-sight tracing is unsupported')
    values = [float(parameters.get(key, default)) for key, default in (
        ('distance minimum', 0.), ('distance maximum', 1.),
        ('output minimum', 0.), ('output maximum', 1.))]
    if not all(math.isfinite(value) for value in values):
        raise ValueError('Invalid distance initializer range')
    distance_min, distance_max = values[:2]
    if distance_min < 0 or distance_max <= distance_min:
        raise ValueError('Distance initializer bounds must be ordered, nonnegative and nondegenerate')
    for key in ('only active within specified distance', 'output is scalar of initial random range'):
        if parameters.get(key, False) not in (False, True, 0, 1):
            raise ValueError('Invalid distance initializer flag: ' + key)
    return {
        'control_point': cp,
        'distance_min': distance_min,
        'distance_max': distance_max,
        'output_min': values[2],
        'output_max': values[3],
        'only_active': bool(parameters.get('only active within specified distance', False)),
        'scale_initial': bool(parameters.get('output is scalar of initial random range', False)),
    }


def apply(parameters, fields, birth_position, offset, cp_vector_query):
    """Write the remapped distance into alpha, leaving it unchanged out of range."""
    config = settings(parameters)
    if birth_position is None or cp_vector_query is None:
        raise ValueError('Distance initializer requires the birth position and control-point sampler')
    origin = tuple(float(value) for value in birth_position)
    delta = tuple(float(value) for value in offset)
    target = tuple(float(value) for value in cp_vector_query(config['control_point']))
    if any(len(value) != 3 for value in (origin, delta, target)):
        raise ValueError('Distance initializer positions must be three-dimensional')
    distance = math.dist(tuple(a + b for a, b in zip(origin, delta)), target)
    if not math.isfinite(distance):
        raise ValueError('Distance initializer produced a nonfinite distance')
    if config['only_active'] and not config['distance_min'] <= distance <= config['distance_max']:
        return
    low, high = config['distance_min'], config['distance_max']
    amount = float(distance >= high) if low == high else min(1., max(0., (distance - low) / (high - low)))
    value = config['output_min'] + (config['output_max'] - config['output_min']) * amount
    if config['scale_initial']:
        value *= float(fields[7])
    fields[7] = value
