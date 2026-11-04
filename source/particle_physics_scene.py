"""Conservative static collider selection for optional particle physics."""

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

def colliders(scene):
    selected=[];excluded=[]
    for obj in scene.objects:
        if obj.type!='MESH' or 'sfm_baked_frame' in obj or obj.get('sfm_volumetric'):continue
        if obj.get('sfm_baked_particle_effect') or 'sfm_particle_instance_id' in obj:continue
        if obj.hide_render:continue
        volume=any(slot.material and slot.material.node_tree and any(node.type=='OUTPUT_MATERIAL' and node.inputs.get('Volume') and node.inputs['Volume'].is_linked for node in slot.material.node_tree.nodes) for slot in obj.material_slots)
        if volume:continue
        reason=dynamic_reason(obj)
        if reason:excluded.append({'object':obj.name,'reason':reason})
        else:selected.append(obj)
    return selected,excluded

def apply(capture,scene,options,progress=None):
    from particle_physics_mesh import snapshot_objects
    from particle_physics_capture import install_rebake
    objects,excluded=colliders(scene)
    report={'colliders':[obj.name for obj in objects],'excluded_colliders':excluded,'applied':False}
    if not capture.frames:
        return {**report,'reason':'No eligible sprite frame meshes were captured'}
    report['rebake']=install_rebake(capture,scene,objects,options)
    try:
        trace=snapshot_objects(objects,scene.view_layers[0].depsgraph)
        report.update(capture.apply(scene,trace,progress=progress,**options),applied=True)
    except Exception as exc:report['reason']=str(exc)
    return report
