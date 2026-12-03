"""Write a sampled particle frame using the converter's mesh attributes."""


def create(collection, definition, frame, next_frame, material, vertices, faces,
           uv_coordinates, colors, curves_factory, *, dual_uvs=None,
           dual_blends=None, outline_colors=None):
    import bpy
    from particle_identity import tag

    mesh = bpy.data.meshes.new(f"{definition['name']} frame {frame}")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)

    def write_uv(values, name="UVMap"):
        layer = mesh.uv_layers.new(name=name)
        for corner, value in zip(layer.data, values):
            corner.uv = value

    write_uv(uv_coordinates)
    if dual_uvs:
        from particle_dual_sequence_material import BLEND_NAMES

        for name, values in dual_uvs.items():
            write_uv(values, name)
        for name, values in zip(BLEND_NAMES, dual_blends):
            attribute = mesh.attributes.new(name, 'FLOAT', 'CORNER')
            for item, value in zip(attribute.data, values):
                item.value = value
    if outline_colors:
        from particle_distance_alpha import ATTRIBUTE

        outline = mesh.color_attributes.new(name=ATTRIBUTE, type='FLOAT_COLOR', domain='CORNER')
        outline.data.foreach_set('color', [value for color in outline_colors for value in color])
    rgba = mesh.color_attributes.new(name='sfm_particle_color', type='FLOAT_COLOR', domain='CORNER')
    for item, value in zip(rgba.data, colors):
        item.color = value

    obj = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(obj)
    obj['sfm_baked_particle_effect'] = definition['name']
    obj['sfm_baked_frame'] = int(frame)
    tag(obj, definition)
    curves = curves_factory(obj, obj.name + ' visibility')
    for attribute in ('hide_render', 'hide_viewport'):
        curves.add(attribute, [0, int(frame), next_frame], [True, False, True], interpolation='CONSTANT')
    return obj
