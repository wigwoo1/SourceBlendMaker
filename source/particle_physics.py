"""Optional particle physics foundation; not yet connected to conversion.

Static collision trace protocol: (start, end, radius) -> None or a mapping
with fraction, normal and start_solid. Units must be consistent throughout.
Velocity Verlet uses a fixed simulation step and swept linear drift segments.
Intermediate playback samples interpolate cached positions. This is added
physics, not a reconstruction of Source's simulation or force ordering.
"""
import math
from bisect import bisect_right


def _vector(value,label):
    result=tuple(map(float,value))
    if len(result)!=3 or not all(math.isfinite(v) for v in result):
        raise ValueError('Invalid physics '+label)
    return result


class BounceHistory:
    """Deterministic static-collider motion with bounded contact iteration.

    Constant acceleration and radius in this first implementation. Moving
    colliders and forces depending on position/velocity require a later scene
    adapter; passing a time-dependent trace is not supported by this protocol.
    """
    def __init__(self,position,velocity,trace,acceleration=(0,0,0),radius=0.,
                 restitution=.5,friction=0.,step=1/120,skin=1e-6,max_impacts=16):
        position=_vector(position,'position');velocity=_vector(velocity,'velocity')
        self.acceleration=_vector(acceleration,'acceleration')
        self.radius=float(radius);self.restitution=float(restitution)
        self.friction=float(friction);self.step=float(step);self.skin=float(skin)
        for label,value in (('radius',self.radius),('restitution',self.restitution),
                            ('friction',self.friction),('step',self.step),('skin',self.skin)):
            if not math.isfinite(value) or value<0:raise ValueError('Invalid physics '+label)
        if self.step==0 or self.skin==0:raise ValueError('Physics step and skin must be positive')
        if self.restitution>1 or self.friction>1:raise ValueError('Physics bounce and friction must be between zero and one')
        if type(max_impacts) is not int or max_impacts<1:raise ValueError('Invalid physics impact limit')
        self.max_impacts=max_impacts;self.trace=trace
        self.states=[(position,velocity)];self.paths=[];self.contacts=[];self.initial_checked=False

    def _advance(self):
        position,velocity=self.states[-1];dt=self.step
        drift=tuple(v+a*dt/2 for v,a in zip(velocity,self.acceleration))
        remaining=dt;elapsed=0.;events=[];path=[(0.,position,drift)]
        for _ in range(self.max_impacts+1):
            end=tuple(p+v*remaining for p,v in zip(position,drift))
            hit=self.trace(position,end,self.radius)
            if hit is None:
                position=end;break
            if len(events)>=self.max_impacts:
                raise ValueError('Particle physics exceeded impact limit in one simulation step')
            if hit.get('start_solid'):raise ValueError('Particle physics starts inside collision geometry')
            fraction=float(hit['fraction'])
            if not math.isfinite(fraction) or not 0<=fraction<=1:raise ValueError('Invalid physics impact fraction')
            normal=_vector(hit['normal'],'impact normal')
            length=math.sqrt(sum(v*v for v in normal))
            if length<=1e-12:raise ValueError('Invalid physics impact normal')
            normal=tuple(v/length for v in normal)
            inward=sum(v*n for v,n in zip(drift,normal))
            if inward>=0:raise ValueError('Physics trace returned a non-entering impact')
            position=tuple(p+(q-p)*fraction for p,q in zip(position,end))
            elapsed+=remaining*fraction;remaining*=1-fraction
            events.append({'age':(len(self.states)-1)*dt+elapsed,'position':position,'normal':normal})
            path.append((elapsed,position,drift))
            drift=tuple((v-inward*n)*(1-self.friction)-self.restitution*inward*n for v,n in zip(drift,normal))
            # Stay outside the closed collision hull on the next trace.
            position=tuple(p+n*self.skin for p,n in zip(position,normal))
            path.append((elapsed,position,drift))
            if remaining<=dt*1e-12:break
        velocity=tuple(v+a*dt/2 for v,a in zip(drift,self.acceleration))
        position=_vector(position,'simulated position');velocity=_vector(velocity,'simulated velocity')
        # Commit only after a complete step succeeds, so failed queries cannot
        # leave a partly updated cache behind.
        path.append((dt,position,drift))
        self.states.append((position,velocity));self.paths.append(path);self.contacts.extend(events)

    def sample(self,age):
        age=float(age)
        if not math.isfinite(age) or age<0:raise ValueError('Invalid physics age')
        if not self.initial_checked:
            position=self.states[0][0]
            if self.trace(position,position,self.radius) is not None:
                raise ValueError('Particle physics starts inside or touching collision geometry')
            self.initial_checked=True
        tick=age/self.step;low=math.floor(tick);blend=tick-low
        required=low+(blend>0)
        while len(self.states)<=required:self._advance()
        a=self.states[low]
        if blend==0:return a
        path=self.paths[low];local=blend*self.step
        index=bisect_right([point[0] for point in path],local)-1
        start,p,v=path[index];end,q,_=path[index+1]
        amount=(local-start)/(end-start)
        position=tuple(x+(y-x)*amount for x,y in zip(p,q))
        velocity=tuple(x+acc*(local-self.step/2) for x,acc in zip(v,self.acceleration))
        return position,velocity
