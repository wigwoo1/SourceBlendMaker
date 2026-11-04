"""Optional bridge from imported sprite births to editable physics geometry.

Enabled through the GUI's experimental sprite physics switch. Stores original coordinates, so a
rebake replaces the previous result rather than applying displacement twice.
Appearance, UVs, frame visibility and material slots are retained.
"""
import json,math
from particle_physics import BounceHistory
from particle_physics_clock import unit_rate_origin,encode


class Capture:
    def __init__(self):self.frames=[];self.bodies={};self.clocks={}

    def add(self,obj,group,samples,clock=None):
        if clock is not None:
            timing=encode(clock)
            if group in self.clocks and self.clocks[group]!=timing:raise ValueError('Inconsistent particle clock history')
            self.clocks[group]=timing
        original=[tuple(vertex.co) for vertex in obj.data.vertices];quads=[]
        for sample in samples:
            key=group+':'+str(sample['birth'])
            body={name:sample[name] for name in ('position','velocity','radius')}
            if clock is not None:
                body.update(clock_group=group,birth_time=sample['birth_time'],simulation_time=sample['simulation_time'])
            if key in self.bodies and self.bodies[key]!=body:
                raise ValueError('Inconsistent particle birth data for physics')
            self.bodies[key]=body
            quads.append({'body':key,'age':sample['age'],'center':sample['center'],'vertices':sample['vertices']})
        self.frames.append({'object':obj.name,'original':original,'quads':quads})

    def dump(self):return json.dumps({'version':2,'bodies':self.bodies,'frames':self.frames,'clocks':self.clocks},allow_nan=False)

    @classmethod
    def load(cls,text):
        payload=json.loads(text)
        if payload.get('version') not in (1,2):raise ValueError('Unsupported particle physics data version')
        capture=cls();capture.bodies=payload['bodies'];capture.frames=payload['frames']
        capture.clocks=payload.get('clocks',{})
        return capture

    def apply(self,scene,trace,*,gravity=-9.81,bounce=.5,friction=.1,radius_scale=1.,progress=None):
        radius_scale=float(radius_scale)
        if not math.isfinite(radius_scale) or radius_scale<0:raise ValueError('Invalid physics radius scale')
        histories={key:BounceHistory(body['position'],body['velocity'],trace,
            acceleration=(0,0,float(gravity)),radius=float(body['radius'])*radius_scale,
            restitution=float(bounce),friction=float(friction),
            time_origin=unit_rate_origin(self.clocks.get(body.get('clock_group')),body) if getattr(trace,'requires_time',False) else 0.) for key,body in self.bodies.items()}
        updates=[]
        for frame_number,frame in enumerate(self.frames):
            if progress and (frame_number%30==0 or frame_number==len(self.frames)-1):
                progress('Added particle physics: frame mesh '+str(frame_number+1)+'/'+str(len(self.frames)))
            obj=scene.objects.get(frame['object'])
            if obj is None or obj.type!='MESH':raise ValueError('Missing physics frame mesh: '+frame['object'])
            if len(obj.data.vertices)!=len(frame['original']):raise ValueError('Particle topology changed; cannot rebake physics')
            coordinates=[list(v) for v in frame['original']]
            for quad in frame['quads']:
                position,_=histories[quad['body']].sample(quad['age'])
                delta=[a-b for a,b in zip(position,quad['center'])]
                for index in quad['vertices']:
                    coordinates[index]=[v+d for v,d in zip(frame['original'][index],delta)]
            updates.append((obj,[v for p in coordinates for v in p]))
        # No geometry changes if validation or simulation fails in any frame.
        for obj,coordinates in updates:
            obj.data.vertices.foreach_set('co',coordinates);obj.data.update()
        return {'bodies':len(histories),'frame_meshes':len(updates),
                'contacts':sum(len(history.contacts) for history in histories.values()),
                'limitations':['Linear translating surfaces only; no rotation/deformation' if getattr(trace,'requires_time',False) else 'Static surfaces only','Initial velocity estimated over 1 ms',
                               'Constant birth radius and added world gravity; source motion after birth is replaced',
                               'Sprite translation only; locks, plane constraints, trails, ropes and maintained-count paths are not captured']}


def install_rebake(capture,scene,colliders,settings=None,*,moving=False,shot_start=0.,fps=30.):
    """Store portable source/settings and a manual rebake script in a blend.

    Does not enable script auto-execution. Caller applies initial physics
    separately and chooses explicit, validated collider objects.
    """
    import bpy
    from pathlib import Path
    root=Path(__file__).resolve().parent
    control=bpy.data.objects.new('SFM Particle Physics',None);scene.collection.objects.link(control)
    values={'gravity':-9.81,'bounce':.5,'friction':.1,'radius_scale':1.}
    values.update(settings or {})
    for key,value in values.items():control[key]=float(value)
    control['colliders']=json.dumps([obj.name for obj in colliders])
    control['moving_colliders_enabled']=bool(moving);control['shot_start']=float(shot_start);control['timeline_fps']=float(fps)
    data=bpy.data.texts.new(scene.name+' particle physics data.json');data.write(capture.dump())
    bundle=bpy.data.texts.new(scene.name+' particle physics implementation.py')
    for name,remove in [('particle_physics.py',None),('particle_physics_mesh.py','from particle_physics import _vector\n'),('particle_physics_clock.py',None),('particle_physics_translation.py','from particle_physics import _vector\n'),('particle_physics_capture.py','from particle_physics import BounceHistory\n'),('particle_physics_scene.py',None)]:
        text=(root/name).read_text(encoding='utf-8')
        if name=='particle_physics_capture.py':text=text.replace('from particle_physics_clock import unit_rate_origin,encode\n','')
        if name=='particle_physics_scene.py':
            for line in ('    from particle_physics_mesh import snapshot_objects\n','    from particle_physics_translation import TranslatingTracer,CombinedTracer\n','    from particle_physics_capture import install_rebake\n'):
                text=text.replace(line,'')
        bundle.write((text.replace(remove,'') if remove else text)+'\n')
    control['source_data']=data.name;control['implementation']=bundle.name
    script=bpy.data.texts.new(scene.name+' REBAKE PARTICLE PHYSICS.py')
    script.write('''# Edit custom properties on the SFM Particle Physics object, then Run Script.
import bpy,json
scene=bpy.context.scene
control=scene.objects.get(scene['sfm_physics_controller'])
if control is None:raise ValueError('Particle physics settings object is missing')
ns={}
exec(bpy.data.texts[control['implementation']].as_string(),ns)
capture=ns['Capture'].load(bpy.data.texts[control['source_data']].as_string())
colliders=[]
for name in json.loads(control['colliders']):
    obj=scene.objects.get(name)
    if obj is None:raise ValueError('Missing physics collider: '+name)
    reason=ns['translation_reason'](obj) if control.get('moving_colliders_enabled',False) else ns['dynamic_reason'](obj)
    if reason:raise ValueError('Collider is no longer static or supported translation: '+name+' ('+reason+')')
    colliders.append(obj)
trace,binding=ns['build_trace'](scene,colliders,moving=control.get('moving_colliders_enabled',False),shot_start=control.get('shot_start',0.),fps=control.get('timeline_fps',30.))
result=capture.apply(scene,trace,**{key:float(control[key]) for key in ('gravity','bounce','friction','radius_scale')})
print('Particle physics rebaked:',result)
''')
    control['rebake_script']=script.name;scene['sfm_physics_controller']=control.name
    return {'settings_object':control.name,'source_data':data.name,'rebake_script':script.name,
            'portable':True,'auto_execution_enabled':False}
