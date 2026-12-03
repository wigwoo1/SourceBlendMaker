import math
import unittest
from unittest.mock import patch

from particle_axis_rotation import FUNCTION, EPSILON, settings, matrix, apply
from particle_chronological import Graph
from test_particle_chronological_startup import definition


def operator(**parameters):
    return {'function':FUNCTION,'parameters':parameters}


class AxisBufferTests(unittest.TestCase):
    def close_vector(self,actual,expected):
        for a,b in zip(actual,expected):self.assertAlmostEqual(a,b,places=5)

    def test_defaults_and_setup_normalization(self):
        config=settings({})
        self.assertEqual(config['rate'],180.)
        self.assertEqual(config['control_point'],0)
        self.assertFalse(config['local_space'])
        self.assertAlmostEqual(config['axis'][2],1./(1.+EPSILON),places=7)
        other=settings({'Rotation Axis':(0.,0.,10.)})
        self.close_vector(other['axis'],(0.,0.,1.))

    def test_pivot_and_both_position_buffers(self):
        rows=matrix(settings({'Rotation Rate':90.}),1.)
        current,previous=apply(rows,(12.,20.,30.),(11.,20.,30.),(10.,20.,30.),1.)
        self.close_vector(current,(10.,22.,30.))
        self.close_vector(previous,(10.,21.,30.))

    def test_strength_blends_positions_instead_of_angle(self):
        rows=matrix(settings({'Rotation Rate':90.}),1.)
        current,previous=apply(rows,(2.,0.,0.),(1.,0.,0.),(0.,0.,0.),.5)
        self.close_vector(current,(1.,1.,0.))
        self.close_vector(previous,(.5,.5,0.))
        self.assertLess(math.dist(current,(0.,0.,0.)),1.5)
        self.assertEqual(apply(rows,(2.,0.,0.),(1.,0.,0.),(0.,0.,0.),0.),((2.,0.,0.),(1.,0.,0.)))

    def test_zero_axis_retains_native_cosine_scaling(self):
        rows=matrix(settings({'Rotation Axis':(0.,0.,0.),'Rotation Rate':60.}),1.)
        current,previous=apply(rows,(2.,4.,6.),(4.,6.,8.),(0.,0.,0.),1.)
        self.close_vector(current,(1.,2.,3.))
        self.close_vector(previous,(2.,3.,4.))

    def test_negative_rate_and_local_axis(self):
        rows=matrix(settings({'Rotation Rate':-90.}),1.)
        self.close_vector(apply(rows,(1.,0.,0.),(1.,0.,0.),(0.,0.,0.),1.)[0],(0.,-1.,0.))
        config=settings({'Use Local Space':True,'Rotation Rate':90.})
        orientation=((0.,0.,1.),(0.,1.,0.),(-1.,0.,0.))
        rows=matrix(config,1.,orientation)
        self.close_vector(apply(rows,(0.,2.,0.),(0.,1.,0.),(0.,0.,0.),1.)[0],(0.,0.,2.))
        with self.assertRaisesRegex(ValueError,'orientation'):matrix(config,1.)

    def test_reject_invalid_parameters(self):
        for parameters in ({'Control Point':-1},{'Control Point':64},{'Control Point':True},
                           {'Rotation Rate':math.inf},{'Rotation Rate':True},
                           {'Rotation Axis':(0.,math.nan,1.)},{'Use Local Space':1}):
            with self.subTest(parameters=parameters),self.assertRaises(ValueError):settings(parameters)


SAMPLE={'offset':(2.,0.,0.),'velocity':(20.,0.,0.),'radius':1.,'alpha':1.,'rgb':(1.,1.,1.)}


@patch('particle_chronological.sample',side_effect=lambda *args,**kwargs:dict(SAMPLE))
class OrderedAxisTests(unittest.TestCase):
    def graph(self,operators,*,initial=1,emit=False,points=(0.,0.,0.)):
        d=definition(initial=initial,emit=emit)
        if emit:
            d['modules']['emitters']=[{'function':'emit_continuously','parameters':{'emission_rate':100.}}]
        d['modules']['operators']=operators
        return Graph({'definitions':[d]},points)

    def test_authored_order_with_movement_changes_force_direction(self,_):
        move={'function':'Movement Basic','parameters':{'gravity':(0.,60.,0.)}}
        rotate=operator(**{'Rotation Rate':6000.})
        before=self.graph([rotate,move]);after=self.graph([move,rotate])
        control=lambda t:((0.,0.,0.),None)
        before.advance_to(.015,control);after.advance_to(.015,control)
        a=before.collections[0].particles[0];b=after.collections[0].particles[0]
        self.assertAlmostEqual(a['current'][0],0.,places=5)
        self.assertAlmostEqual(a['current'][1],2.3135,places=5)
        self.assertAlmostEqual(b['current'][0],-.0135,places=5)
        self.assertAlmostEqual(b['current'][1],2.3,places=5)
        self.assertAlmostEqual(b['previous'][0],0.,places=5)
        self.assertAlmostEqual(b['previous'][1],2.,places=5)

    def test_newborn_uses_full_collection_step(self,_):
        graph=self.graph([operator(**{'Rotation Rate':6000.})],initial=0,emit=True)
        graph.advance_to(.015,lambda t:((0.,0.,0.),None))
        for p in graph.collections[0].particles:
            self.assertAlmostEqual(p['current'][0],0.,places=5)
            self.assertAlmostEqual(p['current'][1],2.,places=5)
        self.assertEqual(graph.collections[0].particles[-1]['creation'],graph.collections[0].clock.time)

    def test_repeated_axes_and_sampling_preserve_history(self,_):
        ops=[operator(**{'Rotation Rate':3000.}),operator(**{'Rotation Rate':3000.})]
        batch=self.graph(ops);sampled=self.graph(ops)
        control=lambda t:((0.,0.,0.),None)
        batch.advance_to(.045,control)
        for t in (.005,.015,.02,.03,.045):sampled.advance_to(t,control)
        self.assertEqual(batch.collections[0].particles,sampled.collections[0].particles)
        self.assertAlmostEqual(batch.collections[0].particles[0]['current'][1],-2.,places=5)

    def test_operator_strength_uses_collection_clock(self,_):
        graph=self.graph([operator(**{'Rotation Rate':6000.,'operator start fadeout':0.,'operator end fadeout':.03})])
        graph.advance_to(.015,lambda t:((0.,0.,0.),None))
        point=graph.collections[0].particles[0]['current']
        self.assertAlmostEqual(point[0],1.,places=5)
        self.assertAlmostEqual(point[1],1.,places=5)

    def test_local_nonzero_control_uses_its_own_orientation(self,mocked):
        mocked.side_effect=lambda *args,**kwargs:{**SAMPLE,'offset':(0.,2.,0.)}
        points={0:(0.,0.,0.),2:(0.,0.,0.)}
        graph=self.graph([operator(**{'Rotation Rate':6000.,'Control Point':2,'Use Local Space':True})],points=points)
        identity=((1.,0.,0.),(0.,1.,0.),(0.,0.,1.))
        orientation=((0.,0.,1.),(0.,1.,0.),(-1.,0.,0.))
        graph.advance_to(.015,lambda t:(points,{0:identity,2:orientation}))
        self.assertIn(2,graph.force_control_points)
        point=graph.collections[0].particles[0]['current']
        self.assertAlmostEqual(point[0],0.,places=5)
        self.assertAlmostEqual(point[1],0.,places=5)
        self.assertAlmostEqual(point[2],2.,places=5)

    def test_missing_control_and_uninvestigated_operator_still_rejected(self,_):
        with self.assertRaisesRegex(ValueError,'missing control point 1'):
            self.graph([operator(**{'Control Point':1})],points={0:(0.,0.,0.),2:(0.,0.,0.)})
        with self.assertRaises(ValueError):self.graph([operator(),{'function':'Movement Follow CP','parameters':{}}])


if __name__=='__main__':unittest.main()
