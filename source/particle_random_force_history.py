"""Prototype adapter for production's approximate 60 Hz random-force stream.

Does not implement Source RNG or engine force semantics.
"""
import math,random
from particle_chronological_emission import strength, unconditional_strength
from particle_pull_integrator import vec


def timed_strength(parameters):
    """Validate random-force strength and identify forces that need the collection clock."""
    strength(parameters, 0.)
    return not unconditional_strength(parameters)


def describe_strength(modules):
    """Report authored force timing without claiming Source RNG parity."""
    from particle_emitter_fade import KEYS
    result = []
    for module in modules:
        p = module['parameters']
        if module['function'] != 'random force' or not p.get('operator enabled', True):
            continue
        timing = {key: p[key] for key in (*KEYS, 'operator fade oscillate') if p.get(key, 0)}
        if timing:
            result.append({'authored': timing, 'uses_collection_clock': timed_strength(p)})
    return result


def history(modules,seed):
    streams=[]
    for index,module in enumerate(modules):
        parameters=module['parameters']
        if module['function']!='random force' or not parameters.get('operator enabled',True):continue
        low=vec(parameters.get('min force',(0,0,0)));high=vec(parameters.get('max force',(0,0,0)))
        timing = parameters if timed_strength(parameters) else None
        streams.append((random.Random(str(seed)+':'+str(index)),low,high,[],timing))
    def acceleration(age, collection_time=None):
        age=float(age)
        if not math.isfinite(age) or age<0:raise ValueError('Invalid force age')
        # Snap arithmetic noise at a known 60 Hz boundary to the new tick.
        ticks=age*60;nearest=round(ticks)
        if abs(ticks-nearest)<1e-10:ticks=float(nearest)
        tick=math.floor(ticks)
        if tick>100000:raise ValueError('Random force history exceeds prototype limit')
        result=[0.,0.,0.]
        for rng,low,high,samples,timing in streams:
            amount = strength(timing, age if collection_time is None else collection_time) if timing else 1.
            if amount <= 0.:
                continue
            while len(samples)<=tick:
                samples.append(tuple(rng.uniform(a,b) for a,b in zip(low,high)))
            for axis in range(3):result[axis]+=samples[tick][axis]*amount
        return vec(result)
    return acceleration
