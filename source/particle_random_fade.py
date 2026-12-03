"""Ordered birth-alpha writes for installed random fade operators."""

import math

from particle_partial_lock import exponent_sample
from particle_scalar_oscillation import f32


FUNCTIONS = ('Alpha Fade In Random', 'Alpha Fade Out Random')


class RandomFade:
    def __init__(self, function, parameters):
        self.incoming = function == FUNCTIONS[0]
        self.proportional = bool(parameters.get('proportional 0/1', True))
        self.ease = self.incoming or bool(parameters.get('ease in and out', True))
        prefix = 'fade in time' if self.incoming else 'fade out time'
        self.minimum = float(parameters.get(prefix + ' min', .25))
        self.maximum = float(parameters.get(prefix + ' max', .25))
        self.exponent = float(parameters.get(prefix + ' exponent', 1.))
        if (not all(math.isfinite(v) for v in (self.minimum, self.maximum, self.exponent))
                or min(self.minimum, self.maximum) < 0. or self.exponent <= 0.):
            raise ValueError('Random alpha fade requires finite nonnegative durations and a positive exponent')
        self.bias = .5 if self.incoming else float(parameters.get('fade bias', .5))
        if not math.isfinite(self.bias) or not 0. <= self.bias <= 1.:
            raise ValueError('Random alpha fade bias must be finite and in 0–1')

    def sample(self, rng):
        if self.minimum == self.maximum:
            # The installed fade-out setup replaces a fixed zero with FLT_EPSILON.
            return self.minimum if self.minimum or self.incoming else 2. ** -23
        unit = exponent_sample(rng.random(), self.exponent)
        return f32(self.minimum + (self.maximum - self.minimum) * unit)

    def factor(self, duration, age, lifetime):
        elapsed = age / lifetime if self.proportional else age
        if self.incoming:
            if self.proportional:
                elapsed = min(1., max(0., elapsed))
            if elapsed >= duration:
                return None
            fraction = elapsed / duration
        else:
            remaining = (1. if self.proportional else lifetime) - elapsed
            if remaining >= duration:
                return None
            fraction = remaining / duration if duration else 0.
        fraction = min(1., max(0., fraction))
        if self.ease:
            fraction *= fraction * (3. - 2. * fraction)
        # Installed OnUnpack (0x1027f44e) selects the biased kernel only
        # when the authored bias equals .5, whose coefficient is neutral.
        return fraction

    def opacity(self, duration, age, lifetime, current, initial):
        fraction = self.factor(duration, age, lifetime)
        return current if fraction is None else initial * fraction


def duration_for_birth(fade, durations, index):
    if durations is not None and index in durations:
        return float(durations[index])
    if fade.minimum != fade.maximum:
        raise ValueError('Random alpha fade-out requires a sampled birth duration')
    return fade.sample(None)


def describe_outgoing(modules):
    result = []
    for module in modules:
        if module['function'] != FUNCTIONS[1] or not module['parameters'].get('operator enabled', True):
            continue
        fade = RandomFade(FUNCTIONS[1], module['parameters'])
        result.append({'authored_bias': fade.bias, 'duration_exponent': fade.exponent,
                       'ease_in_and_out': fade.ease, 'proportional': fade.proportional,
                       'duration_range': [fade.minimum, fade.maximum]})
    return result
