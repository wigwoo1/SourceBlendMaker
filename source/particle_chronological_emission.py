"""Finite emitter timing and counts for ordered collection simulation."""

import math

from particle_scalar_oscillation import f32


_TRANSFORM_DEFAULTS = {
    'operator time offset min': 0, 'operator time offset max': 0,
    'operator time scale min': 1, 'operator time scale max': 1,
    'operator strength random scale min': 1, 'operator strength random scale max': 1,
    'operator end cap state': -1, 'operator strength scale control point': -1,
}
_STRENGTH_DEFAULTS = {
    'operator start fadein': 0, 'operator end fadeout': 0, 'operator start fadeout': 0,
    **_TRANSFORM_DEFAULTS,
}


def unconditional_strength(parameters):
    # The Source shortcut omits the end of fade-in and the oscillation field.
    return all(parameters.get(key, value) == value for key, value in _STRENGTH_DEFAULTS.items())


def strength(parameters, time):
    if any(parameters.get(key, value) != value for key, value in _TRANSFORM_DEFAULTS.items()):
        raise ValueError('Collection strength needs an unsupported clock or dispatch transform')
    if unconditional_strength(parameters):
        return 1.
    period = f32(parameters.get('operator fade oscillate', 0))
    if not math.isfinite(period) or period < 0.:
        raise ValueError('Invalid collection strength oscillation period')
    if period:
        # The installed dispatcher passes the fractional phase to the four
        # fade boundaries. It takes the remainder of time / period by 1.
        time = f32(math.fmod(f32(time) / period, 1.))
    a, b, c, d = (f32(parameters.get('operator ' + field, 0)) for field in
                  ('start fadein', 'end fadein', 'start fadeout', 'end fadeout'))
    if not all(map(math.isfinite, (a, b, c, d))):
        raise ValueError('Nonfinite operator fade times')
    if a > time or (d > 0 and time > d):
        return 0.
    b = max(b, a)
    c = max(c, b)
    d = max(d, c)
    if time < b and b > a:
        return f32(f32(time - a) / f32(b - a))
    if time > c and d > c:
        return f32(f32(time - d) / f32(c - d))
    return 1.


class Continuous:
    def __init__(self, parameters):
        self.parameters = parameters
        self.rate = f32(parameters.get('emission_rate', 100))
        self.start = f32(parameters.get('emission_start_time', 0))
        self.duration = f32(parameters.get('emission_duration', 0))
        self.scale = f32(parameters.get('scale emission to used control points', 0))
        self.use_parent = parameters.get('use parent particles for emission scaling', False)
        if any(not math.isfinite(value) or value < 0
               for value in (self.rate, self.start, self.duration, self.scale)):
            raise ValueError('Expected a finite nonnegative continuous schedule')
        self.total = 0.
        self.accounted = 0

    def finished(self, clock):
        return bool(self.duration and f32(clock.time - clock.interval) > f32(self.start + self.duration))

    def step(self, clock, capacity, highest_cp, parent_count):
        time = clock.time
        if time < self.start or not self.rate:
            return []
        start = f32(time - clock.interval)
        end = time
        if self.duration:
            stop = f32(self.start + self.duration)
            if start > stop:
                return []
            start, end = max(start, self.start), min(end, stop)
        length = min(clock.interval, end - start)
        rate = f32(self.rate * strength(self.parameters, time))
        scale = f32(self.scale * (highest_cp + 1))
        if scale or self.use_parent:
            if self.use_parent:
                scale = f32(self.scale * parent_count) if parent_count is not None else self.scale
            rate = f32(rate * scale)
        self.total += rate * length
        whole = math.floor(self.total)
        count = min(whole - self.accounted, capacity)
        self.accounted = whole
        if count <= 0:
            return []
        spacing = f32(length / count)
        cursor = f32(start + spacing)
        births = []
        for _ in range(count):
            cursor = min(cursor, end)
            births.append(cursor)
            cursor = f32(cursor + spacing)
        return births


class Burst:
    def __init__(self, parameters, capacity):
        self.time = f32(parameters.get('emission_start_time', 0))
        self.remaining = parameters.get('num_to_emit', 100)
        maximum = parameters.get('maximum emission per frame', -1)
        self.maximum = min(capacity, 5000) if maximum == -1 else maximum
        if (not math.isfinite(self.time) or self.time < 0 or
                type(self.remaining) is not int or self.remaining < 0 or
                type(self.maximum) is not int or self.maximum <= 0):
            raise ValueError('Expected a finite fixed burst and positive capacity')
        if (parameters.get('num_to_emit_minimum', -1) not in (-1, self.remaining) or
                parameters.get('emission_start_time max', -1) not in (-1, self.time) or
                parameters.get('emission count scale control point', -1) != -1 or
                parameters.get('control point with snapshot data', -1) != -1 or
                any(parameters.get(key, 0) for key in ('operator start fadein',
                    'operator end fadein', 'operator start fadeout', 'operator end fadeout',
                    'operator fade oscillate'))):
            raise ValueError('Burst requires unsupported random, scaled or operator timing')

    def finished(self, clock):
        return self.remaining == 0

    def step(self, clock, capacity, highest_cp, parent_count):
        if clock.time < self.time:
            return []
        attempted = min(self.maximum, self.remaining)
        self.remaining -= attempted
        return [self.time] * min(attempted, capacity)
