"""Installed axis-rotation buffer math; Source trig/tick parity is unverified.

PET class/metadata and both position writes are traced in
diagnostics/axis_rotation_static_20261203.json. Operates in Source coordinates.
"""
import math
from particle_scalar_oscillation import f32

FUNCTION = 'Movement Rotate Particle Around Axis'
EPSILON = 2. ** -23


def _vector(value):
    if isinstance(value, str):value=value.replace(',', ' ').split()
    if len(value)!=3:raise ValueError('Axis rotation requires three vector components')
    result=tuple(f32(float(v)) for v in value)
    if not all(map(math.isfinite,result)):raise ValueError('Nonfinite axis rotation vector')
    return result


def settings(parameters):
    axis=_vector(parameters.get('Rotation Axis',(0.,0.,1.)))
    squared=f32(f32(f32(axis[0]*axis[0])+f32(axis[1]*axis[1]))+f32(axis[2]*axis[2]))
    length=f32(math.sqrt(squared))
    inverse=f32(1./f32(length+EPSILON))
    axis=tuple(f32(v*inverse) for v in axis)
    rate=parameters.get('Rotation Rate',180.)
    if isinstance(rate,bool):raise ValueError('Invalid axis rotation rate')
    rate=f32(float(rate))
    control=parameters.get('Control Point',0)
    local=parameters.get('Use Local Space',False)
    if not math.isfinite(rate):raise ValueError('Nonfinite axis rotation rate')
    if type(control) is not int or not 0<=control<64:raise ValueError('Invalid axis rotation control point')
    if type(local) is not bool:raise ValueError('Invalid axis rotation local-space flag')
    return {'axis':axis,'rate':rate,'control_point':control,'local_space':local}


def _rotate(rows,vector):
    return tuple(f32(f32(f32(row[1]*vector[1])+f32(row[0]*vector[0]))+f32(row[2]*vector[2]))
                 for row in rows)


def matrix(config,interval,orientation=None):
    """Full collection-step angle, not strength- or particle-age-scaled."""
    interval=f32(interval)
    if not math.isfinite(interval) or interval<0:raise ValueError('Invalid axis rotation interval')
    axis=config['axis']
    if config['local_space']:
        if orientation is None:raise ValueError('Local axis rotation requires its control-point orientation')
        rows=tuple(_vector(row) for row in orientation)
        if len(rows)!=3:raise ValueError('Expected a three-by-three control orientation')
        axis=_rotate(rows,axis)
    angle=f32(f32(interval*config['rate'])*(math.pi/180.))
    sine,cosine=f32(math.sin(angle)),f32(math.cos(angle))
    x,y,z=axis
    one_minus=f32(1.-cosine)
    xx,yy,zz=f32(x*x),f32(y*y),f32(z*z)
    xy,xz,yz=(f32(f32(a*b)*one_minus) for a,b in ((x,y),(x,z),(y,z)))
    xs,ys,zs=(f32(a*sine) for a in axis)
    # Preserve the native helper's operation boundaries, including its slightly
    # sub-unit normalized axes and zero-axis cosine scaling.
    return ((f32(f32(f32(1.-xx)*cosine)+xx),f32(xy-zs),f32(xz+ys)),
            (f32(xy+zs),f32(f32(f32(1.-yy)*cosine)+yy),f32(yz-xs)),
            (f32(xz-ys),f32(yz+xs),f32(f32(f32(1.-zz)*cosine)+zz)))


def apply(rows,current,previous,pivot,amount):
    """Blend rotated displacements into both buffers, preserving native order."""
    amount=f32(amount)
    if not math.isfinite(amount):raise ValueError('Nonfinite axis rotation strength')
    result=[]
    for point in (current,previous):
        relative=tuple(f32(a-b) for a,b in zip(point,pivot))
        rotated=_rotate(rows,relative)
        result.append(tuple(f32(a+f32(f32(f32(b-a)+c)*amount))
                            for a,b,c in zip(point,pivot,rotated)))
    return tuple(result)
