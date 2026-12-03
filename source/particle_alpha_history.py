"""Approximate ordered opacity history with birth-based fade writes.

Engine tick phase and exact interaction between Source alpha operators remain
unverified. Random oscillator parameters must already be sampled at birth.
"""
import math

def alpha(definition,state,age,lifetime,fade_durations=None,step=1/120,*,_first_tick=0,_current=None,_record=None,_last_tick=None):
    from particle_bake import appearance
    from particle_scalar_remap import remap
    from particle_scalar_oscillation import increment,f32,settings
    from particle_scalar_ramp import simple_settings,step as ramp_step
    if not all(math.isfinite(v) for v in (age,lifetime,step)) or age<0 or lifetime<=0 or step<=0:raise ValueError('Invalid alpha history interval')
    ticks=math.floor(age/step) if _last_tick is None else _last_tick
    if ticks>1000000:raise ValueError('Alpha history exceeds simulation limit')
    times=[i*step for i in range(_first_tick,ticks+1)]
    if not times or times[-1]<age:times.append(age)
    oscillators={index:settings(state.get('scalar_oscillations',{}).get(index,m['parameters'])) for index,m in enumerate(definition['modules']['operators']) if m['function']=='Oscillate Scalar' and m['parameters'].get('operator enabled',True) and m['parameters'].get('oscillation field',7)==7}
    ramps={index:simple_settings(m['parameters']) for index,m in enumerate(definition['modules']['operators'])
           if m['function']=='Ramp Scalar Linear Simple' and m['parameters'].get('operator enabled',True)
           and m['parameters'].get('ramp field',3)==7}
    initial=float(state['alpha']);current=initial if _current is None else _current
    previous=max(0,_first_tick-1)*step
    for time in times:
        enabled_index=-1
        for index,module in enumerate(definition['modules']['operators']):
            p=module['parameters'];name=module['function']
            if not p.get('operator enabled',True):continue
            enabled_index+=1
            if name=='Oscillate Scalar' and p.get('oscillation field',7)==7:
                sampled=oscillators[index]
                current=f32(current+increment(sampled,time,lifetime,time-previous))
                current=min(1.,max(0.,current))
            elif index in ramps:
                current=ramp_step(ramps[index],current,time,lifetime,time-previous)
            elif name=='Remap Scalar' and p['output field']==7:
                value={1:lifetime,7:current,8:state['creation_simulation_time']}[p['input field']]
                current=remap(p,value,current)
            elif name in ('Alpha Fade In Simple','Alpha Fade Out Simple'):
                from particle_bake import simple_fade_value
                current=simple_fade_value(name,p,time/lifetime,current,initial)
            elif name=='Alpha Fade Out Random':
                from particle_random_fade import RandomFade,duration_for_birth
                fade=RandomFade(name,p)
                current=fade.opacity(duration_for_birth(fade,fade_durations,enabled_index),time,lifetime,current,initial)
            elif name in ('Alpha Fade and Decay','Alpha Fade In Random'):
                single={**definition,'modules':{**definition['modules'],'operators':[module]}}
                durations={0:fade_durations[enabled_index]} if fade_durations and enabled_index in fade_durations else None
                if name=='Alpha Fade and Decay':
                    from particle_alpha_decay import update
                    current,_=update(p,time,lifetime,current,initial)
                else:current=initial*appearance(single,time,lifetime,1.,durations)[1]
            elif name=='Oscillate Scalar Simple' and int(p.get('oscillation field',7))==7:
                from particle_oscillation import delta
                current=min(1.,max(0.,current+delta(p,time)-delta(p,previous)))
        previous=time
        if _record is not None:_record(time,current)
    if not math.isfinite(current):raise ValueError('Invalid resulting particle alpha')
    return min(1.,max(0.,current))


class History:
    """Cache fixed ticks; fractional queries never change later tick results.

    Uses the converter's approximate 120 Hz schedule, not SFM's native clock.
    Input definition/state must remain unchanged after construction.
    """
    def __init__(self,definition,state,lifetime,fade_durations=None,step=1/120):
        self.definition=definition;self.state=state;self.lifetime=lifetime
        self.fade_durations=fade_durations;self.step=step;self.values=[]
        if not math.isfinite(step) or step<=0:raise ValueError('Invalid alpha history interval')

    def query(self,age):
        if not math.isfinite(age) or age<0:raise ValueError('Invalid alpha history age')
        ticks=math.floor(age/self.step)
        if ticks>1000000:raise ValueError('Alpha history exceeds simulation limit')
        if len(self.values)<=ticks:
            alpha(self.definition,self.state,ticks*self.step,self.lifetime,self.fade_durations,self.step,
                  _first_tick=len(self.values),_current=self.values[-1] if self.values else None,
                  _record=lambda time,value:self.values.append(value),_last_tick=ticks)
        current=self.values[ticks]
        if ticks*self.step<age:
            return alpha(self.definition,self.state,age,self.lifetime,self.fade_durations,self.step,
                         _first_tick=ticks+1,_current=current)
        return min(1.,max(0.,current))
