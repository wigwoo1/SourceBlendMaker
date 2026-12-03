import unittest
from unittest.mock import patch

from particle_chronological import Graph, TICKS_PER_SECOND
from particle_tint_provider import SceneTintProvider


def definition(identity=0, parent=None, *, initial=3, cp=0, delay=0., emit=True):
    return {'name':'tinted batch','instance_id':identity,'parent_instance_id':parent,
        'parameters':{'initial_particles':initial},'child_link_parameters':{'delay':delay},
        'modules':{'initializers':[{'function':'Color Random','parameters':{
            'tint_perc':1.,'tint control point':cp,'tint update movement threshold':0}}],
            'emitters':[{'function':'emit_instantaneously','parameters':{'num_to_emit':3}}] if emit else [],
            'operators':[],'forces':[],'constraints':[],'renderers':[]}}


def sample(definition,rng,scale,rotation,**kwargs):
    parameters=definition['modules']['initializers'][0]['parameters']
    packed=kwargs['tint_query'](parameters)
    return {'offset':(0.,0.,0.),'velocity':(0.,0.,0.),'radius':1.,'alpha':1.,'rgb':packed[:3]}


class ChronologicalTintTests(unittest.TestCase):
    @patch('particle_chronological.sample',side_effect=sample)
    def test_startup_and_emitter_each_query_once_per_batch_and_child_shares_parent(self,_):
        definitions=[definition(),definition(1,0,initial=0)]
        queries=[]
        provider=SceneTintProvider(definitions,lambda cp,t:(_ for _ in ()).throw(AssertionError()),
            lambda cp,p,t:(queries.append((cp,p,t)) or (100+round(t*1000),64,32,0)),
            scale=1,context_position=(0,0,0))
        def tint(d,p,points,local):
            return provider.at_collection_step(d,p,graph.host_tick/TICKS_PER_SECOND,local,points)
        graph=Graph({'definitions':definitions},(0.,0.,0.),tint_query=tint)
        graph.advance_to(.015,lambda t:((t*100,0.,0.),None))
        self.assertEqual(len(queries),2)
        self.assertEqual([q[2] for q in queries],[0.,.015])
        self.assertEqual([p['rgb'][0] for p in graph.collections[0].particles],[100]*3+[115]*3)
        self.assertEqual([p['rgb'][0] for p in graph.collections[1].particles],[115]*3)
        self.assertEqual(len(provider.parent_reads),1)

    @patch('particle_chronological.sample',side_effect=sample)
    def test_delayed_child_queries_requested_control_at_host_endpoint(self,_):
        definitions=[definition(),definition(1,0,cp=1,delay=.02,emit=False)]
        calls=[]
        provider=SceneTintProvider(definitions,lambda cp,t:(_ for _ in ()).throw(AssertionError()),
            lambda cp,p,t:(calls.append((cp,p,t)) or (10,20,30,0)),
            scale=.0254,context_position=(0,0,0))
        def tint(d,p,points,local):
            calls.append(('local',d['instance_id'],local))
            return provider.at_collection_step(d,p,12.+graph.host_tick/TICKS_PER_SECOND,local,points)
        graph=Graph({'definitions':definitions},{0:(0.,0.,0.),1:(90.,0.,0.)},tint_query=tint)
        graph.advance_to(.045,lambda t:({0:(t*100,0.,0.),1:(90+t*100,0.,0.)},None))
        self.assertEqual(calls[-1],(1,(94.5,0.,0.),12.045))
        self.assertAlmostEqual(calls[-2][2],.01,places=6)
        self.assertIn(1,graph.force_control_points)

    def test_provider_and_authored_control_are_required(self):
        with self.assertRaisesRegex(ValueError,'requires a lighting provider'):
            Graph({'definitions':[definition()]},(0.,0.,0.))
        with self.assertRaisesRegex(ValueError,'missing control point 1'):
            Graph({'definitions':[definition(cp=1)]},(0.,0.,0.),tint_query=lambda *args:(0,0,0,0))

    def test_operator_written_tint_control_is_not_required_from_scene_objects(self):
        root=definition(initial=0)
        root['modules']['operators']=[{'function':'Set Control Point Positions','parameters':{
            'First Control Point Number':3,'First Control Point Location':(4.,5.,6.)}}]
        child=definition(1,0,cp=3,emit=False)
        graph=Graph({'definitions':[root,child]},(0.,0.,0.),tint_query=lambda *args:(0,0,0,0))
        self.assertNotIn(3,graph.force_control_points)


if __name__=='__main__':unittest.main()
