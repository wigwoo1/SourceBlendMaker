import unittest
from types import SimpleNamespace as N
from particle_physics_options import settings,gui_job
from particle_physics_scene import colliders,dynamic_reason
from batch_queue import plan_jobs

class Value:
    def __init__(self,value):self.value=value
    def get(self):return self.value

class Obj(dict):
    def __init__(self,name,**values):
        super().__init__();self.name=name;self.type='MESH';self.hide_render=False
        self.parent=None;self.data=N(shape_keys=None,animation_data=None)
        self.animation_data=None;self.constraints=[];self.modifiers=[];self.material_slots=[]
        self.__dict__.update(values)

class PhysicsOptionsTests(unittest.TestCase):
    def test_defaults_and_gui_batch_propagation(self):
        self.assertEqual(settings({}),{'gravity':-9.81,'bounce':.5,'friction':.1,'radius_scale':1})
        app=N(particle_physics_enabled=Value(True),particle_physics_fields={'bounce':Value('.8')})
        job={**gui_job(app),'output':'unused.blend'}
        self.assertEqual(settings(job)['bounce'],.8)
        self.assertTrue(all(j['particle_physics_enabled'] for j in plan_jobs(['a.dmx','b.dmx'],job,'unused')))
        self.assertFalse(gui_job(N())['particle_physics_enabled'])

    def test_reject_invalid_numbers(self):
        for key,value in [('gravity','nan'),('bounce',1.1),('friction',-.1),('radius_scale',-1),('gravity',1001)]:
            with self.assertRaises(ValueError):settings({'particle_physics_'+key:value})

    def test_exclude_animation_on_mesh_shape_or_parent(self):
        for target in ('self','data','shape','parent'):
            obj=Obj('Animated')
            if target=='self':obj.animation_data=N()
            elif target=='data':obj.data.animation_data=N()
            elif target=='shape':obj.data.shape_keys=N(animation_data=N())
            else:obj.parent=Obj('Parent',animation_data=N())
            self.assertIsNotNone(dynamic_reason(obj))

    def test_static_selection_omits_particles_volumes_and_dynamic_meshes(self):
        world=Obj('world');particle=Obj('particle');particle['sfm_baked_frame']=3
        volume=Obj('beam');volume['sfm_volumetric']=True
        arm=Obj('armature mesh',modifiers=[N(type='ARMATURE')])
        hidden=Obj('hidden',hide_render=True)
        selected,excluded=colliders(N(objects=[world,particle,volume,arm,hidden]))
        self.assertEqual(selected,[world]);self.assertEqual([r['object'] for r in excluded],['armature mesh'])
