"""Portable particle/scene timing metadata for optional moving collisions.

The first moving-collider binding accepts uninterrupted unit-rate clocks.
Other clocks are retained in exported data, but rejected for moving response
until pause handling and time-dependent surface velocities are implemented.
"""
import math


def encode(segments):
    return [{'start':float(s.start),'end':float(s.end),'simulating':bool(s.simulating),
             'speed_start':float(s.speed_start),'speed_end':float(s.speed_end)} for s in segments]


def unit_rate_origin(clock,body):
    if not clock:raise ValueError('Moving physics requires saved particle clock metadata; reconvert this file')
    previous=None
    for segment in clock:
        a,b,u,v=[float(segment[key]) for key in ('start','end','speed_start','speed_end')]
        if not all(math.isfinite(x) for x in (a,b,u,v)) or b<a:
            raise ValueError('Invalid saved particle clock')
        if previous is not None and abs(a-previous)>1e-8:raise ValueError('Particle clock history is discontinuous')
        previous=b
        if not segment['simulating'] or u!=1 or v!=1:
            raise ValueError('Moving physics with paused or non-unit particle clocks is not implemented')
    try:birth=float(body['birth_time']);simulation=float(body['simulation_time'])
    except (KeyError,ValueError,TypeError):raise ValueError('Moving physics requires saved particle birth timing')
    if not all(math.isfinite(x) for x in (birth,simulation)):
        raise ValueError('Invalid saved particle birth timing')
    if not clock[0]['start']<=birth<=clock[-1]['end']:
        raise ValueError('Particle birth lies outside saved scene clock history')
    if abs((birth-clock[0]['start'])-simulation)>1e-7:
        raise ValueError('Particle birth simulation and scene clocks do not match')
    return birth
