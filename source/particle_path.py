"""Birth positions and displacement on Source particle paths."""
from dataclasses import dataclass
import math
import struct


@dataclass(frozen=True)
class PathShape:
    start: int
    end: int
    paired: bool
    orientation: int
    bulge: float
    midpoint: float

    @classmethod
    def from_parameters(cls, parameters):
        start = parameters.get('start control point number', 0)
        end = parameters.get('end control point number', 1)
        paired = bool(parameters.get('Use sequential CP pairs between start and end point', False))
        orientation = parameters.get('bulge control 0=random 1=orientation of start pnt 2=orientation of end point', 0)
        bulge = float(parameters.get('bulge', 0))
        midpoint = float(parameters.get('mid point position', .5))
        if not (start in range(64) and end in range(64) and orientation in (0, 1, 2)):
            raise ValueError('Invalid saved particle path control point or orientation')
        if paired and start >= end:
            raise ValueError('Sequential saved paths require increasing control points')
        if not all(math.isfinite(value) for value in (bulge, midpoint)):
            raise ValueError('Invalid saved particle path bulge or midpoint')
        return cls(int(start), int(end), paired, int(orientation), bulge, midpoint)

    @property
    def controls(self):
        return range(self.start, self.end + 1) if self.paired else (self.start, self.end)

    def curves(self, controls, *, displacement=False):
        pairs = zip(range(self.start, self.end), range(self.start + 1, self.end + 1)) if self.paired else ((self.start, self.end),)
        curves = {}
        for left, right in pairs:
            start, start_forward = controls[left]
            end, end_forward = controls[right]
            mid = tuple(a + (b - a) * self.midpoint for a, b in zip(start, end))
            if self.bulge and self.orientation:
                forward = start_forward if self.orientation == 1 else end_forward
                direction = tuple(b - a for a, b in zip(start, end))
                distance = math.hypot(*direction)
                if distance:
                    alignment = abs(sum(a * b for a, b in zip(forward, direction))) / distance
                    amount = self.bulge * distance * (1. - min(1., alignment))
                    mid = tuple(a + b * amount for a, b in zip(mid, forward))
            elif self.bulge and not displacement:
                raise ValueError('Random bulge at particle birth requires the Source random stream')
            # A random midpoint offset is constant for the collection. It
            # contributes equally to both curves in a displacement query.
            curves[left] = (start, mid, end)
        return curves


def curve_point(curve, fraction):
    """Evaluate a quadratic curve by interpolating through its midpoint."""
    start, middle, end = curve
    return tuple(
        (1. - fraction) * ((1. - fraction) * a + fraction * b)
        + fraction * ((1. - fraction) * b + fraction * c)
        for a, b, c in zip(start, middle, end)
    )


def _float32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


class SequentialPhase:
    """Collection-local position and CP cursor used by Save Offset births."""
    def __init__(self, shape, count, loop):
        self.shape = shape
        self.loop = loop
        self.fraction = 0.
        self.control = float(shape.start)
        self.wrap = -1.
        step = _float32(count - 1.)
        self.step = _float32(1. / step)
        self.control_step = 0.
        if shape.paired and shape.end - shape.start > 1:
            self.step = _float32(self.step * (shape.end - shape.start))
            self.control_step = self.step

    def birth(self):
        shape = self.shape
        if shape.paired and not shape.start <= self.control <= shape.end - shape.start:
            if self.loop:
                self.control = float(shape.start)
            else:
                self.control_step = -self.control_step
                self.control = _float32(self.control + 2. * self.control_step)
                self.step = -self.step
                self.fraction = _float32(self.fraction + 2. * self.step)
                self.wrap = -self.wrap
        left = int(self.control) if shape.paired else shape.start
        if shape.paired and left >= shape.end:
            raise ValueError('Saved path birth advances past its final control-point pair')
        if not 0. <= self.fraction <= 1.0000001192092896:
            if not (shape.paired or self.loop):
                self.step = -self.step
                self.wrap = -self.wrap
                self.fraction = _float32(self.fraction + 2. * self.step)
            else:
                self.fraction = _float32(self.fraction + self.wrap)
        result = left, self.fraction
        self.fraction = _float32(self.fraction + self.step)
        self.control = _float32(self.control + self.control_step)
        return result


def saved_path(initializer, operator):
    birth = PathShape.from_parameters(initializer)
    lock = PathShape.from_parameters(operator)
    if not initializer.get('Save Offset', False):
        raise ValueError('Path lock requires a position initializer with Save Offset')
    if (birth.start, birth.end, birth.paired) != (lock.start, lock.end, lock.paired):
        raise ValueError('Path lock and initializer require matching control-point ranges')
    if birth.paired and birth.start != 0:
        raise ValueError('Saved sequential paths with a nonzero first control point are unverified')
    if float(initializer.get('maximum distance', 0)) != 0 or (birth.bulge and not birth.orientation):
        raise ValueError('Random jitter and random birth bulge on saved paths are unverified')
    count = float(initializer.get('particles to map from start to end', 100))
    if not math.isfinite(count) or count < 2 or count != int(count) or (birth.paired and count <= birth.end - birth.start):
        raise ValueError('Saved path requires an integer count covering its control-point pairs')
    loop = bool(initializer.get('restart behavior (0 = bounce, 1 = loop )', False))
    return birth, lock, int(count), loop

def validate(parameters):
    if parameters.get('bulge')!=0 or float(parameters.get('maximum distance',0))!=0:
        raise ValueError('Curved/jittered sequential particle paths are unsupported')
    if parameters.get('Save Offset',False):raise ValueError('Sequential path saved offsets are unsupported')
    count=float(parameters.get('particles to map from start to end',0))
    if not math.isfinite(count) or count<2 or count!=int(count):raise ValueError('Sequential path requires an explicit integer particle count of at least 2')
    start=int(parameters.get('start control point number',0));end=int(parameters.get('end control point number',1))
    if not 0<=start<64 or not 0<=end<64:raise ValueError('Invalid sequential path control point')
    return int(count),start,end

def fraction(index,parameters):
    count,_,_=validate(parameters)
    if int(index)!=index or index<0:raise ValueError('Invalid sequential particle index')
    if parameters.get('restart behavior (0 = bounce, 1 = loop )',False):return (int(index)%count)/(count-1)
    step=int(index)%(2*(count-1))
    return min(step,2*(count-1)-step)/(count-1)

def point(index,parameters,start,end):
    t=fraction(index,parameters)
    if len(start)!=3 or len(end)!=3 or not all(math.isfinite(float(v)) for v in (*start,*end)):raise ValueError('Invalid sequential path endpoints')
    return tuple(float(a)+(float(b)-float(a))*t for a,b in zip(start,end))
