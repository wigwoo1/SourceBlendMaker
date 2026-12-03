"""Mode-1 cached-plane state for chronological collision.

Based on installed PET 101f6cb0/101f78a0/101f8f40 and the immediate-parent
owner at collection+a0. This scalar implementation does not establish Source
SIMD precision or visual parity. Normal baking supports validated non-killing
graphs, including validated lifetime-only killing followed by authored decay.
"""
import itertools
import math


DIRECTIONS = tuple(tuple(1000. * v for v in xyz)
                   for xyz in itertools.product((-1, 0, 1), repeat=3) if any(xyz))


def _vector(value):
    result = tuple(map(float, value))
    if len(result) != 3 or not all(map(math.isfinite, result)):
        raise ValueError('Expected finite collision XYZ vector')
    return result


class ModeOneCache:
    """One owner's mode-1 context. Call once per participating collection step.

    A child's local time may differ from its parent's. Native dispatch compares
    timestamp equality, so this state intentionally does not require monotonic
    timestamps across different collections sharing the owner.
    """
    query_passes = ((DIRECTIONS, False), (DIRECTIONS, True))

    def __init__(self):
        self.last_time = -1.
        self.origin = None
        self.planes = ()

    def update(self, time, points, trace, *, offset=(0., 0., 0.), tolerance=5.):
        time, tolerance = float(time), float(tolerance)
        if not math.isfinite(time) or time < 0 or not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError('Expected finite nonnegative collision time and tolerance')
        origin = tuple(a + b for a, b in zip(_vector(points[0]), _vector(offset)))
        origin = _vector(origin)
        if time == self.last_time:
            return False
        refresh = (self.last_time <= 0 or self.origin is None
                   or sum((a-b)**2 for a, b in zip(origin, self.origin)) >= tolerance*tolerance)
        if refresh:
            # Both query passes are observable. Each pass resets plane indices.
            # Publish only after all queries succeed, so a failed provider cannot
            # leave a half-filled cache that later collections would consume.
            for directions, retain_misses in self.query_passes:
                planes = []
                for direction in directions:
                    endpoint = tuple(a+b for a, b in zip(origin, direction))
                    hit = trace(origin, endpoint)
                    if hit is not None:
                        fraction = float(hit['fraction'])
                        if not math.isfinite(fraction) or not 0 <= fraction <= 1:
                            raise ValueError('Invalid collision trace fraction')
                        if hit.get('start_solid'):
                            raise ValueError('Cached collision queries starting in solid are unverified')
                        if fraction < 1:
                            normal = _vector(hit['normal'])
                            point = tuple(a+fraction*b for a, b in zip(origin, direction))
                            planes.append((point, normal))
                            continue
                    if retain_misses:
                        # Native stores zero normal on misses, with stale point
                        # data. Finite origin gives the same non-crossing result.
                        planes.append((origin, (0., 0., 0.)))
            self.planes = tuple(planes)
            self.origin = origin
        self.last_time = time
        return refresh

    def crossing(self, previous, endpoint):
        previous, endpoint = _vector(previous), _vector(endpoint)
        closest = None
        for point, normal in self.planes:
            start = sum((p-o)*n for p, o, n in zip(previous, point, normal))
            end = sum((p-o)*n for p, o, n in zip(endpoint, point, normal))
            if start >= 0 and end < 0:
                fraction = start / (start-end)
                if closest is None or fraction < closest['fraction']:
                    closest = {'fraction': fraction, 'normal': normal}
        return closest

    def hit(self, current, previous, radius=0.):
        """Native query endpoint and stationary-lane exclusion for mode 1."""
        current, previous = _vector(current), _vector(previous)
        radius = float(radius)
        if not math.isfinite(radius) or radius < 0:
            raise ValueError('Expected finite nonnegative collision radius')
        delta = tuple(c-p for c, p in zip(current, previous))
        length = math.sqrt(sum(d*d for d in delta))
        if not length:
            return None
        endpoint = tuple(c+radius*d/length for c, d in zip(current, delta))
        return self.crossing(previous, endpoint)

    def mark_deaths(self, particles, radius_scale=1.):
        """Prepared kill callback: clear hit lifetimes, never compact the list.

        PET 101f8a20 writes scalar attribute 1 (collection+fc) to zero. Decay
        operators own the subsequent kill queue. Graph retains the particles
        until those authored decay operators execute.
        """
        radius_scale = float(radius_scale)
        if not math.isfinite(radius_scale) or radius_scale < 0:
            raise ValueError('Expected finite nonnegative collision radius scale')
        hits = [index for index, particle in enumerate(particles)
                if self.hit(particle['current'], particle['previous'], particle['radius']*radius_scale) is not None]
        for index in hits:
            particles[index]['lifetime'] = 0.
        return hits

    def resolve(self, current, previous, radius=0., *, bounce=0., slide=0.):
        """Return both position buffers, retaining the native response formula.

        The query uses a radius-extended segment. Contact uses the resulting
        fraction on the original displacement. Bounce uses unit direction while
        slide uses full displacement. These differences affect the next step.
        """
        current, previous = _vector(current), _vector(previous)
        radius, bounce, slide = map(float, (radius, bounce, slide))
        if not all(map(math.isfinite, (radius, bounce, slide))) or min(radius, bounce, slide) < 0:
            raise ValueError('Expected finite nonnegative collision radius and response')
        delta = tuple(c-p for c, p in zip(current, previous))
        length = math.sqrt(sum(d*d for d in delta))
        if not length:
            return current, previous
        unit = tuple(d/length for d in delta)
        hit = self.hit(current, previous, radius)
        if hit is None:
            return current, previous
        fraction, normal = hit['fraction'], hit['normal']
        contact = tuple(p+fraction*d for p, d in zip(previous, delta))
        if bounce == 0 and slide == 0:
            return contact, previous
        unit_dot = sum(n*d for n, d in zip(normal, unit))
        delta_dot = sum(n*d for n, d in zip(normal, delta))
        reflected = tuple(bounce*(d-2*unit_dot*n) for d, n in zip(unit, normal))
        tangent = tuple(slide*(d-delta_dot*n) for d, n in zip(delta, normal))
        adjusted = tuple(c+(1-fraction)*r+(1-fraction)*t
                         for c, r, t in zip(contact, reflected, tangent))
        return adjusted, tuple(c-(r+t) for c, r, t in zip(adjusted, reflected, tangent))


class ModeTwoCache(ModeOneCache):
    """One negative-X query, retained after both hits and misses.

    Installed 101f6cb0 returns before reading CP0 once mode 2's count is set.
    The count is set to one even when the trace entry itself is invalid.
    """
    query_passes = (((( -1000., 0., 0.),), False),)

    def update(self, time, points, trace, *, offset=(0., 0., 0.), tolerance=5.):
        time = float(time)
        if not math.isfinite(time) or time < 0:
            raise ValueError('Expected finite nonnegative collision time')
        if self.origin is not None:
            self.last_time = time
            return False
        return super().update(time, points, trace, offset=offset, tolerance=tolerance)


class CollisionCaches:
    """Per-graph storage keyed by immediate owner and mode, never effect name."""
    def __init__(self, definitions):
        self.parents = {}
        for definition in definitions:
            identity = definition['instance_id']
            if identity in self.parents:
                raise ValueError('Duplicate collision collection identity')
            self.parents[identity] = definition['parent_instance_id']
        for identity in self.parents:
            seen = {identity}
            parent = self.parents[identity]
            while parent is not None:
                if parent in seen or parent not in self.parents:
                    raise ValueError('Cyclic or incomplete collision collection graph')
                seen.add(parent)
                parent = self.parents[parent]
        self.contexts = {}

    def mode_one(self, identity):
        return self.for_mode(identity, 1)

    def for_mode(self, identity, mode):
        if isinstance(mode, bool) or mode not in (1, 2):
            raise ValueError('Unsupported cached collision mode')
        parent = self.parents[identity]
        owner = identity if parent is None else parent
        key = owner, mode
        if key not in self.contexts:
            self.contexts[key] = (ModeOneCache if mode == 1 else ModeTwoCache)()
        return self.contexts[key]
