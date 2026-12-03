"""Ordered simulation for particle graphs that exchange live position buffers.

Operates in Source units on an established fixed host clock. Unimplemented
startup operators and native random streams remain outside this evaluator. Cached collision is a
development path requiring an explicitly supplied scene trace provider.
"""

from dataclasses import dataclass
from types import SimpleNamespace
import math
import random

from particle_alpha_decay import update as fade
from particle_axis_rotation import FUNCTION as AXIS_ROTATION, settings as axis_settings, matrix as axis_matrix, apply as rotate_buffers
from particle_child_cp import FUNCTION as COPY_CONTROL_POINTS
from particle_child_cp import settings as copy_settings, updates as control_updates
from particle_chronological_emission import Burst, Continuous, strength
from particle_color_order import evaluate as color_order
from particle_collision_cache import CollisionCaches
from particle_collision_settings import cached_settings
from particle_cp_positions import settings as position_settings
from particle_distribution import random_float_exp
from particle_distance_initializer import settings as distance_settings
from particle_initial import validate_count
from particle_lock_transform import TranslationStep
from particle_parent_buffer import Snapshot
from particle_parent_initializer import Initializer
from particle_pull_acceleration import acceleration as pull_acceleration
from particle_pull_settings import settings as pull_settings
from particle_radius_scale import sample as radius_scale
from particle_random import seed as particle_seed
from particle_random_fade import FUNCTIONS as RANDOM_FADES, RandomFade
from particle_random_force_history import history as force_history
from particle_scalar_oscillation import f32
from particle_spin import settings as spin_settings, tick as spin_tick
from particle_speed_limit import OPERATOR as SPEED_LIMIT, settings as speed_settings, position as limit_position
from particle_scalar_ramp import validate_supported as ramp_settings, step as ramp_step
from particle_sprite_state import linear_color, sample
from particle_twist_axis import acceleration as twist_acceleration, settings as twist_settings
from particle_vector_history import movement, settings as vector_settings, increment as vector_increment
from particle_velocity import validate as velocity_control_point
from particle_velocity_inherit import previous_position_delta


HOST_TICKS = 150
TICKS_PER_SECOND = 10000
HOST_INTERVAL = f32(HOST_TICKS * f32(1 / TICKS_PER_SECOND))
PULL_FORCE = 'Pull towards control point'
TWIST_FORCE = 'twist around axis'
PLACE_CONTROLS = 'Set Control Point Positions'
ROLL_SPIN = 'Rotation Spin Roll'
_INITIALIZERS = {
    'Alpha Random', 'Color Random', 'Lifetime Random', 'lifetime from sequence', 'Position From Parent Particles',
    'Position Modify Offset Random', 'Position Within Box Random', 'Position Within Sphere Random', 'Radius Random',
    'Remap Initial Scalar', 'Rotation Random', 'Rotation Speed Random', 'Rotation Yaw Flip Random',
    'Sequence Random', 'Sequence Two Random', 'Velocity Inherit from Control Point', 'Velocity Random',
    'Position Modify Warp Random', 'Remap Control Point to Vector', 'Trail Length Random',
    'Position on Model Random', 'Remap Initial Distance to Control Point to Scalar',
}
_OPERATORS = {
    'Movement Basic', 'Alpha Fade and Decay', 'Lifespan Decay', 'Color Fade', 'Radius Scale',
    'Rotation Basic', ROLL_SPIN, 'Movement Lock to Control Point', COPY_CONTROL_POINTS, PLACE_CONTROLS, *RANDOM_FADES,
    SPEED_LIMIT, AXIS_ROTATION,
    'Ramp Scalar Linear Simple', 'Oscillate Scalar',
    'Oscillate Vector',
}


def _enabled(definition, group):
    return tuple(module for module in definition['modules'].get(group, ())
                 if module['parameters'].get('operator enabled', True))


def _compact(particles, dead):
    tail = len(particles) - 1
    killed = set(dead)
    for index in dead:
        while tail in killed:
            tail -= 1
        if index > tail:
            break
        particles[index] = particles[tail]
        killed.remove(index)
        tail -= 1
    del particles[tail + 1:]


@dataclass
class Clock:
    time: float
    interval: float = 0.
    previous_interval: float = .05

    def advance(self, interval):
        ready = self.time >= 0.
        self.time = f32(self.time + interval)
        if not ready:
            self.previous_interval = interval
            return False
        if self.interval:
            self.previous_interval = self.interval
        self.interval = interval
        return True


class Collection:
    def __init__(self, descriptor, definition, *, allow_pull=False, allow_pull_lock=False, allow_collision=False,
                 model_birth=None, tint_query=None, allow_partial_lock=False):
        self.definition = definition
        self.identity = definition['instance_id']
        self.parent = definition['parent_instance_id']
        self.children = []
        self.parameters = params = definition['parameters']
        self.capacity = params.get('max_particles', 1000)
        emitters = _enabled(definition, 'emitters')
        self.maximum_step = float(params.get('maximum time step', .1))
        if (type(self.capacity) is not int or self.capacity < 0 or (not self.capacity and emitters)
                or not math.isfinite(self.maximum_step) or self.maximum_step < HOST_INTERVAL
                or any(params.get(key, 0) for key in ('maximum sim tick rate',
                       'minimum sim tick rate', 'minimum simulation time step'))
                or params.get('preserve particle order', False) or definition.get('end_cap_effect')):
            raise ValueError('Collection requires unsupported startup, step limits or ordering')
        # The installed allocation helper clamps max_particles to 5000 before
        # startup takes min(initial_particles, capacity). Emitters share it.
        self.capacity = min(self.capacity, 5000)
        self.initial_count = min(validate_count(params.get('initial_particles', 0)), self.capacity)
        self.started = False
        link = definition.get('child_link_parameters', {})
        delay = float(link.get('delay', 0))
        if delay < 0 or not math.isfinite(delay) or set(link) - {'delay'}:
            raise ValueError('Unsupported particle link settings')
        self.clock = Clock(-f32(delay))
        self.particles = []
        self.birth_count = 0
        self.previous_points = {}
        self.inherited_points = {}
        self.snapshot = None
        self.emitter = None
        # Empty/no-rate collections still participate in graph reporting and
        # child traversal, even when initializer/operator parsing is skipped.
        self.operators = []
        self.forces = []
        self.parent_initializer = None
        self.translation_lock = None
        self.attachment_fades = False
        self.random_fades = {}
        self.roll_spins = {}
        self.axis_rotations = {}
        self.vector_oscillations = {}
        self.sequence_lifetimes = None
        self.timed_color = None
        self.spatial_forces = []
        self.collision = None
        self.constraint_passes = 3
        self.collision_lifetime_writes = 0
        self.collision_cache = None
        self.collision_trace = None
        self.birth_control_points = set()
        self.warps = ()
        self.model_birth = model_birth
        self.tint_query = tint_query
        self.birth_control_point = 0
        self.trails = any(m['function'] == 'render_sprite_trail' for m in _enabled(definition, 'renderers'))
        placements = [m for m in _enabled(definition, 'operators') if m['function'] == PLACE_CONTROLS]
        if len(placements) > 1:
            raise ValueError('Repeated chronological control-point placement is unsupported')
        self.position_controls = position_settings(placements[0]['parameters'])['points'] if placements else ()
        if any(point['target'] == 0 for point in self.position_controls):
            raise ValueError('Chronological control-point placement cannot replace its own origin')
        if not emitters and not self.initial_count:
            return
        if len(emitters) > 1:
            raise ValueError('Expected a single chronological emitter')
        emitter = emitters[0] if emitters else {'function': None, 'parameters': {}}
        settings = emitter['parameters']
        if emitter['function'] == 'emit_continuously':
            if settings.get('emission scale control point', -1) != -1:
                raise ValueError('Continuous emission requires unsupported CP component scaling')
            self.emitter = Continuous(settings)
            if not self.emitter.rate:
                self.emitter = None
                if not self.initial_count:
                    return
            if self.emitter and self.emitter.scale and not self.emitter.use_parent:
                raise ValueError('Chronological emission only binds parent-count scaling')
        elif emitter['function'] == 'emit_instantaneously':
            self.emitter = Burst(settings, self.capacity)
        elif emitter['function'] is not None:
            raise ValueError('Unsupported chronological emitter ' + emitter['function'])
        strength(settings, 0.)

        initializers = _enabled(definition, 'initializers')
        self.initializers = {module['function']: module['parameters'] for module in initializers}
        unique_names = [m['function'] for m in initializers if m['function'] not in
                        ('Remap Initial Scalar', 'Position Modify Warp Random')]
        if len(unique_names) != len(set(unique_names)) or self.initializers.keys() - _INITIALIZERS:
            raise ValueError('Unsupported or repeated chronological initializer')
        distance_modules = [module for module in initializers
                            if module['function'] == 'Remap Initial Distance to Control Point to Scalar']
        if distance_modules:
            if len(distance_modules) != 1:
                raise ValueError('Repeated distance remaps are unsupported')
            distance = distance_settings(distance_modules[0]['parameters'])
            distance_index = initializers.index(distance_modules[0])
            if any(module['function'].startswith('Position ') for module in initializers[distance_index + 1:]):
                raise ValueError('Distance remap must follow all birth-position initializers')
            self.birth_control_points.add(distance['control_point'])
        if 'Position on Model Random' in self.initializers:
            if self.model_birth is None:
                raise ValueError('Chronological model placement requires an evaluated model binding')
            if any(name in self.initializers for name in ('Position From Parent Particles',
                   'Position Within Sphere Random', 'Position Within Box Random',
                   'Velocity Inherit from Control Point', 'Position Modify Warp Random')):
                raise ValueError('Combined model and other chronological birth positions are unverified')
        for module in initializers:
            config = module['parameters']
            timed = strength(config, 0.) != 1. or any(config.get(key, 0) for key in
                    ('operator start fadein', 'operator end fadein', 'operator start fadeout',
                     'operator end fadeout', 'operator fade oscillate'))
            if timed:
                if module['function'] != 'Color Random' or config.get('operator fade oscillate', 0):
                    raise ValueError('Timed chronological initializers are unsupported: ' + module['function'])
                self.timed_color = config
                remaining = [m for m in definition['modules']['initializers'] if m is not module]
                self.definition_without_timed_color = {
                    **definition, 'modules': {**definition['modules'], 'initializers': remaining},
                }
        parent = self.initializers.get('Position From Parent Particles')
        self.parent_initializer = Initializer(parent) if parent is not None else None
        self.warps = tuple(m for m in initializers if m['function'] == 'Position Modify Warp Random')
        if self.warps:
            from particle_warp import settings as warp_settings
            if self.parent_initializer or 'Velocity Inherit from Control Point' in self.initializers:
                raise ValueError('Chronological warp with inherited position buffers is unverified')
            first = next(i for i, m in enumerate(initializers) if m['function'] == 'Position Modify Warp Random')
            if any(m['function'] in ('Position Within Sphere Random', 'Position Within Box Random',
                   'Position Modify Offset Random', 'Velocity Random') for m in initializers[first+1:]):
                raise ValueError('Chronological warp requires preceding position and velocity initializers')
            for module in self.warps:
                if warp_settings(module['parameters'])['control_point'] != 0:
                    raise ValueError('Chronological warp currently requires control-point zero rotation')
        from particle_cp_vector_color import settings as cp_color_settings
        for module in initializers:
            if module['function'] == 'Remap Control Point to Vector':
                self.birth_control_points.add(cp_color_settings(module['parameters'])['control_point'])
            if module['function'] == 'Color Random' and module['parameters'].get('tint_perc', 0):
                from particle_tint_color import validate as validate_tint
                validate_tint(module['parameters'])
                if self.tint_query is None:
                    raise ValueError('Chronological map-light tint requires a lighting provider')
                self.birth_control_points.add(int(module['parameters'].get('tint control point', 0)))
        if self.parent_initializer and self.parent is None:
            raise ValueError('Parent-position initializer has no parent collection')
        self.velocity = self.initializers.get('Velocity Inherit from Control Point')
        if self.velocity and (self.parent_initializer or self.velocity.get('control point number', 0) != 0
                              or any(not key.startswith('operator ') and key not in
                                     ('functionName', 'control point number', 'velocity scale')
                                     for key in self.velocity)):
            raise ValueError('Unsupported combination of position and CP velocity initializers')
        random_velocity = self.initializers.get('Velocity Random')
        if random_velocity is not None and velocity_control_point(random_velocity) != 0:
            raise ValueError('Chronological random velocity requires control point zero')
        sphere = self.initializers.get('Position Within Sphere Random', {})
        sphere_control = sphere.get('Starting Control Point', sphere.get('control_point_number', 0))
        if (isinstance(sphere_control, bool) or sphere_control not in range(64)
                or sphere.get('randomly distribute to highest supplied Control Point', False)):
            raise ValueError('Chronological sphere birth requires one valid control point')
        self.birth_control_point = int(sphere_control)
        if sphere_control:
            if (sphere.get('bias in local system', False) or sphere.get('create in model', 0)
                    or any(any(sphere.get(key, (0., 0., 0.))) for key in (
                               'speed_in_local_coordinate_system_min', 'speed_in_local_coordinate_system_max'))
                    or 'Position Within Box Random' in self.initializers):
                raise ValueError('Nonzero-CP sphere birth requires world-space direction and no mixed box placement')
            self.birth_control_points.add(int(sphere_control))
        box = self.initializers.get('Position Within Box Random', {})
        if box and 'Position Within Sphere Random' in self.initializers:
            raise ValueError('Mixed sphere and box birth positions are unsupported')
        if box.get('use local space', False):
            raise ValueError('Local-space box births require verified control transform interpolation')
        box_control = box.get('control point number', box.get('control_point_number', 0))
        if (isinstance(box_control, bool) or not isinstance(box_control, int)
                or box_control not in range(64)):
            raise ValueError('Chronological box birth requires one valid control point')
        if box_control:
            if self.parent_initializer:
                raise ValueError('Nonzero-CP box and parent birth buffers require ordered initializer dispatch')
            self.birth_control_point = box_control
            self.birth_control_points.add(box_control)
        offset = self.initializers.get('Position Modify Offset Random', {})
        if offset.get('offset in local space 0/1', False) and offset.get('control_point_number', 0) != 0:
            raise ValueError('Chronological local offset requires control point zero')
        self.operators = _enabled(definition, 'operators')
        self.forces = _enabled(definition, 'forces')
        constraints = _enabled(definition, 'constraints')
        if constraints:
            if (not allow_collision or len(constraints) != 1
                    or constraints[0]['function'] != 'Collision via traces'):
                raise ValueError('Unsupported chronological collision constraints')
            self.collision = cached_settings(constraints[0]['parameters'])
            if sum(m['function'] == 'Movement Basic' for m in self.operators) != 1:
                raise ValueError('Cached collision requires one Movement Basic operator')
            movement_parameters = next(m['parameters'] for m in self.operators if m['function'] == 'Movement Basic')
            passes = movement_parameters.get('max constraint passes', 3)
            if isinstance(passes, bool) or not isinstance(passes, int) or not -(2**31) <= passes < 2**31:
                raise ValueError('Expected signed integer max constraint passes')
            self.constraint_passes = passes
            if self.collision['kill particle on collision'] and any(
                    m['function'] in RANDOM_FADES for m in self.operators):
                raise ValueError('Cached killing with random alpha fades needs zero-lifetime fade validation')
        if (
                any(module['function'] not in ('random force', PULL_FORCE, TWIST_FORCE) for module in self.forces) or
                any(module['function'] not in _OPERATORS for module in self.operators)):
            raise ValueError('Unsupported chronological operator, force or constraint')
        self.has_random_force = any(module['function'] == 'random force' for module in self.forces)
        spatial = [m for m in self.forces if m['function'] != 'random force']
        self.control_writes = None
        writers = [m for m in self.operators if m['function'] == COPY_CONTROL_POINTS]
        if len(writers) > 1:
            raise ValueError('Repeated child control-point writers are unsupported')
        if writers:
            self.control_writes = copy_settings(writers[0]['parameters'])
        locks = [m for m in self.operators if m['function'] == 'Movement Lock to Control Point']
        if len(locks) > 1:
            raise ValueError('Repeated chronological translation locks are unsupported')
        if locks:
            lock_parameters = locks[0]['parameters']
            self.attachment_fades = any(lock_parameters.get(k, 1.) != 1. for k in (
                'start_fadeout_min', 'start_fadeout_max', 'end_fadeout_min', 'end_fadeout_max'))
            if self.attachment_fades and allow_partial_lock:
                from particle_attachment_step import FadingTranslationStep
                self.translation_lock = FadingTranslationStep(lock_parameters,
                    str(particle_seed(descriptor, definition))+':attachment-fade', self.maximum_step)
            else:
                self.translation_lock = TranslationStep(lock_parameters)
        if spatial:
            if not any(m['function'] == 'Movement Basic' for m in self.operators):
                raise ValueError('Linked spatial forces require Movement Basic')
            for module in spatial:
                name, parameters = module['function'], module['parameters']
                if name == PULL_FORCE:
                    if not allow_pull:
                        raise ValueError('Linked pull requires the experimental pull option')
                    config = pull_settings(parameters, allow_strength_fades=True)
                    if config['prototype_unsupported_features']:
                        raise ValueError('; '.join(config['prototype_unsupported_features']))
                else:
                    config = twist_settings(parameters)
                self.spatial_forces.append((name, config))
            if locks and not allow_pull_lock:
                raise ValueError('Linked pull or twist with a translation lock requires the experimental lock option')
        for module in self.operators + self.forces:
            config = module['parameters']
            at_start = strength(config, 0.)
            # Only rotation blends by strength. Fade, color and radius in the
            # supported graph have unconditional dispatch.
            if module['function'] not in ('Rotation Basic', ROLL_SPIN, AXIS_ROTATION, 'Oscillate Vector', PULL_FORCE, 'random force', SPEED_LIMIT) and (at_start != 1. or any(
                    config.get(key, 0) for key in ('operator start fadein', 'operator start fadeout',
                                                   'operator end fadeout'))):
                raise ValueError('Unsupported chronological operator strength')
        self.speed_limits = {index: speed_settings(module['parameters'])
                             for index, module in enumerate(self.operators) if module['function'] == SPEED_LIMIT}
        self.simple_ramps = {index: ramp_settings(module['parameters'], simple=True)
                             for index, module in enumerate(self.operators)
                             if module['function'] == 'Ramp Scalar Linear Simple'}
        self.roll_spins = {index: spin_settings(module['parameters'])
                           for index, module in enumerate(self.operators) if module['function'] == ROLL_SPIN}
        self.axis_rotations = {index: axis_settings(module['parameters'])
                               for index, module in enumerate(self.operators) if module['function'] == AXIS_ROTATION}
        self.vector_oscillations = {index: vector_settings(module['parameters'])
                                   for index, module in enumerate(self.operators)
                                   if module['function'] == 'Oscillate Vector'}
        self.operator_source_indices = [index for index, module in enumerate(definition['modules']['operators'])
                                        if module['parameters'].get('operator enabled', True)]
        seed = particle_seed(descriptor, definition)
        self.rng = random.Random(seed)
        self.random_fades = {index: (RandomFade(module['function'], module['parameters']),
                                     random.Random(f'{seed}:random-alpha:{index}'))
                             for index, module in enumerate(self.operators)
                             if module['function'] in RANDOM_FADES}

    def _initialize(self, times, parent, points, rotation):
        clock = self.clock
        tint_samples = {}
        def tint_query(parameters):
            # Color Random samples its collection lighting before processing
            # the birth batch. A zero movement threshold must not turn that
            # into a separate scene query for every particle in the batch.
            key = id(parameters)
            if key not in tint_samples:
                tint_samples[key] = self.tint_query(self.definition, parameters, points, clock.time)
            return tint_samples[key]
        # The installed initializer dispatcher checks a gate for the emission
        # batch and does not forward its strength to the color writer.
        definition = self.definition
        if self.timed_color is not None and strength(self.timed_color, clock.time) <= 0.:
            definition = self.definition_without_timed_color
        derivative = (0., 0., 0.)
        if self.velocity:
            derivative = previous_position_delta(
                points[0], self.previous_points[0], clock.interval, clock.previous_interval,
                0., self.maximum_step, 0., self.velocity.get('velocity scale', 1.))
        for creation in times:
            if self.model_birth:
                current, previous = self.model_birth(creation, self.rng)
            elif self.parent_initializer:
                initializer = self.parent_initializer
                draw = self.rng.random() if initializer.random else None
                pair = initializer.initialize(parent.snapshot, creation, clock.interval, draw,
                                              child_time=clock.time)
                if pair is None:
                    continue
                current, previous = pair
            else:
                current = previous = points[self.birth_control_point]
            radius = float(self.parameters.get('radius', 5))
            lifetime = float(self.parameters.get('lifetime', 1.))
            for name, config in self.initializers.items():
                if name not in ('Radius Random', 'Lifetime Random'):
                    continue
                field = name.split()[0].lower()
                default = 1. if field == 'radius' else 0.
                low, high = config.get(field + '_min', default), config.get(field + '_max', default)
                value = low if low == high else random_float_exp(
                    self.rng, low, high, config.get(field + '_random_exponent', 1.))
                if field == 'radius':
                    radius = value
                else:
                    lifetime = value
            state = sample(definition, self.rng, 1., rotation, creation_time=creation,
                           radius=radius, lifetime=lifetime, particle_id=self.birth_count,
                           birth_position=current,
                           cp_vector_query=lambda index: points[index],
                           tint_query=tint_query if self.tint_query is not None else None)
            lifetime = state.get('lifetime', lifetime)
            if self.sequence_lifetimes is not None:
                lifetime = self.sequence_lifetimes[state['sequence']]
            if not math.isfinite(lifetime) or lifetime <= 0:
                raise ValueError('Chronological particles require a positive lifetime')
            position = tuple(f32(x + offset) for x, offset in zip(current, state['offset']))
            if self.warps:
                from particle_warp import apply_birth
                position, state['offset'], state['velocity'] = apply_birth(
                    position, state['offset'], state['velocity'], self.warps, creation,
                    lambda index: (points[index], rotation), self.rng)
                position = tuple(map(f32, position))
            base_previous = position if not (self.parent_initializer or self.model_birth) else tuple(
                x + offset for x, offset in zip(previous, state['offset']))
            # Additive birth velocity shifts the existing previous buffer,
            # including displacement copied by the first-pass parent initializer.
            preceding = tuple(f32(f32(x - f32(v * clock.previous_interval)) + delta)
                              for x, v, delta in zip(base_previous, state['velocity'], derivative))
            state.update(current=position, previous=preceding, creation=creation, lifetime=lifetime,
                         identity=self.birth_count, initial_radius=state['radius'],
                         initial_alpha=state['alpha'], initial_rgb=state['rgb'])
            if self.trails:
                from particle_position_history import Positions
                state['position_history'] = Positions(creation, position)
            if self.has_random_force:
                state['force'] = force_history(self.forces, state['force_seed'])
            if self.random_fades:
                state['fade_durations'] = {index: fade.sample(rng)
                                           for index, (fade, rng) in self.random_fades.items()}
            self.birth_count += 1
            self.particles.append(state)

    def _operate(self, operator_index, module, amount, points, orientations=None):
        clock = self.clock
        name, config = module['function'], module['parameters']
        dead = []
        active_forces = []
        if name == AXIS_ROTATION:
            axis = self.axis_rotations[operator_index]
            control = min(axis['control_point'], max(points))
            orientation = (orientations or {}).get(control)
            rows = axis_matrix(axis, clock.interval, orientation)
            pivot = points[control]
        if name == 'Movement Basic':
            for force, settings in self.spatial_forces:
                fades = settings.get('strength_fades')
                force_strength = strength(fades, clock.time) if fades else 1.
                if force_strength > 0.:
                    active_forces.append((force, settings, force_strength))
        for index, particle in enumerate(self.particles):
            age = clock.time - particle['creation']
            lifetime = particle['lifetime']
            if name == 'Movement Basic':
                gravity = config.get('gravity', (0., 0., 0.))
                if self.has_random_force:
                    gravity = tuple(a + b for a, b in zip(gravity, particle['force'](age, clock.time)))
                for force, force_settings, force_strength in active_forces:
                    target = points[force_settings['control_point']]
                    if force == PULL_FORCE:
                        acceleration = pull_acceleration(particle['current'], target,
                            force_settings['amount'], force_settings['power'],
                            force_settings['component_scale'], strength=force_strength)
                    else:
                        acceleration = twist_acceleration(force_settings, particle['current'], target)
                    gravity = tuple(f32(a + b) for a, b in zip(gravity, acceleration))
                particle['current'], particle['previous'] = movement(
                    particle['current'], particle['previous'], gravity,
                    clock.interval, clock.previous_interval, config.get('drag', 0.))
            elif name == 'Alpha Fade and Decay':
                particle['alpha'], expired = fade(
                    config, age, lifetime, particle['alpha'], particle['initial_alpha'])
                if expired:
                    dead.append(index)
            elif name == SPEED_LIMIT:
                limit = self.speed_limits[operator_index]
                speed = limit['maximum_velocity']
                if limit['control_point'] >= 0:
                    control = min(limit['control_point'], max(points))
                    speed = points[control][limit['component']]
                particle['current'] = limit_position(particle['current'], particle['previous'], speed, clock.interval)
            elif name == 'Ramp Scalar Linear Simple':
                ramp = self.simple_ramps[operator_index]
                field = {3: 'radius', 4: 'angle', 7: 'alpha', 10: 'trail_duration', 12: 'yaw'}[ramp['field']]
                particle[field] = ramp_step(ramp, particle[field], age, lifetime, clock.interval, amount)
            elif name == 'Lifespan Decay':
                if f32(lifetime) <= f32(age):
                    dead.append(index)
            elif name in RANDOM_FADES:
                random_fade = self.random_fades[operator_index][0]
                particle['alpha'] = random_fade.opacity(
                    particle['fade_durations'][operator_index], age, lifetime,
                    particle['alpha'], particle['initial_alpha'])
            elif name == 'Color Fade':
                # Installed color/radius writers mask on lifetime > 0 before
                # computing normalized age. Collision may have cleared it.
                if lifetime > 0:
                    particle['rgb'] = color_order([module], particle['initial_rgb'], age / lifetime,
                                                  linear_color, None)
            elif name == 'Radius Scale':
                if lifetime > 0:
                    particle['radius'] = radius_scale(config, age / lifetime,
                                                     particle['initial_radius'], particle['radius'])
            elif name == 'Oscillate Scalar' and lifetime > 0:
                source_index = self.operator_source_indices[operator_index]
                oscillator = particle.get('scalar_oscillations', {}).get(source_index, config)
                from particle_scalar_oscillation import increment
                change = increment(oscillator, age, lifetime, f32(clock.interval * amount))
                field = oscillator.get('oscillation field', 7)
                if field == 3:
                    particle['radius'] = f32(particle['radius'] + change)
                elif field == 4:
                    particle['angle'] = f32(particle['angle'] + change)
                elif field == 7:
                    particle['alpha'] = min(1., max(0., f32(particle['alpha'] + change)))
            elif name == 'Rotation Basic':
                interval = min(age, clock.interval)
                rate = math.radians(particle['rotation_speed'])
                particle['angle'] = f32(particle['angle'] + f32(f32(interval * amount) * rate))
            elif name == ROLL_SPIN:
                particle['angle'] = spin_tick(self.roll_spins[operator_index], particle['angle'],
                                              age, lifetime, clock.interval, amount)
            elif name == AXIS_ROTATION:
                particle['current'], particle['previous'] = rotate_buffers(
                    rows, particle['current'], particle['previous'], pivot, amount)
            elif name == 'Oscillate Vector' and lifetime > 0:
                config = particle['vector_oscillations'][self.operator_source_indices[operator_index]]
                change = vector_increment(config, age, lifetime, f32(clock.interval * amount))
                if config['oscillation field'] == 0:
                    fields = ('current', 'previous') if config['offset instead of accelerate position'] else ('current',)
                    for field in fields:
                        particle[field] = tuple(f32(x + dx) for x, dx in zip(particle[field], change))
                else:
                    particle['rgb'] = tuple(min(1., max(0., f32(x + dx)))
                                            for x, dx in zip(particle['rgb'], change))
        if dead:
            _compact(self.particles, dead)
        if name == 'Movement Basic' and self.collision and self.particles:
            config = self.collision
            # Native slot28 classifies nonzero bounce/slide for the final pass.
            # A single zero-response constraint is marked complete after its
            # first iterative call. Only other constraints can invalidate it.
            final_pass = config['amount of bounce'] or config['amount of slide']
            if (final_pass or self.constraint_passes > 0) and strength(config, clock.time) > 0.:
                self.collision_cache.update(clock.time, points, self.collision_trace,
                    offset=config['control point offset for fast collisions'],
                    tolerance=config['control point movement distance tolerance'])
                if config['kill particle on collision']:
                    self.collision_lifetime_writes += len(self.collision_cache.mark_deaths(
                        self.particles, config['radius scale']))
                else:
                    for particle in self.particles:
                        particle['current'], particle['previous'] = self.collision_cache.resolve(
                            particle['current'], particle['previous'], particle['radius'] * config['radius scale'],
                            bounce=config['amount of bounce'], slide=config['amount of slide'])

    def _publish(self, writes):
        for child in self.children:
            child.inherited_points.update(writes)
            child._publish(writes)

    def _position_controls(self, points, rotation):
        from mathutils import Vector

        origin = points[0]
        writes = {
            point['target']: tuple(f32(a + b) for a, b in zip(origin, rotation @ Vector(point['location'])))
            for point in self.position_controls
        }
        points.update(writes)
        self._publish(writes)

    def startup(self, external_points, rotation, parent=None):
        """Initialize the separate startup batch before advancing its clock."""
        if self.started or self.clock.time < 0.:
            return
        points = external_points | self.inherited_points
        if self.initial_count:
            # This is the supported pre-emission operator. The generic Source
            # startup dispatcher still has additional unimplemented operators.
            if self.position_controls:
                self._position_controls(points, rotation)
            self._initialize([self.clock.time] * self.initial_count, parent, points, rotation)
        self.started = True

    def step(self, interval, external_points, rotation, parent=None, orientations=None):
        if orientations is None:
            orientations = {0: rotation}
        self.startup(external_points, rotation, parent)
        points = external_points | self.inherited_points
        if self.clock.advance(interval):
            # The installed operator's pre-emission dispatch flag is set.
            if self.position_controls:
                self._position_controls(points, rotation)
            if self.emitter:
                times = self.emitter.step(self.clock, self.capacity - len(self.particles),
                                          max(points), len(parent.particles) if parent else None)
                if times:
                    self._initialize(times, parent, points, rotation)
            if self.emitter or self.initial_count:
                for operator_index, module in enumerate(self.operators):
                    if not self.particles:
                        break
                    if module['function'] == PLACE_CONTROLS:
                        continue
                    amount = strength(module['parameters'], self.clock.time)
                    if amount <= 0:
                        continue
                    if module['function'] == COPY_CONTROL_POINTS:
                        positions = tuple(p['current'] for p in self.particles)
                        self._publish(control_updates(self.control_writes, SimpleNamespace(current=positions)))
                    elif module['function'] == 'Movement Lock to Control Point':
                        self.translation_lock.apply(self.particles, points[self.translation_lock.control_point],
                                                    self.clock.time, self.clock.interval)
                    else:
                        self._operate(operator_index, module, amount, points, orientations)
            if self.trails:
                for particle in self.particles:
                    particle['position_history'].append(self.clock.time, particle['current'])
            if any(child.parent_initializer for child in self.children):
                self.snapshot = Snapshot.capture(self.identity, self.clock.time,
                    (p['identity'] for p in self.particles), (p['current'] for p in self.particles),
                    (p['previous'] for p in self.particles))
            for child in self.children:
                child.step(interval, external_points, rotation, self, orientations)
        self.previous_points = points


class Graph:
    """One chronological state per descriptor instance, including empty parents."""

    def __init__(self, descriptor, origin, *, allow_pull=False, allow_pull_lock=False, collision_trace=None,
                 model_births=None, tint_query=None, allow_partial_lock=False):
        from particle_names import normalize
        descriptor = {**descriptor, 'definitions': [normalize(d) for d in descriptor['definitions']]}
        self.collections = {}
        self.roots = []
        self.host_tick = 0
        points = self._points(origin)
        self.force_control_points = set()
        self.lock_control_points = set()
        for definition in descriptor['definitions']:
            collection = Collection(descriptor, definition, allow_pull=allow_pull, allow_pull_lock=allow_pull_lock,
                                    allow_collision=collision_trace is not None,
                                    model_birth=(model_births or {}).get(definition['instance_id']),
                                    tint_query=tint_query, allow_partial_lock=allow_partial_lock)
            if collection.identity in self.collections:
                raise ValueError('Repeated chronological collection identity')
            collection.previous_points = points
            self.collections[collection.identity] = collection
        self.collision_caches = CollisionCaches(descriptor['definitions'])
        for collection in self.collections.values():
            if collection.collision:
                collection.collision_cache = self.collision_caches.for_mode(collection.identity,
                                                                          collection.collision['collision mode'])
                collection.collision_trace = (collision_trace.for_settings(collection.collision)
                    if hasattr(collision_trace, 'for_settings') else collision_trace)
            for config in getattr(collection, 'speed_limits', {}).values():
                if config['control_point'] >= 0:
                    index = min(config['control_point'], max(points))
                    if index not in points:
                        raise ValueError('Speed limit requires a missing chronological control point')
                    self.force_control_points.add(index)
            placed = {point['target'] for point in collection.position_controls}
            if collection.parent is None:
                self.roots.append(collection)
            seen = {collection.identity}
            parent = collection.parent
            while parent is not None:
                if parent in seen or parent not in self.collections:
                    raise ValueError('Cyclic or incomplete particle collection graph')
                seen.add(parent)
                ancestor = self.collections[parent]
                placed.update(point['target'] for point in ancestor.position_controls)
                parent = ancestor.parent
            for config in collection.axis_rotations.values():
                index = min(config['control_point'], max(set(points) | placed))
                if config['local_space'] and index in placed:
                    raise ValueError('Local axis rotation on a placed control point requires verified orientation inheritance')
                if index not in placed:
                    if index not in points:
                        raise ValueError(f'Axis rotation requires missing control point {index}')
                    self.force_control_points.add(index)
            for index in collection.birth_control_points:
                if index not in placed:
                    if index not in points:
                        raise ValueError(f'Birth initializer requires missing control point {index}')
                    self.force_control_points.add(index)
            for force, config in collection.spatial_forces:
                index = config['control_point']
                if index not in placed:
                    if index not in points:
                        raise ValueError(f'{force} requires missing control point {index}')
                    self.force_control_points.add(index)
            if collection.translation_lock:
                index = collection.translation_lock.control_point
                if index not in placed:
                    if index not in points:
                        raise ValueError(f'Translation lock requires missing control point {index}')
                    self.lock_control_points.add(index)
            if collection.parent is not None:
                self.collections[collection.parent].children.append(collection)

    @staticmethod
    def _points(origin):
        values = origin if isinstance(origin, dict) else {0: origin}
        if 0 not in values:
            raise ValueError('Linked particles require a control point zero')
        points = {index: tuple(map(f32, position)) for index, position in values.items()}
        if any(len(point) != 3 or not all(map(math.isfinite, point)) for point in points.values()):
            raise ValueError('Expected a finite chronological control point')
        return points

    def advance_to(self, seconds, control):
        """Hold the latest complete host step at an arbitrary output time."""
        if not math.isfinite(seconds) or seconds < self.host_tick / TICKS_PER_SECOND:
            raise ValueError('Chronological simulation requires forward time')
        if not self.host_tick and any(c.initial_count and not c.started for c in self.roots):
            origin, rotation = control(0.)
            if isinstance(rotation, dict):
                rotation = rotation[0]
            points = self._points(origin)
            for collection in self.roots:
                collection.startup(points, rotation)
        target = math.floor(seconds * TICKS_PER_SECOND + 1e-8)
        while self.host_tick + HOST_TICKS <= target:
            self.host_tick += HOST_TICKS
            origin, rotation = control(self.host_tick / TICKS_PER_SECOND)
            orientations = rotation if isinstance(rotation, dict) else {0: rotation}
            rotation = orientations[0]
            points = self._points(origin)
            for collection in self.roots:
                collection.step(HOST_INTERVAL, points, rotation, orientations=orientations)

    def finished(self):
        return all(not (c.initial_count and not c.started) and not c.particles
                   and (c.emitter is None or c.emitter.finished(c.clock))
                   for c in self.collections.values())
