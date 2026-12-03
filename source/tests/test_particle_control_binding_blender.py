"""Control-point attachment errors must identify the missing imported point."""
import unittest
import test_particle_child_cp_blender as fixture


@unittest.skipIf(fixture.bpy is None,"Run using Blender's Python")
class AttachmentBindingTests(unittest.TestCase):
    def setUp(self):
        fixture.bpy.ops.wm.read_factory_settings(use_empty=True)
        self.base=fixture.ChildControlPointBakeTests();self.base.setUp()

    def bake(self,bindings):
        from particle_bake import bake
        d=fixture.definition('attachment',0,None,fixture.module('emit_instantaneously',num_to_emit=1),[0,0,0])
        d['children']=[]
        d['modules']['operators'].append(fixture.module('Movement Lock to Control Point',control_point_number=4))
        return bake(fixture.System(),{'definitions':[d],'control_points':bindings},
            fixture.Shot(),self.base.scene,[1,6],[0.,.5],10.,
            {'fixture.vmt':self.base.material},fixture.Curves,scale=1.)

    def test_missing_index_and_empty_binding_report_the_attachment_point(self):
        for bindings in ([{'id':'cp0'}],[{'id':'cp0'},None,None,None,None]):
            result=self.bake(bindings)
            self.assertEqual(result[0]['reason'],'Particle attachment requires imported control point 4')

    def test_existing_attachment_binding_still_generates_animation(self):
        obj=fixture.bpy.data.objects.new('CP4',None);obj['sfm_transform_id']='cp4'
        self.base.scene.collection.objects.link(obj)
        result=self.bake([{'id':'cp0'},None,None,None,{'id':'cp4'}])
        self.assertFalse(result[0].get('reason'),result)
        self.assertGreater(result[0]['frame_meshes'],0)
