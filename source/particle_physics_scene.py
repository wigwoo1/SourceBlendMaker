"""Conservative collider selection and shot-time bindings for particle physics."""
import math


def translation_reason(obj):
    """Permit location curves with linear interpolation and constant basis."""
    seen=set();current=obj
    while current is not None:
        identity=current.as_pointer() if hasattr(current,'as_pointer') else id(current)
        if identity in seen:return 'Cyclic parent hierarchy'
        seen.add(identity)
        data=getattr(current,'data',None)
        for owner in (data,getattr(data,'shape_keys',None)):
            if owner is not None and getattr(owner,'animation_data',None) is not None:return 'Animated mesh or shape keys'
        if getattr(current,'constraints',[]):return 'Constrained collider motion'
        for mod in getattr(current,'modifiers',[]):
            if mod.type in ('ARMATURE','NODES','CLOTH','FLUID','SOFT_BODY','OCEAN','MESH_SEQUENCE_CACHE','PARTICLE_SYSTEM','DYNAMIC_PAINT'):
                return 'Potentially deforming modifier: '+mod.type
        ad=getattr(current,'animation_data',None)
        if ad is not None:
            if ad.drivers or ad.nla_tracks:return 'Drivers or NLA collision motion'
            if ad.action:
                if ad.action_blend_type!='REPLACE' or ad.action_influence!=1:return 'Blended collision action'
                action=ad.action
                if len(action.layers)!=1 or len(action.layers[0].strips)!=1 or ad.action_slot is None:return 'Unsupported collision action layout'
                bags=[b for b in action.layers[0].strips[0].channelbags if b.slot_handle==ad.action_slot.handle]
                if len(bags)!=1:return 'Missing collision action slot'
                for curve in bags[0].fcurves:
                    if curve.mute:continue
                    if curve.modifiers:return 'Collision curve modifiers'
                    points=list(curve.keyframe_points)
                    if not points:continue
                    y=points[0].co[1]
                    constant=all(p.co[1]==y and (p.interpolation in ('LINEAR','CONSTANT') or (p.handle_left[1]==y and p.handle_right[1]==y)) for p in points)
                    if constant:continue
                    if curve.data_path!='location':return 'Rotation, scale or other animated collider property'
                    if any(p.interpolation!='LINEAR' for p in points):return 'Nonlinear or discontinuous collider translation'
        current=getattr(current,'parent',None)
    return None

def dynamic_reason(obj):
    seen=set();current=obj
    while current is not None:
        identity=id(current)
        if identity in seen:return 'Cyclic parent hierarchy'
        seen.add(identity)
        data=getattr(current,'data',None)
        for owner in (current,data,getattr(data,'shape_keys',None)):
            if owner is not None and getattr(owner,'animation_data',None) is not None:
                return 'Animation or drivers require time-dependent collision'
        if getattr(current,'constraints',[]):return 'Constraints require time-dependent collision'
        for mod in getattr(current,'modifiers',[]):
            if mod.type in ('ARMATURE','NODES','CLOTH','FLUID','SOFT_BODY','OCEAN','MESH_SEQUENCE_CACHE','PARTICLE_SYSTEM','DYNAMIC_PAINT'):
                return 'Potentially time-dependent modifier: '+mod.type
        current=getattr(current,'parent',None)
    return None


def translation_is_animated(obj):
    """Call after translation_reason; constant baked actions stay static."""
    while obj is not None:
        ad=getattr(obj,'animation_data',None)
        if ad is not None and ad.action:
            for bag in ad.action.layers[0].strips[0].channelbags:
                if bag.slot_handle!=ad.action_slot.handle:continue
                for curve in bag.fcurves:
                    if curve.mute or curve.data_path!='location':continue
                    values=[p.co[1] for p in curve.keyframe_points]
                    if values and any(v!=values[0] for v in values):return True
        obj=getattr(obj,'parent',None)
    return False

def colliders(scene,moving=False):
    selected=[];excluded=[]
    for obj in scene.objects:
        if obj.type!='MESH' or 'sfm_baked_frame' in obj or obj.get('sfm_volumetric'):continue
        if obj.get('sfm_baked_particle_effect') or 'sfm_particle_instance_id' in obj:continue
        if obj.hide_render:continue
        volume=any(slot.material and slot.material.node_tree and any(node.type=='OUTPUT_MATERIAL' and node.inputs.get('Volume') and node.inputs['Volume'].is_linked for node in slot.material.node_tree.nodes) for slot in obj.material_slots)
        if volume:continue
        reason=translation_reason(obj) if moving else dynamic_reason(obj)
        if reason:excluded.append({'object':obj.name,'reason':reason})
        else:selected.append(obj)
    return selected,excluded


def build_trace(scene,objects,*,moving=False,shot_start=0.,fps=30.):
    from particle_physics_mesh import snapshot_objects
    from particle_physics_translation import TranslatingTracer,CombinedTracer
    shot_start=float(shot_start);fps=float(fps)
    if not math.isfinite(shot_start) or not math.isfinite(fps) or fps<=0:raise ValueError('Invalid moving collider shot timing')
    original=scene.frame_current+scene.frame_subframe
    statics=[];traces=[];counts={};moving_names=[]
    try:
        scene.frame_set(scene.frame_start)
        deps=scene.view_layers[0].depsgraph
        for obj in objects:
            reason=translation_reason(obj) if moving else dynamic_reason(obj)
            if reason:raise ValueError('Collider no longer eligible: '+obj.name+' ('+reason+')')
            if not moving or not translation_is_animated(obj):
                statics.append(obj);continue
            reference=obj.evaluated_get(deps).matrix_world.copy()
            surface=snapshot_objects([obj],deps);cache={};counts[obj.name]=0;moving_names.append(obj.name)
            def offset(time,obj=obj,reference=reference,cache=cache):
                if time in cache:return cache[time]
                previous=scene.frame_current+scene.frame_subframe
                frame=scene.frame_start+(time-shot_start)*fps;integer=math.floor(frame)
                try:
                    scene.frame_set(integer,subframe=frame-integer)
                    matrix=obj.evaluated_get(scene.view_layers[0].depsgraph).matrix_world
                    if any(abs(matrix[i][j]-reference[i][j])>1e-6 for i in range(3) for j in range(3)):
                        raise ValueError('Collider basis changed during translation: '+obj.name)
                    value=tuple(matrix.translation-reference.translation)
                    cache[time]=value;counts[obj.name]+=1
                    return value
                finally:
                    integer=math.floor(previous);scene.frame_set(integer,subframe=previous-integer)
            traces.append(TranslatingTracer(surface,offset))
        if statics:traces.insert(0,snapshot_objects(statics,deps))
        return CombinedTracer(traces),{'moving_colliders':moving_names,'pose_queries':counts}
    finally:
        integer=math.floor(original);scene.frame_set(integer,subframe=original-integer)

def apply(capture,scene,options,progress=None,moving=False,shot_start=0.,fps=30.):
    from particle_physics_capture import install_rebake
    objects,excluded=colliders(scene,moving=moving)
    report={'colliders':[obj.name for obj in objects],'excluded_colliders':excluded,'applied':False}
    if not capture.frames:
        return {**report,'reason':'No eligible sprite frame meshes were captured'}
    report['rebake']=install_rebake(capture,scene,objects,options,moving=moving,shot_start=shot_start,fps=fps)
    try:
        trace,binding=build_trace(scene,objects,moving=moving,shot_start=shot_start,fps=fps)
        report.update(binding)
        report.update(capture.apply(scene,trace,progress=progress,**options),applied=True)
    except Exception as exc:report['reason']=str(exc)
    return report
