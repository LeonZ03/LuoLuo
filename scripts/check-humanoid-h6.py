"""Reopen the exported Blender file and check its complete assembly."""
import json
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/model-review/humanoid-h6'
audit = json.loads((OUT / 'build-report.json').read_text(encoding='utf8'))
col = bpy.data.collections['Meng Hu Wang | Humanoid H6']
objects = [obj for obj in col.all_objects if obj.type == 'MESH']
assert {o.name for o in objects} == {item['name'] for item in audit['audit']}
assert all(o.parent and o.library is None and o.data.library is None for o in objects)
assert sum(o.type == 'EMPTY' for o in col.all_objects) == audit['groups']
assert not bpy.data.actions
print('Blender profile', bpy.utils.user_resource('CONFIG'), flush=True)

graph = bpy.context.evaluated_depsgraph_get()
trees = {}
triangles = 0
bounds = [[float('inf'),float('-inf')] for _ in range(3)]
pads = []
for obj in objects:
    ob = obj.evaluated_get(graph)
    mesh = ob.to_mesh()
    mesh.calc_loop_triangles()
    faces = [tuple(t.vertices) for t in mesh.loop_triangles]
    vertices = [ob.matrix_world @ v.co for v in mesh.vertices]
    for axis,pair in enumerate(bounds):
        pair[0] = min(pair[0], min(v[axis] for v in vertices))
        pair[1] = max(pair[1], max(v[axis] for v in vertices))
    if obj.name.endswith('_pad'):
        pads.append(min(v.z for v in vertices))
    trees[obj.name] = BVHTree.FromPolygons(vertices,faces,all_triangles=True)
    triangles += len(faces)
    ob.to_mesh_clear()
assert triangles == audit['triangles']
assert len(pads) == 8 and max(map(abs,pads)) < 1e-5
assert abs(bounds[2][0]) < 1e-5
assert abs(bounds[0][0]+bounds[0][1]) < 1e-5

# Intersections between separate pieces are intentional. Every component
# should be attached to the main shell either directly or through a neighbour.
unvisited = set(trees)
pending = ['MH6_Thorax_Carapace']
unvisited.remove(pending[0])
while pending:
    a = pending.pop()
    neighbours = {b for b in unvisited if trees[a].overlap(trees[b])}
    unvisited.difference_update(neighbours)
    pending.extend(neighbours)
assert not unvisited, sorted(unvisited)
# Validate the editable control surfaces before tessellation. A vertical
# probe inside each opening must reach the lining above the arm socket.
openings=[]
for side,sign in (('L',1),('R',-1)):
    shell=bpy.data.objects['MH6_'+side+'_Shoulder_Mantle']
    net=shell.data
    assert all(len(p.vertices)==4 for p in net.polygons)
    assert len(net.vertices)-len(net.edges)+len(net.polygons)==2
    valence=[0]*len(net.vertices)
    for edge in net.edges:
        for i in edge.vertices:
            valence[i]+=1
    assert valence.count(3)==8 and set(valence)=={3,4}
    start=Vector((sign*1.88,.32,5.55))
    hit,_,_,distance=trees[shell.name].ray_cast(start,Vector((0,0,1)))
    assert hit is not None and hit.z>7.65, (shell.name,hit)
    openings.append(round(hit.z,4))
    if side=='L':
        # Share actual Blender control polygons, in GLB world coordinates.
        # This makes it possible to inspect the unsplit edge loops offline.
        positions=[]
        for vert in net.vertices:
            x,y,z=shell.matrix_world @ vert.co
            positions.extend(round(c,6) for c in (x,z,-y))
        cage=dict(name=shell.name,positions=positions,
                  quads=[list(poly.vertices) for poly in net.polygons])
        (OUT/'shoulder-cage.json').write_text(json.dumps(cage,separators=(',',':'))+'\n',encoding='utf8')

# Verify the closed grip and attachment chain on the evaluated surfaces.
for side in ('L','R'):
    hand='MH6_'+side+'_Hand_'
    assert sum(k.startswith(hand+'Knuckle_') for k in trees)==3
    assert sum(k.startswith(hand+'Talon_') for k in trees)==4
    assert trees[hand+'Grip_bar'].overlap(trees[hand+'Guard'])
    for i in range(4):
        tooth=hand+'Talon_'+str(i)
        assert trees[hand+'Guard'].overlap(trees[tooth]),tooth
    assert not any(k.startswith(hand+'Arc_bridge') for k in trees)
tail=trees['MH6_Tail_Tail']
assert tail.overlap(trees['MH6_Pack_Tail_collar'])
assert trees['MH6_Pack_Tail_collar'].overlap(trees['MH6_Pack_Tail_joint'])
assert not tail.overlap(trees['MH6_Pack_Fairing'])
assert not any(tail.overlap(tree) for name,tree in trees.items()
               if name.startswith(('MH6_L_', 'MH6_R_')))
report = dict(meshes=len(objects), triangles=triangles, bounds=bounds,
              mantle_quads_per_side=len(net.polygons), cavity_roofs=openings,
              head_depth=round(-bpy.data.objects['MH6_Head'].matrix_world.translation.y,5),
              tail_clear_of_limbs=True, tail_seated=True,
              grip_fingers=3, talons_per_side=4,
              grounded_pads=len(pads), detached_parts=sorted(unvisited))
(OUT/'assembly.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print('Saved assembly passed',report)
