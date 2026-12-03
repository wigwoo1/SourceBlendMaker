"""Analytic linear emitter fades on collection simulation time.

This is an explicit approximation; Source tick/strength interpolation is unverified.
"""
import math
from bisect import bisect_left
from particle_sim import Birth,continuous_births,simulation_at

KEYS=('operator start fadein','operator end fadein','operator start fadeout','operator end fadeout')
PERIOD_KEY='operator fade oscillate'

def settings(p, *, allow_periodic=False):
    values=tuple(float(p.get(key,0)) for key in KEYS)
    if any(not math.isfinite(v) or v<0 for v in values):raise ValueError('Invalid emitter fade times')
    period=float(p.get(PERIOD_KEY,0))
    if not math.isfinite(period) or period < 0.:
        raise ValueError('Invalid emitter strength oscillation period')
    if period:
        if not allow_periodic:
            raise ValueError('Oscillating emitter strength is unsupported')
        from particle_chronological_emission import strength as collection_strength, unconditional_strength
        from particle_scalar_oscillation import f32
        collection_strength(p, 0.)
        if unconditional_strength(p):
            return (0., 0., 0., 0.)
        period = f32(period)
        if period <= 0.:
            raise ValueError('Emitter strength period is below Source float precision')
        return (*(f32(value) for value in values), period)
    a,b,c,d=values
    # Source's packed defaults and some installed PCFs leave the start field
    # nonzero while the corresponding end field is zero. A zero end disables
    # that fade (strength() already treats it as constant one), so discard the
    # orphaned start time before checking interval order.
    if b==0:a=b=0.
    if d==0:c=d=0.
    if b<a or d<c:raise ValueError('Descending emitter fade times are unsupported')
    values=(a,b,c,d)
    if d and b>c:raise ValueError('Overlapping emitter fade ramps are unsupported')
    return values

def strength(values,t):
    a,b,c,d=values
    incoming=(min(1.,max(0.,(t-a)/(b-a))) if b>a else float(t>=a)) if b else 1.
    outgoing=(min(1.,max(0.,(d-t)/(d-c))) if d>c else float(t<c)) if d else 1.
    return incoming*outgoing

def continuous(segments,rate,p):
    values=settings(p, allow_periodic=True)
    if not any(values):return continuous_births(segments,rate)
    # Existing clock validator also validates contiguous segments and speed bounds.
    continuous_births(segments,0)
    if len(values) == 5:
        return _periodic_births(segments, rate, values)
    result=[];phase=0.
    for s in segments:
        lo_clock=simulation_at(segments,s.start);hi_clock=simulation_at(segments,s.end)
        if not s.emitting or not s.simulating or hi_clock<=lo_clock:continue
        points=sorted({lo_clock,hi_clock,*[v for v in values if lo_clock<v<hi_clock]})
        for a,b in zip(points,points[1:]):
            # Inside each interval the fade is linear; use one-sided values at steps.
            va=strength(values,math.nextafter(a,b));vb=strength(values,math.nextafter(b,a))
            slope=(vb-va)/(b-a)
            amount=rate*(va+vb)*(b-a)*.5
            count=math.floor(phase+amount+1e-10)
            if len(result)+count>1000000:raise ValueError('Particle bake exceeds configured particle limit')
            for i in range(count):
                target=(i+1-phase)/rate;x,y=0.,b-a
                for _ in range(50):
                    mid=(x+y)*.5
                    if va*mid+slope*mid*mid*.5<target:x=mid
                    else:y=mid
                _append_birth(result, segments, s, a+(x+y)*.5)
            phase+=amount-count
    return result


def _append_birth(result, segments, segment, clock):
    lower, upper = segment.start, segment.end
    for _ in range(50):
        middle = (lower + upper) * .5
        if simulation_at(segments, middle) < clock:
            lower = middle
        else:
            upper = middle
    result.append(Birth(len(result), (lower + upper) * .5, clock))


def _cycle_profile(values):
    """Project the shared collection-strength breakpoints onto one cycle."""
    start, rise, fall, cutoff = values
    rise = max(start, rise)
    fall = max(rise, fall)
    finish = max(fall, cutoff)
    points = sorted({0., 1., *(t for t in (start, rise, fall, cutoff) if 0. < t < 1.)})
    pieces, totals = [], []
    area = 0.
    for left, right in zip(points, points[1:]):
        middle = (left + right) * .5
        if middle < start or (cutoff > 0. and middle > cutoff):
            continue
        if middle < rise:
            slope = 1. / (rise - start)
            initial = (left - start) * slope
        elif middle > fall and finish > fall:
            slope = -1. / (finish - fall)
            initial = (left - finish) * slope
        else:
            initial, slope = 1., 0.
        width = right - left
        area += width * (initial + .5 * slope * width)
        pieces.append((left, right, initial, slope))
        totals.append(area)
    return pieces, totals


def _cycle_area(pieces, phase):
    area = 0.
    for left, right, initial, slope in pieces:
        if phase <= left:
            break
        width = min(phase, right) - left
        area += width * (initial + .5 * slope * width)
    return area


def _periodic_births(segments, rate, values):
    if not math.isfinite(rate) or rate < 0.:
        raise ValueError('Emission rate must be finite and nonnegative')
    period = values[-1]
    pieces, totals = _cycle_profile(values[:4])
    if not totals or not rate:
        return []
    area_per_cycle = totals[-1]
    result = []
    remainder = 0.
    for segment in segments:
        if not segment.emitting or not segment.simulating:
            continue
        lower = simulation_at(segments, segment.start)
        upper = simulation_at(segments, segment.end)
        if upper <= lower:
            continue
        first_cycle, offset = divmod(lower, period)
        last_cycle, end_offset = divmod(upper, period)
        first_area = _cycle_area(pieces, offset / period)
        last_area = _cycle_area(pieces, end_offset / period)
        end_area = (last_cycle - first_cycle) * area_per_cycle + last_area
        amount = rate * (period * max(0., end_area - first_area))
        if not math.isfinite(amount):
            raise ValueError('Particle bake exceeds configured particle limit')
        count = math.floor(remainder + amount + 1e-10)
        if len(result) + count > 1000000:
            raise ValueError('Particle bake exceeds configured particle limit')
        for index in range(count):
            target = min(end_area, (index + 1 - remainder) / rate / period + first_area)
            cycle_position = target / area_per_cycle
            boundary = round(cycle_position)
            if boundary > 0 and abs(cycle_position - boundary) <= 4. * math.ulp(cycle_position):
                # An exact cycle total is reached at the last active instant,
                # which can precede the next cycle by an entire inactive gap.
                cycles, in_cycle = boundary - 1, area_per_cycle
            else:
                cycles = max(0, math.ceil(cycle_position) - 1)
                in_cycle = min(area_per_cycle, target - cycles * area_per_cycle)
            piece = bisect_left(totals, in_cycle)
            left, right, initial, slope = pieces[piece]
            area = max(0., in_cycle - (totals[piece - 1] if piece else 0.))
            # Stable quadratic root, including a rising ramp that starts at zero.
            speed = math.sqrt(max(0., initial * initial + 2. * slope * area))
            width = 2. * area / (initial + speed) if area else 0.
            clock = lower + ((cycles + left + min(width, right - left)) * period - offset)
            _append_birth(result, segments, segment, min(upper, max(lower, clock)))
        remainder += amount - count
    return result
