"""Stateless node expression for birth-based opacity writes on a 120 Hz grid.

Maintained effects support only absolute fade writes, so the latest write time
and authored order determine opacity. This is the converter clock approximation,
not Source tick parity. The math callback may create Blender nodes or evaluate
scalars for tests.
"""


def build(math_node,operators,age,lifetime,initial,fade_attribute,rate=120.):
    m=math_node
    def ge(a,b):return m('SUBTRACT',1,m('LESS_THAN',a,b))
    def clamp(x):return m('MINIMUM',1,m('MAXIMUM',0,x))
    def select(flag,yes,no):return m('ADD',m('MULTIPLY',flag,yes),m('MULTIPLY',m('SUBTRACT',1,flag),no))
    current=initial;last=-1.
    def write(time,value,valid):
        nonlocal current,last
        take=m('MULTIPLY',valid,ge(time,last))
        current=select(take,value,current);last=select(take,time,last)
    fraction=m('DIVIDE',age,lifetime)
    for module in operators:
        p=module['parameters'];name=module['function']
        if not p.get('operator enabled',True):continue
        if name in ('Alpha Fade In Random','Alpha Fade Out Random'):
            incoming=name=='Alpha Fade In Random';word='in' if incoming else 'out'
            duration=m('MAXIMUM',fade_attribute('fade_'+word),1e-7)
            proportional=p.get('proportional 0/1',True)
            elapsed=fraction if proportional else age
            value=elapsed if incoming else m('SUBTRACT',1 if proportional else lifetime,elapsed)
            fade=clamp(m('DIVIDE',value,duration))
            valid=ge(age,0)
            if not incoming:
                valid=m('MULTIPLY',valid,m('LESS_THAN',value,duration))
                if p.get('ease in and out',True):
                    fade=m('MULTIPLY',m('MULTIPLY',fade,fade),m('SUBTRACT',3,m('MULTIPLY',2,fade)))
            write(age,m('MULTIPLY',initial,fade),valid)
        elif name=='Alpha Fade and Decay':
            for start,end,low,high in (
                (float(p.get('start_fade_in_time',0)),float(p.get('end_fade_in_time',.5)),float(p.get('start_alpha',1)),1.),
                (float(p.get('start_fade_out_time',.5)),float(p.get('end_fade_out_time',1)),1.,float(p.get('end_alpha',0)))):
                if end<=start:continue
                begin=m('MULTIPLY',start,lifetime);stop=m('MULTIPLY',end,lifetime)
                active=m('MULTIPLY',ge(age,begin),m('LESS_THAN',age,stop))
                # Last regular tick strictly before the half-open window end.
                last_tick=m('MINIMUM',m('FLOOR',m('MULTIPLY',age,rate)),
                            m('SUBTRACT',m('CEIL',m('MULTIPLY',stop,rate)),1))
                prior=m('DIVIDE',last_tick,rate)
                time=select(active,age,prior)
                valid=m('MULTIPLY',ge(time,0),m('MULTIPLY',ge(time,begin),m('LESS_THAN',time,stop)))
                t=clamp(m('DIVIDE',m('SUBTRACT',m('DIVIDE',time,lifetime),start),end-start))
                smooth=m('MULTIPLY',m('MULTIPLY',t,t),m('SUBTRACT',3,m('MULTIPLY',2,t)))
                value=m('MULTIPLY',initial,m('ADD',low,m('MULTIPLY',high-low,smooth)))
                write(time,value,valid)
    alive=m('MULTIPLY',ge(age,0),m('LESS_THAN',age,lifetime))
    return m('MULTIPLY',clamp(current),alive)
