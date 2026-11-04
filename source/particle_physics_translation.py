"""Time-aware sweeps for linearly translating, nonrotating mesh surfaces.

Internal adapter; not yet selected by the converter. The offset callback is
sampled at each sweep endpoint. Translation is assumed linear between those
endpoints; arbitrary intervening animation must not be advertised as exact.
"""
import math
from particle_physics import _vector


class TranslatingTracer:
    requires_time=True
    def __init__(self,surface,offset):self.surface,self.offset=surface,offset

    def trace_time(self,start,end,radius,start_time,end_time):
        start_time,end_time=float(start_time),float(end_time)
        if not all(math.isfinite(t) for t in (start_time,end_time)) or end_time<start_time:
            raise ValueError('Invalid translating collision time interval')
        start=_vector(start,'trace start');end=_vector(end,'trace end')
        a=_vector(self.offset(start_time),'collider offset');b=_vector(self.offset(end_time),'collider offset')
        local_start=tuple(p-d for p,d in zip(start,a));local_end=tuple(p-d for p,d in zip(end,b))
        hit=self.surface(local_start,local_end,radius)
        if hit is None:return None
        duration=end_time-start_time
        velocity=tuple((y-x)/duration for x,y in zip(a,b)) if duration else (0.,0.,0.)
        return {**hit,'surface_velocity':velocity}

    def __call__(self,start,end,radius=0.):
        return self.trace_time(start,end,radius,0.,0.)


class CombinedTracer:
    def __init__(self,surfaces):
        self.surfaces=tuple(surfaces)
        self.requires_time=any(getattr(surface,'requires_time',False) for surface in self.surfaces)

    def trace_time(self,start,end,radius,start_time,end_time):
        closest=None
        for index,surface in enumerate(self.surfaces):
            timed=getattr(surface,'trace_time',None)
            hit=timed(start,end,radius,start_time,end_time) if timed else surface(start,end,radius)
            if hit is not None and (closest is None or hit['fraction']<closest['fraction']):
                closest={**hit,'surface_index':index}
        return closest

    def __call__(self,start,end,radius=0.):return self.trace_time(start,end,radius,0.,0.)
