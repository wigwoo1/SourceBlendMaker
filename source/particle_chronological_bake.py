"""Bake linked collections through the converter's regular sprite mesh format."""

import json
import math

from particle_child_cp import FUNCTION as COPY_CONTROL_POINTS
from particle_chronological import Graph, PULL_FORCE, ROLL_SPIN, TWIST_FORCE, TICKS_PER_SECOND
from particle_axis_rotation import FUNCTION as AXIS_ROTATION
from particle_dual_sequence import sample as sample_dual
from particle_dual_sequence_material import UV_NAMES
from particle_emitter_fade import KEYS as FADE_KEYS
from particle_frame_mesh import create
from particle_orientation import upright_corners, world_corners
from particle_random_force_history import describe_strength
from particle_sheet import coordinates
from particle_spritecard_geometry import corners
from particle_sprite_state import sprite_uvs


_LIMITATIONS = (
    'Collection clocks use uninterrupted 15 ms steps, with the latest state held at output frames.',
    'Only validated control-point startup operators are supported; Source random streams, random-force correlation and image parity are unverified.',
)


def _active(definition, group):
    return [m for m in definition['modules'].get(group, ()) if m['parameters'].get('operator enabled', True)]


def applicable(descriptor, segments, *, allow_pull=False, collision_trace=None, model_factory=None):
    if ((descriptor.get('control_models') and model_factory is None) or not segments or any(not s.emitting or not s.simulating
            or s.speed_start != 1. or s.speed_end != 1. for s in segments)):
        return False
    definitions = descriptor['definitions']
    if any(m['function'] == AXIS_ROTATION for d in definitions for m in _active(d, 'operators')):
        # Axis rotation changes both position buffers at its authored stage.
        # The ordinary per-birth displacement path cannot represent this.
        return True
    if collision_trace is not None and any(m['function'] == 'Collision via traces'
            and m['parameters'].get('collision mode', 0) in (1, 2)
            for d in definitions for m in _active(d, 'constraints')):
        return True
    if allow_pull and len(definitions) > 1 and any(
            module['function'] == PULL_FORCE for definition in definitions
            for module in _active(definition, 'forces')):
        return True
    initializers = {m['function'] for definition in definitions for m in _active(definition, 'initializers')}
    if 'Velocity Inherit from Control Point' in initializers:
        # Control history is required even when the effect is a standalone collection.
        return True
    return ('Position From Parent Particles' in initializers
            and any(m['function'] == COPY_CONTROL_POINTS for d in definitions for m in _active(d, 'operators')))


def _plan_for_collection(collection, material, sheet, plan):
    definition = collection.definition
    modules = {group: _active(definition, group) for group in definition['modules']}
    operators = []
    for module in modules['operators']:
        name = module['function']
        if name in (COPY_CONTROL_POINTS, AXIS_ROTATION, 'Oscillate Vector'):
            # Graph validated and executes these operators. The legacy planner
            # is used only for remaining attributes, renderer and material.
            continue
        if name == 'Movement Lock to Control Point' and collection.attachment_fades:
            # The optional chronological lock owns these ordered buffer writes.
            continue
        if name in ('Rotation Basic', ROLL_SPIN):
            module = {**module, 'parameters': {key: value for key, value in module['parameters'].items()
                                               if not key.startswith('operator ')}}
        operators.append(module)
    modules['operators'] = operators
    if collection.collision:
        # Graph validated the one supported constraint and owns its response.
        modules['constraints'] = []
    modules['initializers'] = [m for m in modules['initializers'] if m['function'] not in
                               ('Position From Parent Particles', 'Velocity Inherit from Control Point',
                                'Remap Initial Distance to Control Point to Scalar') and not
                               (m['function'] == 'Remap Initial Scalar' and
                                int(m['parameters'].get('output field', 3)) == 1)]
    if collection.model_birth:
        modules['initializers'] = [m for m in modules['initializers'] if m['function'] != 'Position on Model Random']
        modules['initializers'].append({'function': 'Position Within Sphere Random', 'parameters': {}})
    for index, module in enumerate(modules['initializers']):
        params = module['parameters']
        if (module['function'] == 'Lifetime Random' and params.get('lifetime_random_exponent') == 0
                and 'lifetime_min' in params and params['lifetime_min'] == params.get('lifetime_max')):
            # A fixed lifetime bypasses random sampling, so the exponent has no effect.
            modules['initializers'][index] = {**module, 'parameters': {**params, 'lifetime_random_exponent': 1.}}
    if collection.parent_initializer:
        # The ordinary planner validates attributes/materials against a position
        # initializer. The chronological solver supplies the real parent position.
        modules['initializers'].append({'function': 'Position Within Sphere Random', 'parameters': {}})
    if not modules['renderers']:
        modules['renderers'] = [{'function': 'render_animated_sprites', 'parameters': {}}]
    # The ordered simulator owns parent counts and the Source strength shortcut.
    modules['emitters'] = [{**m, 'parameters': {**m['parameters'],
        'scale emission to used control points': 0, 'use parent particles for emission scaling': False}}
        for m in modules['emitters']]
    modules['forces'] = [{**m, 'parameters': {**m['parameters'], 'operator fade oscillate': 0}}
                         for m in modules['forces'] if m['function'] != PULL_FORCE]
    return plan({**definition, 'modules': modules}, sheet, material=material,
                allow_tint=collection.tint_query is not None)


def _prepare(graph, materials, plan, *, allow_spline=False):
    passes = {}
    records = {}
    for part in graph.collections.values():
        definition = part.definition
        path = definition['parameters'].get('material', '').replace('\\', '/')
        record = {'effect': definition['name'], 'instance_id': part.identity,
                  'parent_instance_id': part.parent, 'material_path': path,
                  'rendered': True, 'approximate': True, 'chronological_collections': True,
                  'limitations': list(_LIMITATIONS), 'frame_meshes': 0, 'total_quads': 0}
        records[part.identity] = record
        if part.vector_oscillations:
            record['chronological_vector_oscillations'] = len(part.vector_oscillations)
            record['limitations'].append('Vector oscillation runs in authored order with motion and locks on the collection clock; converter birth random samples and scalar wave rounding do not reproduce Source SIMD/RNG identity.')
        if part.model_birth:
            record['chronological_model_births'] = True
            record['sfm_model_query_ignored_settings'] = part.model_birth.ignored_settings
            record['limitations'].append('Model positions use the evaluated collection-step pose and existing hitbox selection; Source birth-batch pose interpolation, RNG and visual parity remain approximate.')
        if part.translation_lock:
            record['chronological_translation_lock'] = True
            record['chronological_translation_lock_control_point'] = part.translation_lock.control_point
            if part.attachment_fades:
                record['chronological_attachment_fade'] = {'sampling': 'per_collection_step',
                    'random_stream': 'approximate_converter', 'draw_block_width': 4}
                record['limitations'].append('Experimental fading translation locks sample fresh thresholds each collection step; exact Source random context identity and SIMD reciprocal rounding remain unverified. Rotation and distance fades remain unsupported.')
            else:
                record['limitations'].append('Full translation lock follows its control point at each collection step; rotation remains unsupported on this path.')
        if part.random_fades:
            record['chronological_random_alpha_fades'] = [
                part.operators[index]['function'] for index in part.random_fades]
            from particle_random_fade import describe_outgoing
            outgoing_fades = describe_outgoing(part.operators)
            if outgoing_fades:
                record['random_alpha_fade_out'] = outgoing_fades
        if part.roll_spins:
            record['chronological_roll_spin'] = True
        if part.axis_rotations:
            record['chronological_axis_rotations'] = list(part.axis_rotations.values())
            record['limitations'].append('Axis rotation updates current and previous positions in authored order; native trig-library rounding and exact Source image parity remain unverified.')
        rotation_fades = []
        for module in part.operators:
            if module['function'] != 'Rotation Basic':
                continue
            parameters = module['parameters']
            fades = tuple(parameters.get(k, 0.) for k in FADE_KEYS)
            period = parameters.get('operator fade oscillate', 0.)
            rotation_fades.append((*fades, period) if period else fades)
        if any(any(fades) for fades in rotation_fades):
            record['rotation_basic_strength_fades'] = rotation_fades
        force_timing = describe_strength(part.forces)
        if force_timing:
            record['random_force_strength'] = force_timing
        if part.timed_color is not None:
            record['chronological_birth_color_gate'] = True
        pulls = [{key: config[key] for key in ('control_point', 'amount', 'power', 'component_scale', 'strength_fades')
                  if key in config}
                 for name, config in part.spatial_forces if name == PULL_FORCE]
        if pulls:
            if len(pulls) == 1:
                record['chronological_pull'] = pulls[0]
            else:
                record['chronological_pull_forces'] = pulls
            record['limitations'].append('Nonlocal pulls and repulsions accumulate at each movement step using the live particle position and each control point.')
        twists = [config for name, config in part.spatial_forces if name == TWIST_FORCE]
        if twists:
            record['chronological_twist_forces'] = twists
            record['limitations'].append('World-axis twist uses the current position relative to its control point at each movement step.')
        if part.position_controls:
            record['chronological_control_point_placements'] = part.position_controls
        if part.initial_count:
            record['chronological_startup_particles'] = part.initial_count
            record['limitations'].append('Startup particles are initialized separately from regular emitter births; Source random-stream and image parity remain unverified.')
        if any(m['function'] == 'Color Random' and m['parameters'].get('tint_perc', 0)
               for m in _active(definition, 'initializers')):
            record['chronological_map_light_tint'] = True
            record['map_light_tint_sampling'] = 'Host-step endpoint CP buffers, once per initializer birth batch'
            record['limitations'].append('Map-light tint retains collection/parent caches using the supported static BSP lighting query; Source cache cadence, dynamic lighting and image parity remain approximate.')
        if part.emitter is None and not part.initial_count:
            record.update(no_visual_expected=True, empty_geometry_reason='No active birth source')
            continue
        renderers = _active(definition, 'renderers')
        if not renderers:
            _plan_for_collection(part, {}, {}, plan)
            record.update(simulation_only=True, simulated=True, no_visual_expected=True,
                          empty_geometry_reason='Rendererless collection supplies child simulation')
            continue
        if len(renderers) != 1 or renderers[0]['function'] not in ('render_animated_sprites', 'render_sprite_trail', 'render_rope'):
            raise ValueError('Chronological rendering requires a single sprite, trail or rope renderer')
        material = materials.get(path)
        if (material is None or material.get('sfm_particle_distance_alpha')
                or material.get('sfm_refraction_experimental')):
            raise ValueError('Chronological rendering requires a supported particle material')
        renderer = renderers[0]['parameters']
        if (renderer.get('Visibility Proxy Input Control Point Number', -1) != -1
                or any(value for key, value in renderer.items() if key.startswith('operator ')
                       and key not in ('operator enabled', 'operator help and notes'))):
            raise ValueError('Chronological sprite renderer requires ungated visibility')
        sheet = json.loads(material.get('sfm_particle_sheet', '{}'))
        config = _plan_for_collection(part, material, sheet, plan)
        renderer = config['texture_renderer']
        if config['renderer'] == 'render_rope':
            spline = material.get('sfm_particle_material_spline_type', 0)
            if spline not in (0, 1) or (spline == 1 and not allow_spline):
                raise ValueError('Chronological spline ropes require Experimental spline ropes and rings')
            if sheet or config['dual_sequence']:
                raise ValueError('Chronological rope atlas/dual-sequence mapping is unverified')
            if spline == 1 and renderer['subdivision_count'] <= 0:
                raise ValueError('Chronological spline ropes require positive subdivisions')
            config['chronological_spline'] = spline == 1
            record['chronological_rope'] = {'point_order': 'collection_buffer', 'decoded_spline': spline == 1}
            record['limitations'].append('Ropes consume the live collection buffer in order, including zero-width or transparent knots. Existing spline/ribbon geometry is reused; native batch continuation, persistent UV context, texture mapping dimension and SFM visual parity remain unverified.')
        if config['spritecard_fit_lifetime_ignored']:
            record['spritecard_fit_lifetime_ignored'] = True
            record['limitations'].append('The installed SpriteCard renderer ignores animation_fit_lifetime; its age/rate clock is independent of collision-cleared lifetime. Texture frame interpolation remains approximate.')
        if part.collision and part.collision['kill particle on collision']:
            if not config['spritecard_geometry'] and (config['dual_sequence'] or renderer.get('animation_fit_lifetime', False)):
                raise ValueError('Cached killing with CPU lifetime-fit texture animation needs zero-lifetime UV-table validation')
        part.sequence_lifetimes = config['sequence_lifetimes']
        if 'lifetime from sequence' in part.initializers:
            record['chronological_sequence_lifetime'] = {
                'by_sequence': part.sequence_lifetimes,
                'applied': part.sequence_lifetimes is not None,
            }
        if config['orientation_control_point'] != -1:
            raise ValueError('Chronological sprite orientation requires an unbound plane')
        record['texture_sheet_sequences'] = len(sheet)
        if part.trails:
            record['chronological_trail_history'] = True
            record['limitations'].append('Trail lookback interpolates chronological position samples; Source shader geometry and tick parity remain approximate.')
        if part.collision:
            record['development_cached_collision'] = True
            record['collision_limitations'] = list(graph.collision_scene.get('limitations', ()))
            record['cached_collision_kill'] = part.collision['kill particle on collision']
            record['cached_collision_mode'] = part.collision['collision mode']
            record['limitations'].append('Cached collision uses approximate scalar planes; killing clears lifetime until a decay operator removes the particle. Engine tracing, SIMD precision and SFM visual parity remain unverified.')
        record['dual_sequence'] = bool(config['dual_sequence'])
        passes[part.identity] = (material, sheet, renderer, config, {})
    return passes, records


def _rope_mesh(collection, particles, settings, record, frame, next_frame, camera, scale, curves):
    from mathutils import Vector
    material, _, _, config, _ = settings
    renderer = config['texture_renderer']
    # The installed spline renderer reads contiguous current/radius/RGBA
    # attributes by particle-buffer index. Do not sort by age or discard hidden
    # knots: either operation changes which particle positions are connected.
    points = [tuple(v*scale for v in p['current']) for p in particles.particles]
    if len(points) < 2:
        return
    widths = [p['radius']*scale for p in particles.particles]
    colors = [(*p['rgb'], p['alpha']) for p in particles.particles]
    if config['chronological_spline']:
        from particle_spline import mesh_geometry, longitudinal_coordinates, shader_color
        image = next((node.image for node in material.node_tree.nodes
                      if node.type == 'TEX_IMAGE' and node.image), None)
        if image is None:
            raise ValueError('Spline UV mapping requires a material texture')
        count = renderer['subdivision_count']
        along = longitudinal_coordinates(points, count, renderer['texel_size']/scale,
            particles.clock.time, renderer['texture_scroll_rate'], renderer['texture_offset'], int(image.size[1]))
        vertices, faces, uv, rgba = mesh_geometry([(*p, width) for p, width in zip(points, widths)],
            [shader_color(c) for c in colors], count, tuple(camera.translation), along,
            radius_trail_fade=float(material.get('sfm_particle_material_radius_trail_fade', 1.)),
            alpha_trail_fade=float(material.get('sfm_particle_material_alpha_trail_fade', 1.)), scale=1.)
    else:
        from particle_rope import subdivide, ribbon
        points, widths, colors = subdivide(points, widths, colors, renderer['subdivision_count'])
        normal = camera.to_quaternion() @ Vector((0., 0., 1.))
        vertices, faces, uv, rgba = ribbon(points, widths, colors, tuple(normal), renderer['texel_size']*scale,
            renderer['texture_scroll_rate']*particles.clock.time+renderer['texture_offset'])
    if not faces:
        return
    obj = create(collection, particles.definition, frame, next_frame, material, vertices, faces, uv, rgba, curves)
    record['frame_meshes'] += 1
    record['total_quads'] += len(faces)
    record['renderable_geometry_generated'] |= any(p.area > 0 for p in obj.data.polygons)


def _mesh(collection, particles, settings, record, frame, next_frame, camera, scale, curves):
    from mathutils import Vector

    material, sheet, renderer, config, dual_tables = settings
    if config['renderer'] == 'render_rope':
        return _rope_mesh(collection, particles, settings, record, frame, next_frame, camera, scale, curves)
    sprite = config['spritecard_geometry']
    dual = config['dual_sequence']
    vertices, faces, uv, colors = [], [], [], []
    dual_uvs = {name: [] for name in UV_NAMES} if dual else {}
    dual_blends = ([], [])
    eye = camera.translation
    rotation = camera.to_quaternion()
    basis = tuple(rotation @ Vector(axis) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    right, up = basis[:2]
    for p in particles.particles:
        if p['radius'] <= 0 or p['alpha'] <= 0:
            continue
        center, radius, angle = Vector(p['current']) * scale, p['radius'] * scale, p['angle']
        age = particles.clock.time - p['creation']
        index = len(vertices)
        if particles.trails:
            prior = Vector(p['position_history'].at(particles.clock.time-p['trail_duration'])) * scale
            delta = center-prior
            direction = delta.normalized() if delta.length > 1e-9 else up
            length = min(float(renderer.get('max length', 2000))*scale,
                         max(float(renderer.get('min length', 0))*scale, delta.length))
            fade_time = float(renderer.get('length fade in time', 0))
            if fade_time > 0:
                length *= min(1., age/fade_time)
            if length <= 1e-9:
                continue
            if config['cpu_trail_geometry']:
                from particle_trail_geometry import corners as trail_corners
                quad = trail_corners(center, -direction*length, radius, eye,
                               bool(renderer.get('constrain radius to length', True)))
                if not quad:
                    continue
                vertices.extend(quad)
            else:
                side = direction.cross(basis[2])
                side = (side.normalized() if side.length > 1e-8 else right)*radius
                tail = center-direction*length
                vertices.extend((tail-side, tail+side, center+side, center-side))
        elif sprite:
            vertices.extend(corners(center, radius, angle, p['yaw'], sprite['orientation'], eye, basis))
        elif config['orientation'] == 1:
            vertices.extend(upright_corners(center, radius, angle, eye))
        elif config['orientation'] == 2:
            vertices.extend(world_corners(center, radius, angle))
        else:
            x = (right * math.cos(angle) + up * math.sin(angle)) * radius
            y = (-right * math.sin(angle) + up * math.cos(angle)) * radius
            vertices.extend((center-x-y, center+x-y, center+x+y, center-x+y))
        faces.append(tuple(range(index, index + 4)))
        if dual:
            rectangles, blends = sample_dual(dual, sheet, p, age, dual_tables)
            for name, values in dual_uvs.items():
                values.extend(rectangles[name.removeprefix('sfm_')])
            for values, blend in zip(dual_blends, blends):
                values.extend([blend] * 4)
            uv.extend(rectangles['primary_current'])
        else:
            rectangle = coordinates(sheet, p['sequence'], age, p['lifetime'], renderer, record['limitations'])
            # SpriteCard uses yaw in its geometry. The legacy CPU billboard
            # approximation mirrors its texture, while upright/ground ignore yaw.
            uv.extend(sprite_uvs(rectangle, not sprite and config['orientation'] == 0 and p['yaw_flip']))
        rgba = (*p['rgb'], p['alpha'])
        if particles.trails:
            factor = renderer.get('tail color and alpha scale factor', (1., 1., 1., 1.))
            tail_rgba = tuple(a*b for a, b in zip(rgba, factor))
            colors.extend([rgba, rgba, tail_rgba, tail_rgba] if config['cpu_trail_geometry']
                          else [tail_rgba, tail_rgba, rgba, rgba])
        else:
            colors.extend([rgba] * 4)
    if not faces:
        return
    obj = create(collection, particles.definition, frame, next_frame, material, vertices, faces,
                 uv, colors, curves, dual_uvs=dual_uvs, dual_blends=dual_blends)
    record['frame_meshes'] += 1
    record['total_quads'] += len(faces)
    record['renderable_geometry_generated'] |= any(polygon.area > 0 for polygon in obj.data.polygons)


def try_bake(system, descriptor, shot, scene, segments, frames, seconds, next_frames,
             materials, control_objects, collection, set_time, plan, curves, scale, progress,
             particle_frame_step, *, allow_pull=False, allow_pull_lock=False, collision_trace=None, model_factory=None,
             tint_provider=None, allow_partial_lock=False, allow_spline=False):
    """Choose this solver only after validating the whole linked graph."""
    if not applicable(descriptor, segments, allow_pull=allow_pull, collision_trace=collision_trace,
                      model_factory=model_factory) or scene.camera is None:
        return None
    controls = {index: control_objects[point['id']]
                for index, point in enumerate(descriptor.get('control_points', ()))
                if point and point.get('id') in control_objects}
    if 0 not in controls:
        return None

    def sample_control(seconds):
        set_time(shot.start + seconds)
        points = {index: obj.matrix_world.translation / scale for index, obj in controls.items()}
        return points, {index: obj.matrix_world.to_quaternion().to_matrix() for index, obj in controls.items()}

    try:
        if tint_provider is not None and not callable(getattr(tint_provider, 'at_collection_step', None)):
            raise ValueError('Chronological tint requires a collection-step lighting provider')
        def tint_query(definition, parameters, points, local_time):
            return tint_provider.at_collection_step(definition, parameters,
                shot.start + graph.host_tick / TICKS_PER_SECOND, local_time, points)
        model_births = {}
        for definition in descriptor['definitions']:
            if any(m['function'] == 'Position on Model Random' for m in _active(definition, 'initializers')):
                if model_factory is None:
                    raise ValueError('Chronological model births require the imported-model factory')
                if any(m['function'] in ('Movement Lerp to Hitbox', 'Movement Lock to Bone')
                       for m in _active(definition, 'operators')):
                    raise ValueError('Chronological model follow requires its own ordered integration')
                # Only ask the legacy adapter to bind birth selection. Graph
                # validates and executes the original operators, forces and
                # constraints; none are removed from the simulated definition.
                birth_definition = {**definition, 'modules': {**definition['modules'],
                    'operators': [], 'forces': [], 'constraints': []}}
                _, context = model_factory(birth_definition, descriptor)
                if context is None:
                    raise ValueError('Model placement did not produce a binding')
                from particle_model_scene import chronological_birth
                model_births[definition['instance_id']] = chronological_birth(context)
        graph = Graph(descriptor, sample_control(0)[0], allow_pull=allow_pull, allow_pull_lock=allow_pull_lock,
                      collision_trace=collision_trace, model_births=model_births,
                      tint_query=tint_query if tint_provider is not None else None,
                      allow_partial_lock=allow_partial_lock)
        graph.collision_scene = descriptor.get('collision_scene', {})
        controls = {index: controls[index] for index in {0} | graph.force_control_points | graph.lock_control_points}
        passes, records = _prepare(graph, materials, plan, allow_spline=allow_spline)
    except (ValueError, TypeError, OverflowError) as exc:
        if progress:
            progress(f'{system.name}: linked particle simulation unavailable: {exc}')
        return None
    for record in records.values():
        record['renderable_geometry_generated'] = False
        if particle_frame_step > 1:
            record['particle_frame_sampling'] = {'step': particle_frame_step,
                'sampled_frames': len(frames), 'held_between_samples': True}
    if progress:
        progress(f'{system.name}: baking linked particle collections')
    visibility = [bool(shot.value(system, 'visible', float(t), True)) for t in seconds]
    visible_samples = sum(visibility)
    for frame, time, visible in zip(frames, seconds, visibility):
        if graph.finished():
            break
        graph.advance_to(max(0., float(time) - shot.start), sample_control)
        active = [key for key in passes if graph.collections[key].particles]
        if active and visible:
            set_time(float(time))
            matrix = scene.camera.matrix_world.copy()
            for key in active:
                _mesh(collection, graph.collections[key], passes[key], records[key], frame,
                      next_frames[int(frame)], matrix, scale, curves)
    for key, record in records.items():
        generated = bool(record['frame_meshes'])
        record.update(births=graph.collections[key].birth_count, geometry_generated=generated,
                      visible_sample_count=visible_samples)
        if graph.collections[key].collision:
            record['collision_lifetime_writes'] = graph.collections[key].collision_lifetime_writes
        if graph.collections[key].attachment_fades:
            record['chronological_attachment_fade']['random_draws'] = graph.collections[key].translation_lock.random_draws
        if not generated:
            record.setdefault('empty_geometry_reason', 'No visible particles at requested frames')
    return list(records.values())
