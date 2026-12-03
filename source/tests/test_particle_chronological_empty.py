"""Empty collections remain valid parents and produce explicit empty records."""
import unittest
from unittest.mock import Mock,patch
from particle_chronological import Graph
from particle_chronological_bake import _prepare
from test_particle_chronological_startup import definition,sample


class EmptyCollectionTests(unittest.TestCase):
    def test_no_emitter_and_zero_rate_are_reported_without_planning_a_surface(self):
        for zero_rate in (False,True):
            with self.subTest(zero_rate=zero_rate):
                d=definition(initial=0,emit=False)
                if zero_rate:
                    d['modules']['emitters']=[{'function':'emit_continuously','parameters':{'emission_rate':0}}]
                graph=Graph({'definitions':[d]},(0.,0.,0.))
                planner=Mock(side_effect=AssertionError('Empty collection has no surface'))
                passes,records=_prepare(graph,{},planner)
                self.assertEqual(passes,{})
                self.assertTrue(records[0]['no_visual_expected'])
                self.assertEqual(records[0]['empty_geometry_reason'],'No active birth source')
                planner.assert_not_called()
                graph.advance_to(.03,lambda t:((0.,0.,0.),None))
                self.assertEqual(graph.collections[0].birth_count,0)
                self.assertTrue(graph.finished())

    @patch('particle_chronological.sample',side_effect=sample)
    def test_empty_parent_keeps_active_child_and_placement_metadata(self,_):
        parent=definition(initial=0,emit=False)
        parent['modules']['operators']=[{'function':'Set Control Point Positions','parameters':{
            'First Control Point Number':1,'First Control Point Parent':0,
            'First Control Point Location':(1.,2.,3.)}}]
        child=definition(1,0,initial=1,emit=False)
        graph=Graph({'definitions':[parent,child]},(0.,0.,0.))
        planner=Mock(return_value={})
        _,records=_prepare(graph,{},planner)
        self.assertEqual(records[0]['chronological_control_point_placements'][0]['target'],1)
        self.assertTrue(records[0]['no_visual_expected'])
        self.assertTrue(records[1]['simulation_only'])
        self.assertEqual(planner.call_count,1)
        # Exercise child traversal separately from mathutils-only placement.
        graph.collections[0].position_controls=()
        graph.advance_to(.015,lambda t:((0.,0.,0.),None))
        self.assertEqual(graph.collections[0].birth_count,0)
        self.assertEqual(graph.collections[1].birth_count,1)
        self.assertFalse(graph.finished())


if __name__=='__main__':unittest.main()
