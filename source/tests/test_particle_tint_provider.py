import unittest
from particle_tint_provider import SceneTintProvider

class ProviderTests(unittest.TestCase):
    def test_collection_step_uses_source_buffers_without_scene_callback(self):
        root={'instance_id':0,'parent_instance_id':None};queries=[]
        def stale_scene(cp,time):raise AssertionError('Step tint must use solver CP buffers')
        provider=SceneTintProvider([root],stale_scene,
            lambda cp,p,t:(queries.append((cp,p,t)) or (64,128,192,0)),
            scale=.0254,context_position=(0,0,0))
        self.assertEqual(provider.at_collection_step(root,{'tint_perc':1,'tint control point':3},
            10.5,.25,{0:(0,0,0),3:(100,200,300)}),(64,128,192,0))
        self.assertEqual(queries,[(3,(100.,200.,300.),10.5)])
        with self.assertRaisesRegex(ValueError,'control point unavailable'):
            provider.at_collection_step(root,{'tint_perc':1,'tint control point':4},11.,.5,{0:(0,0,0)})

    def test_collection_step_parent_cache_uses_host_time_for_delayed_child(self):
        root={'instance_id':0,'parent_instance_id':None};child={'instance_id':1,'parent_instance_id':0}
        queries=[]
        provider=SceneTintProvider([root,child],lambda cp,t:(_ for _ in ()).throw(AssertionError()),
            lambda cp,p,t:(queries.append(t) or (100+int(t),0,0,0)),
            scale=1,context_position=(0,0,0))
        parameters={'tint_perc':1,'tint update movement threshold':0}
        provider.at_collection_step(root,parameters,10.,0.,{0:(0,0,0)})
        provider.at_collection_step(root,parameters,11.,1.,{0:(100,0,0)})
        # Local child time is behind its parent; it still reads the cache at
        # the shared host endpoint, rather than rewinding to local time .1.
        value=provider.at_collection_step(child,parameters,11.,.1,{0:(900,0,0)})
        self.assertEqual(value,(111,0,0,0))
        self.assertEqual(queries,[10.,11.])
        self.assertEqual(provider.parent_reads,[{'instance':1,'parent':0,'time':11.}])

    def test_per_particle_queries_use_world_birth_positions_and_bypass_parent_cache(self):
        root={'instance_id':0,'parent_instance_id':None}
        child={'instance_id':1,'parent_instance_id':0}
        samples=[]
        def query(cp,point,time):
            samples.append((cp,point,time))
            return (int(point[0]),32,64,0)
        provider=SceneTintProvider([root,child],lambda cp,t:(0,0,0),query,scale=.5,context_position=(0,0,0))
        provider(root,{'tint_perc':1},0,0)
        self.assertEqual(provider.at_particle(child,(5.,0.,0.),0)[0],10)
        self.assertEqual(provider.at_particle(child,(10.,0.,0.),0)[0],20)
        self.assertEqual(samples[1:],[(None,(10.,0.,0.),0),(None,(20.,0.,0.),0)])
        self.assertEqual(provider.particle_queries,{1:2})
        self.assertEqual(provider.histories[1].times,[])
        self.assertEqual(provider.parent_reads,[])
    def test_source_units_cache_clock_and_parent_history(self):
        root={'instance_id':0,'parent_instance_id':None}
        child={'instance_id':1,'parent_instance_id':0}
        queries=[]
        def position(cp,time):return ((64 if time>=2 else 0)*.0254,0,0)
        def query(cp,point,time):queries.append((cp,point,time));return (32 if time<2 else 224,64,128,0)
        provider=SceneTintProvider([root,child],position,query,context_position=(0,0,0))
        p={'tint_perc':1}
        provider(root,p,1,1);provider(root,p,2,2)
        self.assertEqual(provider(child,p,.5,.5)[0],32)
        self.assertEqual(provider(child,p,1.5,1.5)[0],32)
        self.assertEqual(provider(child,p,2.5,2.5)[0],224)
        self.assertEqual(queries[1],(0,(64.,0.,0.),2))
        self.assertEqual(len(queries),3)
        self.assertEqual(len(provider.parent_reads),2)
    def test_cache_refresh_uses_current_query_time(self):
        root={'instance_id':0,'parent_instance_id':None};times=[]
        def query(cp,p,t):times.append(t);return (int(t),0,0,0)
        provider=SceneTintProvider([root],lambda cp,t:(t,0,0),query,scale=1,context_position=(0,0,0))
        parameters={'tint_perc':1,'tint update movement threshold':0}
        self.assertEqual(provider(root,parameters,1,1)[0],1)
        self.assertEqual(provider(root,parameters,2,2)[0],2)
        self.assertEqual(times,[1,2])
        with self.assertRaises(ValueError):provider(root,parameters,1.5,1.5)
    def test_multiple_renderer_passes_share_identical_tint_state(self):
        definition={'instance_id':4,'parent_instance_id':None}
        queries=[]
        provider=SceneTintProvider([definition],lambda cp,t:(0,0,0),
            lambda cp,p,t:(queries.append((cp,p,t)) or (90,120,210,0)),
            scale=1,context_position=(0,0,0))
        pass_zero={**definition,'renderer_pass_index':0,'renderer_pass_count':2}
        pass_one={**definition,'renderer_pass_index':1,'renderer_pass_count':2}
        parameters={'tint_perc':1,'tint update movement threshold':32}
        self.assertEqual(provider(pass_zero,parameters,1,1),(90,120,210,0))
        self.assertEqual(provider(pass_one,parameters,1,1),(90,120,210,0))
        self.assertEqual(len(queries),1)
        self.assertEqual(provider.histories[4].times,[1,1])
    def test_invalid_graphs_rejected(self):
        for graph in ([{'instance_id':0,'parent_instance_id':0}],
                      [{'instance_id':0,'parent_instance_id':3}],
                      [{'instance_id':0},{'instance_id':0}]):
            with self.assertRaises(ValueError):SceneTintProvider(graph,lambda cp,t:(0,0,0),lambda cp,p,t:(0,0,0,0),context_position=(0,0,0))
