import unittest
from types import SimpleNamespace as N
from particle_physics_scene import translation_reason,translation_is_animated

def obj():return N(parent=None,data=None,animation_data=None,constraints=[],modifiers=[])
def curve(path,values,mode='LINEAR'):
    return N(mute=False,modifiers=[],data_path=path,keyframe_points=[N(co=(i,v),interpolation=mode,handle_left=(i-.1,v),handle_right=(i+.1,v)) for i,v in enumerate(values)])
def animated(*curves):
    result=obj()
    result.animation_data=N(drivers=[],nla_tracks=[],action_blend_type='REPLACE',action_influence=1,
      action_slot=N(handle=7),action=N(layers=[N(strips=[N(channelbags=[N(slot_handle=7,fcurves=curves)])])]))
    return result

class TranslationSelectionTests(unittest.TestCase):
    def test_linear_location_with_constant_basis_is_allowed(self):
        self.assertIsNone(translation_reason(animated(curve('location',[0,1]),curve('rotation_quaternion',[1,1]))))
        self.assertTrue(translation_is_animated(animated(curve('location',[0,1]))))
        self.assertFalse(translation_is_animated(animated(curve('location',[1,1]),curve('rotation_quaternion',[1,1]))))

    def test_rotation_and_scale_changes_are_rejected(self):
        for path in ('rotation_euler','rotation_quaternion','scale','hide_render'):
            self.assertIn('Rotation',translation_reason(animated(curve(path,[0,1]))))

    def test_nonconstant_bezier_and_constant_jump_are_rejected(self):
        for mode in ('BEZIER','CONSTANT'):
            self.assertIn('Nonlinear',translation_reason(animated(curve('location',[0,1],mode))))
        self.assertIsNone(translation_reason(animated(curve('rotation_euler',[.5,.5],'BEZIER'))))

    def test_curved_handles_on_constant_values_are_rejected(self):
        c=curve('rotation_euler',[.5,.5],'BEZIER');c.keyframe_points[0].handle_right=(.2,1)
        self.assertIsNotNone(translation_reason(animated(c)))

    def test_parent_translation_allowed_but_deformation_rejected(self):
        child=obj();child.parent=animated(curve('location',[0,1]))
        self.assertIsNone(translation_reason(child))
        child.modifiers=[N(type='ARMATURE')]
        self.assertIn('deforming',translation_reason(child))

    def test_slot_and_driver_guards(self):
        a=animated(curve('location',[0,1]));a.animation_data.action_slot.handle=8
        self.assertIn('slot',translation_reason(a))
        b=animated(curve('location',[0,1]));b.animation_data.drivers=[N()]
        self.assertIn('Drivers',translation_reason(b))
