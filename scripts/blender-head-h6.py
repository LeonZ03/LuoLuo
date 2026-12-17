"""Build the standalone Meng Hu Wang portrait in a factory-startup Blender.

blender -b --factory-startup --python-exit-code 1 -P scripts/blender-head-h6.py -- export all
For iteration, replace 'export all' with e.g. 'draft front three_quarter side'.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/model-review/head-h6'
WORK = ROOT / '.runtime/head-h6'
TAG = 'MHW_H6_'
PPU = 170
PITCH = math.radians(8.5)
C, S = math.cos(PITCH), math.sin(PITCH)
CENTER = Vector((0, 0, (450 - 264) / C / PPU))
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['export', 'all']
DRAFT = 'draft' in ARGS

# Work in pixels of the approved front panel. Coordinates are (offset from
# centreline, screen down, forward). A level ring uses height independent of
# depth. The projection is used only to place controls, never at render time.
def front(x, down, f):
    return Vector((x, -f, (450 - down + S*f)/C)) / PPU


def level(x, down, f):
    return front(x, down + S*f, f)


def mirror(v):
    return Vector((-v.x, v.y, v.z))


def across(half):
    return [mirror(v) for v in reversed(half[1:])] + half


def around(half):
    return half + [mirror(v) for v in reversed(half[1:-1])]


def material(name, rgb, metal, rough, coat=0, glow=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    m.metallic, m.roughness = metal, rough
    p = m.node_tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value = m.diffuse_color
    p['Roughness'].default_value = rough
    p['Metallic'].default_value = metal
    p['Specular IOR Level'].default_value = .17 if 'Mandarin' in name else .33
    p['Coat Weight'].default_value = coat
    p['Coat Roughness'].default_value = .22
    if glow:
        p['Emission Color'].default_value = (*glow, 1)
        p['Emission Strength'].default_value = 1
    return m


def make_palette():
    return {
        'orange': material('01 | Mandarin enamel', (.94,.194,.001), .10,.355,.052),
        'seal': material('02 | Anthracite seal', (.008,.012,.015), .24,.42),
        'ink': material('03 | Carbon markings', (.009,.018,.022), .28,.38),
        'orbit': material('04 | Graphite visor', (.035,.037,.045), .45,.34),
        'silver': material('05 | Formed silver', (.65,.635,.63), .8,.295,.09),
        'steel': material('06 | Satin steel', (.465,.48,.51), .79,.29),
        'seam': material('07 | Shadow nickel', (.112,.116,.128), .69,.32),
        'socket': material('08 | Petrol black', (.008,.025,.023), .32,.375),
        'teal': material('09 | Anodised teal', (.002,.183,.239), .59,.295,.20),
        'hub': material('10 | Blue-green satin', (.002,.121,.16), .5,.355),
        'wine': material('11 | Ruby rim', (.206,.002,.003), .46,.24,.23),
        'red': material('12 | Red optical glass', (.62,.003,.008), .27,.255,.22, (.35,.0007,.003)),
        'core': material('13 | Luminous scarlet', (.98,.008,.015), .29,.255,.22, (1,.016,.026)),
    }


def wrap_cage(name, verts, faces, indices, wall, radius):
    """Return the boundary to a second, inset cage *before* subdivision.

    Radial offsets on the shell and axial offsets on the face maintain the
    section order through sharp folds. Offsetting per-vertex normals here
    would make the inner surfaces cross inside every narrow crease.
    """
    def inset(p):
        if name == 'Crown' or name.endswith('_Guard'):
            k = 1 - wall/175
            dz = min(1,max(0,(p.z*PPU-230)/108)) if name=='Crown' else 0
            return Vector((p.x*k,p.y*k,p.z-wall*dz/PPU))
        return p + Vector((0,1,-S/C)) * (wall/PPU)
    boundary = {}
    for i,face in enumerate(faces):
        for a,b in zip(face,face[1:]+face[:1]):
            key = tuple(sorted((a,b)))
            if key in boundary:
                del boundary[key]
            else:
                boundary[key] = (a,b,i)
    n = len(verts)
    vertices = verts + [inset(p) for p in verts]
    polygons = faces + [tuple(j+n for j in reversed(f)) for f in faces]
    mats = indices*2 if indices else []
    rim = sorted({i for edge in boundary for i in edge})
    previous = {i:i for i in rim}
    for t in (radius/wall,1-radius/wall,1):
        ids = {}
        for i in rim:
            if t == 1:
                ids[i] = i+n
            else:
                ids[i] = len(vertices)
                vertices.append(verts[i].lerp(vertices[n+i],t))
        for a,b,i in boundary.values():
            polygons.append((previous[a],previous[b],ids[b],ids[a]))
            if indices:
                mats.append(indices[i])
        previous = ids
    return vertices,polygons,mats


def new_mesh(name, verts, faces, colors, *, orient=None, sub=2, wall=0, roundover=0, indices=None):
    if roundover:
        verts,faces,indices = wrap_cage(name,verts,faces,indices,wall,roundover)
        orient,wall = None,0
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    if data.validate():
        raise ValueError('Invalid control cage ' + name)
    obj = bpy.data.objects.new(TAG + name, data)
    parts.objects.link(obj)
    for key in colors.split():
        data.materials.append(paint[key])
    if indices:
        assert len(indices) == len(faces)
        for p, i in zip(data.polygons, indices):
            p.material_index = i
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    if orient:
        # Set the *outer* surface explicitly for open cages with an inward wall.
        index, direction = orient
        flip = bm.faces[index].normal.dot(Vector(direction)) < 0
    else:
        flip = bm.calc_volume(signed=True) < 0
    if flip:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:
        p.use_smooth = True
    if sub:
        mod = obj.modifiers.new('Control surface', 'SUBSURF')
        mod.levels = mod.render_levels = sub
        mod.boundary_smooth = 'PRESERVE_CORNERS'
    if wall:
        mod = obj.modifiers.new('Inward return', 'SOLIDIFY')
        mod.thickness = wall / PPU
        mod.offset = -1
        mod.use_even_offset = True
    return obj


def bridge(a, b, loop=False):
    assert len(a) == len(b)
    n = len(a)
    return [(a[i], a[(i+1)%n], b[(i+1)%n], b[i]) for i in range(n if loop else n-1)]


def loft(name, rows, colors, *, loop=False, cap=False, bands=None, **kwargs):
    n = len(rows[0])
    assert all(len(r) == n for r in rows)
    verts = [p for r in rows for p in r]
    rings = [list(range(i, i+n)) for i in range(0,len(verts),n)]
    faces, indices = [], []
    for i, (a,b) in enumerate(zip(rings, rings[1:])):
        strip = bridge(a,b,loop)
        faces.extend(strip)
        if bands is not None:
            indices.extend([bands[i]] * len(strip))
    if cap:
        faces.extend([tuple(reversed(rings[0])), tuple(rings[-1])])
        if bands is not None:
            indices.extend([bands[0], bands[-1]])
    return new_mesh(name, verts, faces, colors, indices=indices, **kwargs)


def helmet():
    # One continuous shell. The rear portion of the last brow ring shares
    # vertices with the nape, leaving a genuine open visor under the front.
    crown = [(0,149),(20,148),(44,143),(77,130),(105,110),(123,87),
             (132,67),(138,45),(141,24),(142,0),(140,-39),(129,-83),
             (107,-120),(76,-144),(38,-155),(0,-157)]
    lip = [(0,233.7,176),(21,233.1,174),(44,224.6,169),(79,207,155),
           (110,193.7,135),(133,188.5,111),(145,187.6,91),(149,188.3,76)]
    low = [front(*v) for v in lip] + [level(*v) for v in [
        (158.5,176,43),(166,176,0),(162,176,-45),(147,176,-93),
        (120,176,-131),(84,176,-155),(43,176,-166),(0,176,-168)]]
    # The high point lies behind the centre. Let the front rim fall towards
    # the brow while the rear blends into the nape. Keep the visor unchanged.
    def roof(x,h,f):
        return level(x,h+.098*f,f)
    upper = [roof(x,109,f) for x,f in crown]
    verts, faces = [], []

    def add(row, previous=None, loop=True):
        ids = list(range(len(verts),len(verts)+len(row)))
        verts.extend(row)
        if previous is not None:
            faces.extend(bridge(previous,ids,loop))
        return ids

    # A curved 8 by 7 quad patch shares all thirty perimeter vertices with
    # the next ring. A single planar cap would flatten the centre highlight.
    prev = add(around([roof(.48*x,72,.48*f) for x,f in crown]))
    patch = {}
    for i in range(9):
        patch[i,0],patch[i,7] = prev[i-4],prev[19-i]
    for j in range(8):
        patch[0,j],patch[8,j] = prev[26-j],prev[4+j]
    def edge(i,j):
        p=verts[patch[i,j]]
        return Vector((p.x,-p.y))*PPU
    for j in range(1,7):
        for i in range(1,8):
            u,v=i/8,j/7
            corners=edge(0,0).lerp(edge(8,0),u).lerp(edge(0,7).lerp(edge(8,7),u),v)
            x,f=edge(i,0).lerp(edge(i,7),v)+edge(0,j).lerp(edge(8,j),u)-corners
            patch[i,j]=len(verts)
            verts.append(roof(x,64.5+32.5*((x/142)**2+(f/154)**2),f))
    for j in range(7):
        for i in range(8):
            faces.append((patch[i,j],patch[i+1,j],patch[i+1,j+1],patch[i,j+1]))
    for scale,h in [(.68,79.3),(.845,87.8),(.935,93.8),(.976,99.4),(1,109)]:
        prev = add(around([roof(x*scale,h,f*scale) for x,f in crown]),prev)
    for t in [.25,.58,.87,.966,1]:
        ring = []
        for a,b in zip(upper,low):
            p = a.lerp(b,t)
            full = 1 + .011*math.sin(math.pi*t)
            p.x *= full
            p.y *= full
            ring.append(p)
        prev = add(around(ring),prev)
    prev = prev[7:len(prev)-6]
    for h,w,back,fore in [
        (180,167,168.5,73),(199,171,170,61),(236,176,172,61),
        (267,178,172,68),(279,178,171,78),(316,177,164,90),
        (364,170,152,97),(373,168,149,96),(376,167,148,95)
    ]:
        half = [level(w*.832,h,fore),level(w*.936,h,fore*.555),level(w,h,0)]
        half.extend(level(w*x,h,-back*y) for x,y in [
            (.977,.269),(.888,.554),(.725,.78),(.507,.923),(.26,.988),(0,1)])
        prev = add(half+[mirror(v) for v in reversed(half[:-1])],prev,False)
    new_mesh('Crown',verts,faces,'orange',sub=2,wall=12,roundover=4.5)


def cheek(sign, side):
    # Swept from the inner opening to the temple. The lower hem slopes
    # back up toward the ear instead of ending as a flat vertical slice.
    specs = [
        (146.8,185.7,39,183.5),(151.4,186.7,36,184),(154,191,35,188),
        (158.4,203,33,201),(162.4,227,29,221),(164.6,246,26,239),
        (163.7,256,25,247),(160.5,262,24,251),(149,278,23,263),
        (130,302,21,282),(111,329,18,304),(91,359,15,330),
        (78,378,13,346),(75.6,384,13,351),(75.6,394,13,358),
        (76,416,15,368),(76.5,422,17,372),(78,425.5,19,374),
    ]
    rows = []
    for x,y,stop,edge in specs:
        def width(v):
            return 182.8 - .000725 * (v-346)**2
        def depth(v):
            return 172.7 - .00042 * (v-321)**2
        start = math.acos(x/width(y))
        end = math.asin(stop/depth(edge))
        row = []
        for t in [0,.045,.165,.345,.53,.71,.85,.96,1]:
            a = start+(end-start)*t
            v = y + (edge-y)*(1.55*t-.55*t*t)
            rim = 16 * (1-t) * max(0,min(1,(289-v)/75))
            row.append(front(sign*width(v)*math.cos(a), v, depth(v)*math.sin(a)+rim))
        rows.append(row)
    guard = loft(side+'_Guard',rows,'orange',sub=2,wall=15,roundover=4.25)
    bpy.context.view_layer.update()
    ev = guard.evaluated_get(bpy.context.evaluated_depsgraph_get())

    # Sample the evaluated curved surface, including the thick edge. Each
    # marking has a dense quad patch with a return below the enamel surface.
    def on_guard(x,v):
        hit,p,n,_ = ev.ray_cast(front(sign*x,v,350),Vector((0,C,-S)))
        if not hit or n.y >= 0:
            raise ValueError(('missed cheek', x, v))
        return p + n * (.34/PPU)

    patches = [
        [(169.8,281),(171,282.5),(171.7,312),(146.8,303.8)],
        [(143.1,310.2),(169.7,318.3),(142.4,346.8),(129.5,327.7)],
        [(125.2,335.2),(136.9,351.5),(105,369.2),(104.7,368.5)],
    ]
    for i,quad in enumerate(patches,1):
        a,b,c,d = map(Vector,quad)
        rows = []
        for j in range(9):
            u,v = a.lerp(d,j/8), b.lerp(c,j/8)
            rows.append([on_guard(*u.lerp(v,k/8)) for k in range(9)])
        loft(side+'_Mark_'+str(i),rows,'ink',orient=(30,(sign,-1,0)),sub=1,wall=.8)


def temple(sign, side):
    # Coaxial recess, annular chamfer, fine dark reveal and satin centre.
    profile = [(159,32,0),(161,37,0),(170,39,0),(177,39,0),(180.5,37,0),
               (181,34,1),(182,33.8,2),(184,33.7,2),(189,32.8,2),
               (191.5,30,2),(192,27,2),(192,24,2),(190.8,23,1),
               (190.9,22.3,1),(192,22,3),(192.7,20.5,3),(193.4,12,3),(193.6,4,3)]
    rows = []
    for x,r,_ in profile:
        rows.append([level(sign*x,297+r*math.sin(a),-6+r*math.cos(a))
                     for a in (j*math.tau/40 for j in range(40))])
    loft(side+'_Pivot',rows,'orange seal teal hub',loop=True,cap=True,sub=1,
         bands=[k for x,r,k in profile[1:]])


def under_shell():
    # The black inner casting closes the undercuts below the helmet.
    rows = []
    for h,rx,fore,rear in [
        (147,120,110,118),(158,150,134,133),(183,155,139,143),
        (216,162,142,149),(247,163,144,151),(280,165,146,149),
        (332,158,142,140),(368,150,135,130),(379,149,133,128),
        (382,141,131,123),(383,110,119,108),(383,60,88,72)]:
        rows.append([level(rx*math.sin(a),h,(fore if math.cos(a)>0 else rear)*math.cos(a))
                     for a in (j*math.tau/48 for j in range(48))])
    loft('Inner_casting',rows,'seal',loop=True,cap=True,sub=1)
    collar = [
        (356,91,1),(361,95,1),(373,95,1),(380,95,0),(397,94,0),(401,93,0),
        (402,82,1),(404,82,1),(405,81,0),(410,81,0),(441,78,0),(445,77,0),
        (445.5,74,0),(445.5,60,0),(445.5,54,1),(441,53,1),(431,52,1),(430,43,1)]
    rows = [[level(r*math.sin(a),h,r*math.cos(a)-4)
             for a in (j*math.tau/48 for j in range(48))] for h,r,_ in collar]
    loft('Head_socket',rows,'socket seal',loop=True,cap=True,sub=1,
         bands=[k for _,_,k in collar[1:]])
    # The front return under the chin is part of the head, separate from
    # the cylindrical mounting socket.
    rows = []
    chin = [(351,87,142,0),(355,88,143,0),(371,89,144,0),(381,89,148,0),
            (386,89,149,0),(388,89,146,0),(389,89,146,1),(390,89,149,0),
            (392,89,150,0),(411,87,146,0),(416,86,144,0),(418,82,140,0),
            (418,67,119,1),(418,45,90,1)]
    for h,r,f,_ in chin:
        rows.append([level(r*math.copysign(abs(math.sin(a))**.7,math.sin(a)),h,
                           (f-63)*math.cos(a)+63) for a in (j*math.tau/40 for j in range(40))])
    loft('Chin_return',rows,'socket seal',loop=True,cap=True,sub=1,
         bands=[k for h,r,f,k in chin[1:]])


def visor_depth(x,v):
    return 149.5 + (v-224)*.09 - .00288*x*x - 5.55e-8*x**4


def visor():
    rows = []
    for v in [161,168,186,213,235,253,266,278,285]:
        row = []
        for x in [0,24,52,78,100,119,133,141,145,148,150]:
            depth = visor_depth(x,v) - max(0,x-133)*.42
            depth -= max(0,197-v)*.3*max(0,x-120)/30
            depth += max(0,x-125)*.4*min(1,max(0,(v-174)/20))
            row.append(front(x,v,depth))
        rows.append(across(row))
    loft('Graphite_visor',rows,'orbit',wall=14,roundover=3)


def optics(sign, side):
    # The upper few millimetres run under the brow. Radial sections define
    # the bright, slightly convex glass, its dark cut edge and metal seat.
    outline = [
        (27,204),(55,188),(93,172),(117,169),(124,175),(124,191),
        (121,211),(117,227),(111,238),(103,242),(87,245.8),(64,249),
        (47,250),(42,249.5),(38.5,243),(34,232)]
    rings = [(.67,-6,0),(1,-5,0),(1.033,.1,0),(1.043,1.7,0),(1.026,2.5,0),
             (1.008,2.4,0),(.994,2.2,1),(.975,3.7,1),(.923,5.1,1),
             (.896,5.5,2),(.827,7,2),(.746,7.8,2),(.725,8.4,3),
             (.53,10.1,3),(.30,11,3),(.10,11.4,3)]
    rows = []
    for t,offset,_ in rings:
        row = []
        for u,v in outline:
            x = 81 + (u-81)*t
            y = 216 + (v-216)*t
            row.append(front(sign*x,y,visor_depth(x,y)+offset))
        rows.append(row)
    loft(side+'_Optic',rows,'steel wine red core',loop=True,cap=True,sub=2,
         bands=[k for t,d,k in rings[1:]])

    # The U-shaped steel surround turns into the sloping silver cheek.
    # Each section runs from the graphite opening across to the outer return.
    sections = [
        ((129,170,81),(140,171,66),(146,177,48)),
        ((134,181,82),(145,181,68),(152,185,50)),
        ((139,200,83),(153,201,68),(160,203,48)),
        ((140,225,86),(155,224,70),(164,225,50)),
        ((137,244,91),(153,243,78),(165,248,51)),
        ((130,259,102),(147,260,88),(163,266,63)),
        ((121,267,113),(137,270,99),(152,284,79)),
        ((110,269,121),(122,274,110),(136,303,103)),
        ((98,269,129),(108,282,126),(121,320,117)),
        ((91,268,133),(103,296,133),(110,334,126)),
        ((88,271,132),(99,308,135),(103,345,132)),
        ((84,278,135),(93,324,135),(96,358,136)),
        ((75,291,134),(82,342,134),(86,371,133)),
        ((71,301,131),(77,351,131),(81,380,130)),
    ]
    rows = []
    for section in sections:
        a,b,c = [front(sign*x,y,f) for x,y,f in section]
        ridge = b + Vector((0,-1.8/PPU,0))
        rows.append([a,a.lerp(ridge,.1),a.lerp(ridge,.5),a.lerp(ridge,.89),
                     ridge,ridge.lerp(c,.09),ridge.lerp(c,.47),ridge.lerp(c,.9),c])
    cheek = loft(side+'_Orbital_frame',rows,'silver steel',wall=25,roundover=3)
    for i,p in enumerate(cheek.data.polygons):
        p.material_index = int(i % 8 >= 4 and i < (len(rows)-1)*16)


def mask_bridge():
    # Wide nasal bridge. The last two rows turn under as an arch, passing
    # in front of the first scallop. Facet boundaries have paired controls.
    xs = [0,12,31,39,42,46,57,73,82,93,100,108,111,112]
    top = [248.4,248.6,251,252.6,253.1,254,256,259,261,264,266,268,269,270]
    ridge = [291,291,291.5,292,292.1,292.4,293.2,295,297,298,299,299,298,297]
    hem = [297.6,297.6,297.8,298,298.1,298.7,300,306,312,322,331,339,343,344.5]
    end = [0,12,31,39,42,46,56,69,77,86,92,96,98,98.6]
    rows = []
    for part,t,z in [(0,0,174),(0,.045,175.6),(0,.18,177.7),(0,.67,183.2),
                     (0,.94,185.3),(0,1,185.3),(1,.07,185.1),(1,.75,182.7),
                     (1,.955,182.1),(1,1,181.8)]:
        half = []
        for j,x0 in enumerate(xs):
            x = x0 if not part else x0+(end[j]-x0)*t
            a,b = (top[j],ridge[j]) if not part else (ridge[j],hem[j])
            v = a+(b-a)*t
            f = z - .00375*x*x - 4.4e-8*x**4 - max(0,x-42)*.078
            f += [0,0,.15,.25,.22,-.38,-1,-.55,0,.25,0,-.35,-1,-1.6][j]
            # Carry the upper corners over the mating orbital frames. The
            # depth allowance tapers out before the guard at the lower tip.
            f += (x/112)**3 * (7.2*(1-t) if part else 13.7-6.5*t)
            if part:
                f += 4*t*(x/100)**2
            half.append(front(x,v,f))
        rows.append(across(half))
    loft('Silver_bridge',rows,'silver steel',bands=[0]*5+[1]*4,sub=2,
         wall=9,roundover=2.9)


def mask_lamellae():
    # Four curved profiles, with different amplitudes and turning points.
    # Only the narrow floor of each rolled channel is dark nickel. Both
    # grooves and the two vertical folds survive a plain clay override.
    profiles = [
        [(0,282,169),(9,282,169),(25,282,166),(37,282,162),(40,282,161),
         (43,282,160),(48,282,158),(59,283,154),(70,285,150),(80,287,144),
         (87,289,140),(95,293,134),(102,295,129),(107,299,122),(111,301,119)],
        [(0,341,181),(9,340,180),(25,334,175),(37,326,171),(40,323.5,170.6),
         (42.5,325.6,169.9),(48,330,166.3),(59,339.7,159),(70,343,154.2),
         (80,340.2,150.4),(87,333.7,148),(94,323,142),(102,317,134),
         (106,314,129),(110,312,122)],
        [(0,373,172.9),(9,371.8,171.8),(25,366,167.8),(36,357.8,165.5),
         (39,355,165.2),(41,357,164.2),(46,362,160.2),(55,368.8,155),
         (64,369.2,151),(74,365.5,147.5),(81,359.8,145),(88,352,142),
         (97,341,137),(101,336,130),(104,332,127)],
        [(0,397,151),(9,396.5,150),(24,394.5,148),(34,392.7,146.8),
         (37,392,146.5),(39,391.5,145.9),(45,389.5,144.7),(53,386.4,142),
         (62,382.5,139.5),(70,377.8,136.5),(77,372,134),(84,365,132),
         (92,355,129),(97,348,126),(99,345,123)]
    ]
    rows, bands = [], []
    def follow(k,t,lift,shade=0):
        row = []
        for i,(a,b) in enumerate(zip(profiles[k],profiles[k+1])):
            x,v,f = Vector(a).lerp(Vector(b),t)
            # Taper the relief into the two concealed corners.
            f += lift*max(.08,min(1,(13-i)/3.5))
            f += [0,0,0,.35,1.18,.4,-.55,-1.25,-1,-.45,0,0,0,0,0][i]
            row.append(front(x,v,f))
        if rows:
            bands.append(shade)
        rows.append(across(row))
    follow(0,0,0)
    follow(0,.17,3)
    follow(0,.3,8.9)
    follow(0,.52,7.6)
    for k in range(2):
        follow(k,.82,2.4)
        follow(k,.947,.9)
        follow(k,.98,.25)
        follow(k,.997,-1.55,1)
        follow(k+1,.013,-1.7,1)
        follow(k+1,.052,-.25,2)
        follow(k+1,.102,.55)
        follow(k+1,.36,2.1 if k==0 else 4.3)
        follow(k+1,.68,2.35 if k==0 else 5.1)
    follow(2,.896,3)
    follow(2,.982,.9)
    follow(2,1,.0)
    loft('Scalloped_mask',rows,'silver seam steel',bands=bands,
         sub=2,wall=9,roundover=2)


VIEWS = {
    'front': (0,8.5), 'three_quarter': (-23,10), 'side': (90,0),
    'reference_side': (72,7), 'back': (180,-4), 'back_three_quarter': (-144,-6),
    'top': (0,89.999), 'clay': (-32,9), 'low': (30,-16), 'bottom': (0,-89.999)
}


def studio():
    s = bpy.context.scene
    s.name = '猛虎王 | H6.1'
    s.render.engine = 'CYCLES'
    if 'gpu' in ARGS:
        pref = bpy.context.preferences.addons['cycles'].preferences
        pref.compute_device_type = 'OPTIX'
        pref.refresh_devices()
        for dev in pref.devices:
            dev.use = dev.type == 'OPTIX'
        if any(dev.use for dev in pref.devices):
            s.cycles.device = 'GPU'
    s.cycles.samples = 5 if DRAFT else 20
    s.cycles.adaptive_threshold = .045
    s.render.use_persistent_data = True
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 5
    s.cycles.sample_clamp_indirect = 4
    s.render.resolution_percentage = 100
    s.render.resolution_x = s.render.resolution_y = 600 if DRAFT else 1080
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGB'
    s.view_settings.view_transform = 'Standard'
    s.view_settings.look = 'None'
    s.view_settings.exposure = -.6
    s.world = bpy.data.worlds.new('Studio | Frost')
    s.world.use_nodes = True
    tree = s.world.node_tree
    bg = tree.nodes.get('Background')
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = (.205,.23,.28,1)
    tree.links.new(tree.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0])
    window = tree.nodes.new('ShaderNodeTexCoord').outputs['Window']
    distance = tree.nodes.new('ShaderNodeVectorMath')
    distance.operation = 'DISTANCE'
    distance.inputs[1].default_value = (.5,.46,0)
    tree.links.new(window,distance.inputs[0])
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (1.06,1.132,1.23,1)
    ramp.color_ramp.elements[1].color = (.67,.79,.96,1)
    ramp.color_ramp.elements[1].position = .78
    tree.links.new(distance.outputs['Value'],ramp.inputs[0])
    tree.links.new(ramp.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],bg.inputs['Color'])
    studio_collection = bpy.data.collections.new('Studio')
    s.collection.children.link(studio_collection)
    def point(name,data,xyz):
        ob = bpy.data.objects.new(name,data)
        studio_collection.objects.link(ob)
        ob.location = CENTER+Vector(xyz)
        ob.rotation_euler = (CENTER-ob.location).to_track_quat('-Z','Y').to_euler()
        return ob
    for label,pos,watts,width,height,tint in [
        ('Key',(-3.6,-4.1,4.8),440,3.8,4.3,(1,.937,.89)),
        ('Right strip',(4,-2.9,1.25),170,1.35,4.6,(.955,.974,1)),
        ('Left strip',(-4,-1,-.45),85,1.2,3.4,(.97,.985,1)),
        ('Softbox',(.4,-5,.6),141,1.45,4.5,(1,.98,.97)),
        ('Bounce',(1,-2.6,-3.6),100,4.8,1.45,(.99,.976,1)),
        ('Crown',(1.8,2.1,4),460,3.6,1.6,(1,.945,.87)),
        ('Rim',(-3,3,2),175,2,4.2,(.8,.9,1))]:
        light = bpy.data.lights.new(label,'AREA')
        light.shape = 'RECTANGLE'
        light.energy = watts
        light.color = tint
        light.size,light.size_y = width,height
        point(label,light,pos)
    for name,(az,el) in VIEWS.items():
        camera = bpy.data.cameras.new(name)
        camera.type = 'ORTHO'
        camera.ortho_scale = 450/PPU
        theta,phi = math.radians(az),math.radians(el)
        direction = (math.sin(theta)*math.cos(phi),-math.cos(theta)*math.cos(phi),math.sin(phi))
        camera_obj = point(name,camera,Vector(direction)*12)
        cameras[name] = camera_obj
    s.camera = cameras['front']
    return s


def render(s,view):
    s.camera = cameras[view]
    dest = WORK if DRAFT else OUT / 'renders'
    dest.mkdir(exist_ok=True,parents=True)
    s.render.filepath = str(dest / (view+'.png'))
    if view == 'clay':
        s.view_layers[0].material_override = material('Clay',(.41,.432,.46),.05,.6)
    try:
        bpy.ops.render.render(write_still=True)
    finally:
        s.view_layers[0].material_override = None


def audit():
    dg = bpy.context.evaluated_depsgraph_get()
    result = []
    for part in parts.objects:
        ob = part.evaluated_get(dg)
        m = ob.to_mesh()
        mesh = bmesh.new()
        mesh.from_mesh(m)
        mesh.normal_update()
        m.calc_loop_triangles()
        tri = [tuple(t.vertices) for t in m.loop_triangles]
        tree = BVHTree.FromPolygons([v.co.copy() for v in m.vertices],tri,all_triangles=True)
        crossings = [(a,b) for a,b in tree.overlap(tree)
                     if a<b and not set(tri[a]).intersection(tri[b])]
        stats = dict(name=part.name, controls=len(part.data.vertices),
                     triangles=len(tri), open_or_nonmanifold=sum(not e.is_manifold for e in mesh.edges),
                     degenerate=sum(t.area<1e-12 for t in m.loop_triangles),
                     self_intersections=len(crossings), volume=round(mesh.calc_volume(signed=True),7))
        result.append(stats)
        if 'audit' in ARGS:
            print(stats, flush=True)
            if crossings:
                for axis in range(3):
                    vals = [m.vertices[i].co[axis]*PPU for a,b in crossings for i in tri[a]]
                    print('xyz'[axis],round(min(vals),1),round(max(vals),1),end=' ')
                print()
        mesh.free()
        ob.to_mesh_clear()
    return result


def export(s):
    report = audit()
    for item in report:
        if (item['self_intersections'] or item['degenerate']
                or item['open_or_nonmanifold'] or item['volume'] <= 0):
            raise ValueError('Geometry check failed: ' + str(item))
    out = OUT / 'models'
    out.mkdir(parents=True,exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts.objects[0]
    bpy.ops.export_scene.gltf(
        filepath=str(out/'head.glb'), export_format='GLB', use_selection=True,
        export_apply=True, export_cameras=False, export_lights=False, export_extras=False,
        export_animations=False, export_texcoords=False, export_materials='EXPORT')
    bpy.ops.object.select_all(action='DESELECT')
    blend = ROOT / 'assets/blender/menghu-head-h6.blend'
    blend.parent.mkdir(parents=True,exist_ok=True)
    s.camera = cameras['front']
    s.render.filepath = '//../../docs/model-review/head-h6/renders/front.png'
    s['Reference'] = 'head-study-v3.png / frame 07 + 18'
    s['Revision'] = 'H6.1'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                view = area.spaces.active
                view.region_3d.view_location = CENTER
                view.region_3d.view_rotation = cameras['three_quarter'].rotation_euler.to_quaternion()
                view.region_3d.view_distance = 4.6
                view.region_3d.view_perspective = 'ORTHO'
                view.overlay.show_overlays = False
                view.shading.color_type = 'MATERIAL'
                view.shading.type = 'MATERIAL'
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)
    data = dict(revision='H6.1',visual_approval=False, meshes=len(report),
                triangles=sum(p['triangles'] for p in report),audit=report,
                center=[0,CENTER.z,0],span=450/PPU,angles=VIEWS,
                source_reference='docs/references/head-multiview-20260915/head-study-v3.png')
    (OUT / 'build-report.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')


def main():
    global parts, paint, cameras
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = bpy.data.collections.new('H6 | Head')
    bpy.context.scene.collection.children.link(parts)
    paint = make_palette()
    cameras = {}
    helmet()
    under_shell()
    visor()
    for sign,side in [(-1,'R'),(1,'L')]:
        cheek(sign,side)
        temple(sign,side)
        optics(sign,side)
    mask_bridge()
    mask_lamellae()
    s = studio()
    bpy.context.view_layer.update()
    if 'audit' in ARGS and 'export' not in ARGS:
        audit()
    if 'export' in ARGS:
        export(s)
    for view in VIEWS:
        if 'all' in ARGS or view in ARGS:
            render(s,view)


if __name__ == '__main__':
    main()
