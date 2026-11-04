"""Shared opt-in physics settings for GUI and worker jobs."""
import math

DEFAULTS={'gravity':-9.81,'bounce':.5,'friction':.1,'radius_scale':1.}

def settings(job):
    result={}
    for key,default in DEFAULTS.items():
        try:value=float(job.get('particle_physics_'+key,default))
        except (ValueError,TypeError):raise ValueError('Particle physics '+key+' must be a number.')
        if not math.isfinite(value):raise ValueError('Particle physics '+key+' must be finite.')
        if key in ('bounce','friction') and not 0<=value<=1:raise ValueError('Particle physics '+key+' must be between 0 and 1.')
        if key=='radius_scale' and not 0<=value<=100:raise ValueError('Particle physics radius scale must be between 0 and 100.')
        if key=='gravity' and abs(value)>1000:raise ValueError('Particle physics gravity must be between -1000 and 1000.')
        result[key]=value
    return result

def gui_job(app):
    enabled=getattr(app,'particle_physics_enabled',None)
    moving=getattr(app,'particle_physics_moving',None)
    fields=getattr(app,'particle_physics_fields',{})
    return {'particle_physics_enabled':enabled.get() if enabled is not None else False,
            'particle_physics_moving':moving.get() if moving is not None else False,
            **{'particle_physics_'+key:fields[key].get().strip() if key in fields else value for key,value in DEFAULTS.items()}}
