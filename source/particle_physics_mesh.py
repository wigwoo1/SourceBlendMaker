"""Static, double-sided triangle surfaces for optional Blender physics.

Sweeps a sphere against triangle faces, finite edges and vertices. Surfaces
are shells, not inferred closed solid volumes. Used by optional sprite physics conversion.
"""
import math
from particle_physics import _vector


def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def _inside(p,a,b,c,n):
    return all(dot(cross(sub(y,x),sub(p,x)),n)>=0 for x,y in ((a,b),(b,c),(c,a)))


def _closest(p,a,b,c,n):
    length=dot(n,n)
    if length:
        projected=sub(p,mul(n,dot(sub(p,a),n)/length))
        if _inside(projected,a,b,c,n):return projected
    choices=[]
    for x,y in ((a,b),(b,c),(c,a)):
        edge=sub(y,x);denom=dot(edge,edge)
        t=max(0.,min(1.,dot(sub(p,x),edge)/denom)) if denom else 0.
        choices.append(add(x,mul(edge,t)))
    return min(choices,key=lambda q:dot(sub(p,q),sub(p,q)))


def _roots(a,b,c):
    if a==0:return ()
    disc=b*b-4*a*c
    if disc<0:return ()
    q=-.5*(b+math.copysign(math.sqrt(disc),b))
    return tuple(sorted((q/a,c/q))) if q else (-b/(2*a),)


def sweep_triangle(start,end,triangle,radius=0.):
    start=_vector(start,'trace start');end=_vector(end,'trace end')
    radius=float(radius)
    if not math.isfinite(radius) or radius<0:raise ValueError('Invalid physics radius')
    if len(triangle)!=3:raise ValueError('Physics triangle needs three vertices')
    a,b,c=(_vector(v,'triangle vertex') for v in triangle)
    v=sub(end,start);n=cross(sub(b,a),sub(c,a));length=math.sqrt(dot(n,n))
    nearest=_closest(start,a,b,c,n);offset=sub(start,nearest)
    if dot(offset,offset)<=radius*radius:
        return {'fraction':0.,'normal':None,'start_solid':True}
    best=None
    def accept(t,normal):
        nonlocal best
        if not 0<=t<=1:return
        size=math.sqrt(dot(normal,normal))
        if size==0:return
        normal=mul(normal,1/size)
        if dot(v,normal)>=0:return
        if best is None or t<best['fraction']:
            best={'fraction':t,'normal':normal,'start_solid':False}
    if length:
        unit=mul(n,1/length);height=dot(sub(start,a),unit);speed=dot(v,unit)
        if speed:
            for sign in (-1.,1.):
                t=(sign*radius-height)/speed
                if 0<=t<=1:
                    p=sub(add(start,mul(v,t)),mul(unit,sign*radius))
                    if _inside(p,a,b,c,n):accept(t,mul(unit,sign))
    if radius>0:
        for x,y in ((a,b),(b,c),(c,a)):
            edge=sub(y,x);length2=dot(edge,edge);offset=sub(start,x)
            if length2:
                along=dot(offset,edge)/length2;change=dot(v,edge)/length2
                radial=sub(offset,mul(edge,along));drift=sub(v,mul(edge,change))
                for t in _roots(dot(drift,drift),2*dot(radial,drift),dot(radial,radial)-radius*radius):
                    if 0<=t<=1 and 0<=along+change*t<=1:
                        accept(t,add(radial,mul(drift,t)))
            for t in _roots(dot(v,v),2*dot(offset,v),dot(offset,offset)-radius*radius):
                if 0<=t<=1:accept(t,add(offset,mul(v,t)))
    return best


class TriangleTracer:
    def __init__(self,triangles):
        self.triangles=[];self.bounds=[]
        for triangle in triangles:
            if len(triangle)!=3:raise ValueError('Physics triangle needs three vertices')
            vertices=tuple(_vector(v,'triangle vertex') for v in triangle)
            self.triangles.append(vertices)
            self.bounds.append((tuple(min(v[i] for v in vertices) for i in range(3)),
                                tuple(max(v[i] for v in vertices) for i in range(3))))
        self.tree=self._build(tuple(range(len(self.triangles))))

    def _build(self,indices):
        if not indices:return None
        low=tuple(min(self.bounds[j][0][i] for j in indices) for i in range(3))
        high=tuple(max(self.bounds[j][1][i] for j in indices) for i in range(3))
        if len(indices)<=8:return low,high,indices,None,None
        axis=max(range(3),key=lambda i:high[i]-low[i]);middle=len(indices)//2
        order=sorted(indices,key=lambda j:self.bounds[j][0][axis]/2+self.bounds[j][1][axis]/2)
        return low,high,None,self._build(order[:middle]),self._build(order[middle:])

    def __call__(self,start,end,radius=0.):
        start=_vector(start,'trace start');end=_vector(end,'trace end');radius=float(radius)
        if not math.isfinite(radius) or radius<0:raise ValueError('Invalid physics radius')
        padding=8*math.ulp(max(abs(v) for v in start+end+(radius,)))
        low=tuple(min(a,b)-radius-padding for a,b in zip(start,end))
        high=tuple(max(a,b)+radius+padding for a,b in zip(start,end));best=None
        stack=[self.tree] if self.tree else [];candidates=[]
        while stack:
            a,b,indices,left,right=stack.pop()
            if any(high[j]<a[j] or low[j]>b[j] for j in range(3)):continue
            if indices is not None:candidates.extend(indices)
            else:stack.extend((left,right))
        for i in sorted(candidates):
            hit=sweep_triangle(start,end,self.triangles[i],radius)
            if hit is not None and (best is None or hit['fraction']<best['fraction']):
                best={**hit,'triangle_index':i}
        return best


def snapshot_objects(objects,depsgraph):
    """Snapshot explicit evaluated Blender mesh objects at the current time.

    Caller chooses colliders, excluding particles/helpers. No bpy import is
    needed until called. Matrices are applied to vertices, so nonuniform and
    mirrored scale and evaluated modifiers are included. No future animation
    is implied by a snapshot.
    """
    triangles=[]
    for obj in objects:
        if obj.type!='MESH':raise ValueError('Physics collider must be a mesh: '+obj.name)
        evaluated=obj.evaluated_get(depsgraph);mesh=evaluated.to_mesh()
        if mesh is None:raise ValueError('Cannot evaluate physics collider: '+obj.name)
        try:
            mesh.calc_loop_triangles();matrix=evaluated.matrix_world
            vertices=[tuple(matrix@v.co) for v in mesh.vertices]
            triangles.extend(tuple(vertices[i] for i in tri.vertices) for tri in mesh.loop_triangles)
        finally:evaluated.to_mesh_clear()
    return TriangleTracer(triangles)
