"""Static, standalone Meng Hu Wang figure. Build in a fresh background Blender.
blender -b --factory-startup --python-exit-code 1 -P scripts/blender-humanoid-h6.py -- gpu export all
"""
import sys
import json
import math
import importlib.util
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from math import sin, cos, pi, tau, radians, sqrt, copysign

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/model-review/humanoid-h6'
WORK = ROOT / '.runtime/full-h6'
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['draft','front']
DRAFT = 'draft' in ARGS
REF = 'docs/references/approved/人形/exec-e622bdaa-9929-4039-b35c-80dc80e1b7d5.png'
spec = importlib.util.spec_from_file_location('portrait', ROOT / 'scripts/blender-head-h6.py')
h6 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h6)

# Use the detailed frontal drawing as the ruler for the whole model. In the
# following stations u is measured from the centreline, v down from the top,
# and d forward from the hip axis. No view-dependent changes to the mesh.
UNIT = 100
FLOOR = 1033
HEAD_DEPTH = 12
BACK_TOP = 104
SPAN = 11.34
CENTER = Vector((0,0,(FLOOR-524)/UNIT))
VIEWS = {'front':(0,3), 'three_quarter':(32,6), 'side':(90,0),
         'back':(180,3), 'rear_quarter':(-147,6), 'low':(-25,-9),
         'top':(0,89.999),'bottom':(0,-89.999),'clay':(28,6),'bust':(-17,4),
         'hand':(12,1),'mount':(-153,-8)}
GROUPS = {}
PARTS = []
M = {}


def point(u,v,d):
    return Vector((u,-d,FLOOR-v))/UNIT


def reflected(p):
    return Vector((-p.x,p.y,p.z))


def signpow(x,p):
    return copysign(abs(x)**p,x)


def mix(a,b,t):
    return a+(b-a)*t


def group(name,anchor,parent=None):
    global active
    col = bpy.data.collections.new(name)
    assembly.children.link(col)
    active = bpy.data.objects.new('MH6_'+name,None)
    active.empty_display_type = 'PLAIN_AXES'
    active.empty_display_size = .16
    col.objects.link(active)
    if parent:
        active.parent = GROUPS[parent]
        active.location = point(*anchor)-GROUPS[parent].matrix_world.translation
    else:
        active.location = point(*anchor)
    GROUPS[name] = active
    bpy.context.view_layer.update()
    return active


def attach(obj):
    # All cages are built in figure space. Centre the object data at its
    # assembly pivot for editing or posing the separate pieces in Blender.
    origin = active.matrix_world.translation.copy()
    obj.data.transform(Matrix.Translation(-origin))
    obj.parent = active
    active.users_collection[0].objects.link(obj)
    PARTS.append(obj)
    return obj


def mesh(name,vs,faces,mats,sub=0,indices=None,bevel=0,smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vs,[],faces)
    data.update()
    if data.validate():
        raise ValueError('Invalid cage: '+name)
    for key in mats.split():
        data.materials.append(M[key])
    if indices is not None:
        assert len(indices)==len(faces)
        for p,i in zip(data.polygons,indices):
            p.material_index=i
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.normal_update()
    if bm.calc_volume(signed=True)<0:
        bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:
        p.use_smooth=smooth
    o = attach(bpy.data.objects.new(active.name+'_'+name,data))
    if sub:
        mod = o.modifiers.new('Surface','SUBSURF')
        mod.levels = mod.render_levels = sub
    if bevel:
        mod = o.modifiers.new('Paint radius','BEVEL')
        mod.width = bevel/UNIT
        mod.segments = 3
        mod.limit_method = 'ANGLE'
        mod.angle_limit = radians(24)
        mod.use_clamp_overlap=True
        mod.harden_normals=True
        o.modifiers.new('Face normals','WEIGHTED_NORMAL').keep_sharp=True
    return o


def loft(name,rows,mats,sub=1,*,bands=None,bevel=0,smooth=True,cross_caps=False):
    n=len(rows[0])
    assert all(len(r)==n for r in rows)
    vs=[v for row in rows for v in row]
    fs,mi=[],[]
    for j in range(len(rows)-1):
        for i in range(n):
            a,b=j*n+i,j*n+(i+1)%n
            fs.append((a,b,b+n,a+n))
            mi.append(bands(j,i) if callable(bands) else bands[j] if bands else 0)
    if cross_caps:
        # The mantle has a non-planar crown and an arch underneath. Join
        # equal contour stations instead of spanning them with an n-gon.
        for off in (0,len(vs)-n):
            for i in range(n//2):
                f=(i,i+1,n-i-1,(n-i)%n)
                fs.append(tuple(dict.fromkeys(off+k for k in f)))
                mi.append(mi[i])
    else:
        fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
        mi.extend([mi[0],mi[-1]])
    return mesh(name,vs,fs,mats,sub,mi,bevel,smooth)


def radial(name,profile,mats,power=.85,count=24,sub=1,*,lean=0,bands=None,bevel=0):
    """Profile rows are (v, u, d, horizontal radius, depth radius)."""
    rows=[]
    for y,x,d,w,h in profile:
        ring=[]
        for j in range(count):
            a=tau*j/count
            dx=w*signpow(sin(a),power)
            ring.append(point(x+dx,y-dx*lean,d+h*signpow(cos(a),power)))
        rows.append(ring)
    return loft(name,rows,mats,sub,bands=bands,bevel=bevel)


def round_part(name,center,radii,mat,power=.86):
    x,y,d = center
    w,h,t = radii
    rows=[]
    for j in range(1,14):
        a=j*pi/14
        s=sin(a)**power
        rows.append((y-h*signpow(cos(a),power),x,d,w*s,t*s))
    return radial(name,rows,mat,power,24,1)


def box(name,c,size,mat,r=2,tilt=0,pitch=0,yaw=0,taper=1):
    rot = (Matrix.Rotation(radians(yaw),3,'Z') @ Matrix.Rotation(radians(tilt),3,'Y')
           @ Matrix.Rotation(radians(pitch),3,'X'))
    w,h,t = [v/(UNIT*2) for v in size]
    vs = [[point(*c)+rot@Vector((i*w*k,j*t*k,z*h)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
          for z,k in [(-1,1),(1,taper)]]
    return loft(name,vs,mat,0,bevel=r)


def drum(name,a,b,r,mat,edge=1.8,n=32):
    pa,pb=point(*a),point(*b)
    axis=(pb-pa).normalized()
    u=axis.orthogonal().normalized()*(r/UNIT)
    v=axis.cross(u)
    return loft(name,[[p+u*cos(j*tau/n)+v*sin(j*tau/n) for j in range(n)] for p in (pa,pb)],
                mat,0,bevel=edge)


def ribbon(name,rows,mat,thickness,sub=1,bevel=0):
    # A sealed patch with a continuous back, including markings on rounded
    # surfaces. Thickness is a displacement, never an alpha texture.
    w,h=len(rows[0]),len(rows)
    vs=[p for row in rows for p in row]
    offset=len(vs)
    if callable(thickness):
        vs += [thickness(p) for p in vs]
    else:
        vs += [p+Vector((0,thickness/UNIT,0)) for p in vs]
    fs=[]
    for j in range(h-1):
        for i in range(w-1):
            a=j*w+i
            f=(a,a+1,a+1+w,a+w)
            fs.extend([f,tuple(k+offset for k in reversed(f))])
    boundary=list(range(w))+[j*w+w-1 for j in range(1,h)]
    boundary+=list(range(w*(h-1)+w-2,w*(h-1)-1,-1))+[j*w for j in range(h-2,0,-1)]
    for a,b in zip(boundary,boundary[1:]+boundary[:1]):
        fs.append((a,b,b+offset,a+offset))
    return mesh(name,vs,fs,mat,sub,bevel=bevel)


def surface(obj):
    bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    geo=ev.to_mesh()
    tree=BVHTree.FromPolygons([ev.matrix_world@v.co for v in geo.vertices],
                              [list(f.vertices) for f in geo.polygons])
    ev.to_mesh_clear()
    def sample(start,dirn,amount=.45):
        p,n,_,_=tree.ray_cast(start,dirn)
        if p is None:
            raise ValueError('Missed surface '+obj.name+' at '+str(start))
        return p+n*(amount/UNIT)
    return sample


def paint_strip(name,cast,rail,mat,offset=.6,thickness=1.7,sub=1):
    # Each row specifies (height, left, right). Use dense cross sections to
    # follow the panel even between row controls.
    rows=[]
    for y,x0,x1 in rail:
        rows.append([cast(point(mix(x0,x1,i/8),y,400),Vector((0,1,0)),offset)
                     for i in range(9)])
    return ribbon(name,rows,mat,thickness,sub)


def palette():
    for key,c,metal,rough,coat in [
        ('gold',(1,.218,.002),.085,.208,.21),
        ('amber',(.755,.126,.002),.11,.28,.10),
        ('saffron',(1,.319,.012),.095,.22,.16),
        ('ochre',(.465,.075,.001),.12,.36,.06),
        ('purple',(.178,.001,.268),.09,.415,.046),
        ('violet',(.216,.002,.34),.125,.38,.06),
        ('plum',(.067,.0009,.112),.105,.38,.04),
        ('amethyst',(.118,.001,.193),.13,.375,.055),
        ('jade',(.0005,.138,.12),.065,.48,.012),
        ('lining',(.0006,.044,.037),.09,.51,.01),
        ('turq',(.001,.206,.175),.105,.32,.055),
        ('deep',(.0004,.05,.041),.095,.47,.025),
        ('stripe',(.007,.006,.009),.23,.355,.06),
        ('shadow',(.009,.006,.019),.21,.42,.04),
        ('scarlet',(.92,.023,.002),.13,.34,.08),
        ('graphite',(.039,.038,.046),.7,.29,.12),
        ('alloy',(.193,.2,.216),.71,.265,.10),
        ('chrome',(.57,.58,.61),.73,.245,.12)]:
        M[key]=h6.material('MH6 | '+key,c,metal,rough,coat)
        shader=M[key].node_tree.nodes['Principled BSDF'].inputs
        if key in ('jade','deep','lining','purple','violet','plum','amethyst'):
            shader['Specular IOR Level'].default_value=.17
        elif key in ('gold','saffron'):
            shader['Coat Roughness'].default_value=.17
    M['scarlet'].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(.16,.003,0,1)
    M['scarlet'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=1


def head():
    root=group('Head',(0,264,HEAD_DEPTH),'Thorax')
    with bpy.data.libraries.load(str(ROOT/'assets/blender/menghu-head-h6.blend'),link=False) as (src,dst):
        dst.objects=[n for n in src.objects if n.startswith('MHW_H6_')]
    assert len(dst.objects)==21
    for o in dst.objects:
        assert o.type=='MESH' and o.parent is None
        root.users_collection[0].objects.link(o)
        o.parent=root
        o.scale=(.51,)*3
        PARTS.append(o)


def breastplate():
    # The raised orange rim is a single swept U, including the front return
    # under the breastplate. Its depth, width and curl vary independently.
    stations=[
        (75,257,31,102,259,-4,-46),(76,257,41,109,259,-6,-55),
        (77,261,53,119,263,-6,-62),(78,270,68,129,273,-7,-73),
        (78.5,293,91,137,293,-8,-83),(79,317,103,141,316,-9,-91),
        (79.5,352,112,145,349,-10,-99),(78,392,114,145,398,-11,-100),
        (76,419,109,140,422,-12,-96),(74,438,102,131,445,-14,-87),
        (70,448,97,118,461,-14,-77),(62,454,96,108,470,-13,-73),
        (43,459,93,81,475,-12,-69),(23,461,94,42,481,-10,-65),
        (0,462,94,0,483,-10,-63)]
    cross=[(0,.15),(-.005,.065),(0,.019),(.035,.0),(.098,.004),
           (.27,.043),(.56,.134),(.69,.212),(.738,.258),(.82,.38),(.95,.68),
           (.996,.89),(1,1),(.975,1.34),(.85,1.73),(.68,1.91),(.43,1.995),
           (.12,2),(.031,1.98),(.01,1.89),(0,1.39),(0,.87)]
    rows=[]
    for ax,ay,af,bx,by,bf,rear in stations:
        row=[]
        for u,t in cross:
            d=mix(af,bf,t) if t<1 else mix(bf,rear,t-1)
            # Free up the inside at the lower turn for the purple rear cover.
            row.append(point(mix(ax,bx,u),mix(ay,by,u),d))
        rows.append(row)
    rows.extend([[reflected(p) for p in row] for row in reversed(rows[:-1])])
    surround=loft('Apron',rows,'gold',2)
    core=radial('Carapace',[
        (257,0,1,53,32),(258,0,2,72,45),(262,0,2,77,51),(275,0,3,84,66),
        (293,0,6,86,83),(326,0,13,86,106),(357,0,15,86,115),
        (384,0,16,86,115),(410,0,16,85,109),(439,0,15,81,97),
        (454,0,15,75,89),(463,0,15,66,83),(466,0,14,48,77),
        (469,0,14,28,68)],'purple',.672,32,2)
    # Centre both returns on the neck pivot, behind the front face of the torso.
    radial('Collar',[(255,0,HEAD_DEPTH,39,39),(257,0,HEAD_DEPTH,50,49),
                      (260,0,HEAD_DEPTH,56,54),(270,0,HEAD_DEPTH,56,52),
                      (278,0,HEAD_DEPTH,50,46)],'amethyst',.88)
    drum('Throat',(0,252,HEAD_DEPTH),(0,278,HEAD_DEPTH),34,'shadow')
    cast=surface(core)
    # Shallow orange crescent under the neck, following the chest curvature.
    rows=[]
    for j in range(31):
        t=j/15-1
        x=48*t
        y=272+23*(1-t*t)**.84
        w=1+8*(1-t*t)
        rows.append([cast(point(x,y+k*w,220),Vector((0,1,0)),1.15)
                     for k in (-.5,-.28,.28,.5)])
    ribbon('Gorget',rows,'gold',3)
    for side in [-1,1]:
        paint_strip('Side_fold_'+str(side),cast,[
            (270,side*45,side*48),(281,side*45,side*48),(301,side*46,side*48),
            (320,side*46,side*48),(355,side*46,side*48),(390,side*45,side*47),
            (420,side*44,side*46),(441,side*43,side*45),(455,side*42,side*43)
        ],'amethyst',.63,2.2)
    paint_strip('Sternum',cast,[(386,-12,12),(387,-12,12),(400,-15,15),(424,-20,20),
                 (443,-23,23),(454,-25,25),(458,-25,25)],'plum',1,3)
    for i,(v,r) in enumerate([(404,14),(426,17),(446,21)]):
        paint_strip('Violet_valance_'+str(i),cast,[(v,-r+2,r-2),(v+1,-r+2,r-2),
                    (v+4,-r,r),(v+6,-r,r)],'purple',2.6,4)
    # Keep the negative spaces of the clan insignia open to the enamel below.
    def badge_point(x,y,h):
        p=cast(point(x,y,300),Vector((0,1,0)),0)
        return p-Vector((0,h/UNIT,0))

    def crest(name,coords):
        # Triangulated, solid front relief. The emblem is only 64 px wide.
        from mathutils.geometry import tessellate_polygon
        flat=[Vector((x,y,0)) for x,y in coords]
        tris=tessellate_polygon([flat])
        n=len(coords)
        verts=[badge_point(x,y,z) for z in [3.1,-4] for x,y in coords]
        faces=[tuple(t) for t in tris]+[tuple(i+n for i in reversed(t)) for t in tris]
        faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        mesh('Crest_'+name,verts,faces,'scarlet',bevel=.52,smooth=False)
    def both(points):
        return points+[(-x,y) for x,y in reversed(points) if x!=0]
    crest('mask',both([(0,320),(14,313),(12,324),(29,319),(24,334),
                      (18,341),(7,346),(0,352)]))
    crest('mantle',both([(0,355),(6,349),(20,342),(25,335),(33,345),
                         (26,357),(21,350),(10,353),(3,359),(0,359)]))
    crest('chin',both([(0,361),(7,361),(10,358),(19,355),(21,360),
                       (15,374),(4,368),(0,368)]))
    # Small enamel cut-outs sit flush with the raised crest.
    for side in [-1,1]:
        for j,pts in enumerate([
            [(2,333),(6,329),(19,324),(15,329)],
            [(2,341),(3,337),(12,334),(9,339)],
            [(0,365),(8,364),(11,362),(11,368),(0,366)]]):
            coords=[(x*side,y) for x,y in pts]
            a=[badge_point(x,y,3.9) for x,y in coords]
            loft('Crest_inset_'+str(side)+'_'+str(j),[a,[p+Vector((0,.026,0)) for p in a]],
                 'amethyst',0,bevel=.28,smooth=False)
    return surround


def flank_details(surround):
    cast=surface(surround)
    # Two swept black stripes seen below each shoulder from the side.
    for i,(v,z) in enumerate([(388,16),(425,21)]):
        rows=[]
        for j in range(17):
            t=j/16
            f=mix(56 if i==0 else 50,-56 if i==0 else -43,t)
            y=v-40*t-5*sin(2*pi*t)
            half=(.3+z*sin(pi*t)**.85)/2
            rows.append([cast(point(235,y+half*k,f),Vector((-1,0,0)),.58)
                         for k in (-1,-.8,0,.8,1)])
        ribbon('Flank_mark_'+str(i),rows,'stripe',lambda p:p-Vector((.018,0,0)))
    # A few narrow lines on the face instead of a random all-over panel pattern.
    for idx,(y,stop) in enumerate([(297,125),(348,134),(411,127)]):
        rows=[]
        for j in range(13):
            x=mix(83,stop,j/12)
            rows.append([cast(point(x,y+o,220),Vector((0,1,0)),.47)
                         for o in (0,.2,1.25,1.5)])
        ribbon('Press_line_'+str(idx),rows,'amber',1.4)
    # The inset on the gold surround follows the curvature of the plate.
    for i,(x1,x2,y1,y2) in enumerate([(85,97,350,375),(85,98,382,411),
                                     (109,124,349,411),(111,124,300,346)]):
        paint_strip('Rim_detail_'+str(i),cast,
                    [(y,x1,x2) for y in (y1,y1+.6,(y1+y2)/2,y2-.6,y2)],
                    'gold',1.6,3.6)


def pelvis():
    radial('Diaphragm',[(448,0,0,101,78),(469,0,0,99,77),(481,0,0,89,72),
           (496,0,1,81,64),(511,0,1,73,59),(517,0,1,72,58),(519,0,1,71,56)],
           'amethyst',.72,20,1)
    radial('Waist_seal',[(512,0,0,73,55),(513,0,0,74,57),(521,0,0,74,57),
           (523,0,0,73,55)],'plum',.72)
    bowl=radial('Pelvic_shell',[(515,0,0,69,56),(519,0,1,72,58),(541,0,6,78,66),
          (548,0,7,76,70),(556,0,7,75,72),(564,0,8,73,72),
          (591,0,8,62,64),(616,0,7,44,51),(629,0,6,30,37),(631,0,6,23,35)],
          'purple',.71,24,1)
    cast=surface(bowl)
    paint_strip('Abdominal_panel',cast,[(516,-38,38),(517,-38,38),(534,-40,40),
                (544,-41,41),(547,-41,41)],'violet',.76,2.4)
    paint_strip('Buckle',cast,[(582,-12,12),(583,-13,13),(600,-16,16),(618,-21,21),
                (624,-20,20)],'amethyst',1.2,3)
    for side in (-1,1):
        rows=[]
        for j in range(15):
            t=j/14
            x=side*mix(11,65,t)
            y=562-17*t*t
            rows.append([cast(point(x,y+k*(.26+3*sin(t*pi)**.5),160),Vector((0,1,0)),.8)
                         for k in [0,.15,.8,1]])
        ribbon('Belt_reveal_'+str(side),rows,'violet',2.2)
    for i,v in enumerate([593,605]):
        paint_strip('Catch_'+str(i),cast,[(v,-12,12),(v+.5,-12,12),
                    (v+3,-13,13),(v+4,-13,13)],'plum',2.5,3.4)


def feather(name,profile):
    # A tapered, faceted section with a long narrow specular break either side.
    rows=[]
    s=[(-1,.08),(-.86,.37),(-.09,.97),(0,1),(.72,.54),(.90,.34),(1,.10),
       (1,-.10),(.81,-.44),(0,-1),(-.82,-.42),(-1,-.08)]
    for i,(x,y,f,w,h) in enumerate(profile):
        a,b=profile[max(0,i-1)],profile[min(i+1,len(profile)-1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        r=math.hypot(dx,dy)
        rows.append([point(x-u*w*dy/r,y+u*w*dx/r,f+v*h) for u,v in s])
    def shade(j,i):
        return 1 if i in (0,1,5) else 2 if i in (6,11) else 0
    if name.startswith('Talon'):
        rows.insert(1,[a.lerp(b,.18) for a,b in zip(rows[0],rows[1])])
        rows.insert(-1,[a.lerp(b,.86) for a,b in zip(rows[-2],rows[-1])])
        loft(name,rows,'gold saffron amber',1,bands=shade)
    else:
        # Support each corner in section space. The support spacing shrinks
        # with the taper so even the smallest end loop keeps its winding.
        rows.insert(1,[a.lerp(b,.065) for a,b in zip(rows[0],rows[1])])
        rows.insert(-1,[a.lerp(b,.94) for a,b in zip(rows[-2],rows[-1])])
        loops=[[p.lerp(row[(i+1)%len(row)],t) for i,p in enumerate(row)
                for t in (0,.095,.905)] for row in rows]
        loft(name,loops,'gold saffron amber',1,bands=lambda j,i:shade(j,i//3))


def mantle():
    """One quad shell from front tip to rear tip, open below the crown.

    The five rails are the inboard rim, raised ridge, recessed seam, outside
    bevel and the arch above the arm. Coordinates are (u, v, depth) in the
    same frame as the body. The rows cross the ridge, never end on it.
    """
    sections=[
        # inclination of the wall return, followed by the five rails
        (0,  (167,157,-32),(182,146,-32),(190,167,-32),(231,167,-32),(255,267,-32)),
        (13, (148,169,-18),(180,149,-10),(188,170,-14),(232,170,-13),(255,269,-17)),
        (29, (125,192, -5),(177,162, 14),(185,182,  6),(233,182,  7),(254,277, -2)),
        (46, (106,218,  8),(171,187, 38),(179,202, 25),(233,204, 23),(251,290, 12)),
        (61, ( 93,248, 16),(164,219, 57),(172,230, 42),(231,233, 36),(245,308, 27)),
        (75, ( 87,278, 22),(156,257, 70),(164,264, 53),(226,268, 47),(236,329, 38)),
        (85, ( 91,311, 26),(150,298, 77),(158,301, 60),(217,306, 54),(223,351, 46)),
        (92, (103,347, 30),(145,338, 79),(153,340, 63),(202,345, 58),(205,374, 49)),
        (99, (119,375, 36),(142,373, 77),(150,376, 63),(182,380, 58),(186,395, 50)),
        (106,(132,395, 43),(142,396, 72),(149,399, 61),(169,403, 55),(172,409, 48)),
        (110,(139,404, 49),(144,407, 65),(150,411, 57),(159,417, 51),(162,417, 47))]
    # Closely spaced support edges keep the step legible even in clay.
    across=[(0,t) for t in (0,.052,.26,.54,.79,.945,1)]
    across += [(1,t) for t in (.10,.89,1)]
    across += [(2,t) for t in (.073,.34,.69,.945,1)]
    across += [(3,t) for t in (.086,.39,.72,.95,1)]
    def section(j,back):
        angle,*anchors=sections[j]
        a=radians(angle)
        t=j/(len(sections)-1)
        shell,lining=[],[]
        for k,u in across:
            x,y,f=Vector(anchors[k]).lerp(Vector(anchors[k+1]),u)
            # Crown-to-hem camber gives the paint a broad highlight on
            # either side of the ridge. The small shelf itself stays crisp.
            bow=(9,0,5.8,3.8)[k]*4*u*(1-u)*(.45+.55*sin(pi*t))
            if k==3:
                x+=.93*(anchors[4][0]-anchors[3][0])*u*(1-u)*(1-t)
            y-=bow*cos(a)
            f+=bow*sin(a)
            extent=anchors[4][0]-anchors[0][0]
            lateral=2*(x-anchors[0][0])/extent-1
            depth=13.5-6*t**5
            dx=-min(11,extent*.16)*lateral**3
            def place(x,y,f):
                if back:
                    y-=17*t**3
                    f=-32-(f+32)*(.785-.11*t*t)
                # Rake the upper shell back from the visor while the lower
                # sweep still covers the front of the biceps.
                def ease(z):
                    z=min(1,max(0,z))
                    return z*z*(3-2*z)
                f-=39*ease((365-y)/158)*ease((f+98)/108)
                return point(x,y,f)
            shell.append(place(x,y,f))
            lining.append(place(x+dx,y+depth*cos(a),f-depth*sin(a)))
        return shell,lining

    # The middle row is shared. The outer edge climbs over the arm while
    # the inner lip stays open, forming a saddle with its own curved lining.
    rows=[section(i,False) for i in range(len(sections)-1,-1,-1)]
    rows.extend(section(i,True) for i in range(1,len(sections)))
    for i,j in ((0,1),(-1,-2)):
        band=[[a.lerp(b,.18) for a,b in zip(p,q)] for p,q in zip(rows[i],rows[j])]
        rows.insert(1 if i==0 else -1,band)
    m,n=len(rows),len(across)
    verts=[p for layer in (0,1) for row in rows for p in row[layer]]
    faces,indices=[],[]
    for j in range(m-1):
        for i in range(n-1):
            a=j*n+i
            face=(a,a+1,a+n+1,a+n)
            faces.extend([face,tuple(v+n*m for v in reversed(face))])
            indices.extend([1 if 6<=i<9 else 0,2])
    rim=list(range(n))+[j*n+n-1 for j in range(1,m)]
    rim+=list(range(m*n-2,m*n-n-1,-1))+[j*n for j in range(m-2,0,-1)]
    prev=rim
    for fraction in (.16,.84,1):
        if fraction==1:
            new=[v+m*n for v in rim]
        else:
            new=list(range(len(verts),len(verts)+len(rim)))
            verts.extend(verts[v].lerp(verts[m*n+v],fraction) for v in rim)
        for j in range(len(rim)):
            faces.append((prev[j-1],prev[j],new[j],new[j-1]))
            indices.append(2 if fraction==1 else 0)
        prev=new
    obj=mesh('Mantle',verts,faces,'jade deep lining',2,indices)
    obj['profile']='Crown / ridge / arched rim / inner return'
    obj['outer_grid']=[m,n]
    for label,ids in [('Shell',range(n*m)),('Lining',range(n*m,2*n*m)),
                      ('Ridge',[j*n+6 for j in range(m)]),('Rim',rim)]:
        obj.vertex_groups.new(name=label).add(list(ids),1,'REPLACE')
    return obj


def shoulder():
    mantle()
    round_part('Axle_cover',(167,333,-6),(53,61,47),'deep')
    drum('Axle',(107,351,-7),(186,351,-7),34,'amethyst',3)
    feather('Plume_high',[
        (177,267,-41,17,13),(200,237,-46,30,22),(236,191,-61,32,23),
        (281,134,-106,30,21),(330,71,-143,19,14),(358,37,-165,9,7),
        (375,16,-177,1.05,1)])
    feather('Plume_inner',[
        (166,252,-39,17,15),(190,225,-44,23,19),(214,185,-53,22,17),
        (240,143,-64,18,12),(262,104,-82,11,7),(276,77,-94,.9,.9)])
    feather('Plume_outer',[
        (189,270,-51,16,13),(220,260,-59,23,17),(262,243,-84,26,18),
        (309,198,-120,24,16),(351,149,-155,13,10),(381,117,-183,1,1)])


def section_mark(obj,name,centres,rows,direction=1,flip=False):
    """Lay a tapered stripe along a solid, sampled by radial ray casts."""
    cast=surface(obj)
    for i,(start,end,line) in enumerate(rows):
        patches=[]
        for j in range(25):
            t=j/24
            angle=radians(mix(start,end,t))
            # Six values position the two edges along the flow of the paint.
            a,b,h,bend,stroke,slope=line
            mid=mix(a,b,t)+bend*sin(t*pi)+stroke*sin(2*pi*t)
            radius=.48+h*(sin(pi*t)**slope)
            band=[]
            for k in [-1,-.75,0,.75,1]:
                y=mid+radius*k
                x,z=centres(y)
                ray=Vector((direction*sin(angle),-cos(angle),0))
                hit=cast(point(x,y,z)+2*ray,-ray,.50)
                band.append(hit)
            patches.append(band)
        def inset(p):
            x,z=centres(FLOOR-p.z*UNIT)
            return p-(p-point(x,FLOOR-p.z*UNIT,z)).normalized()*.016
        ribbon(name+str(i),patches,'stripe',inset)


def arm():
    # The gold bell is tilted at the elbow. Its rim, dark trim and underside
    # are single continuous rings around the joint.
    radial('Bicep',[(320,174,-1,24,28),(340,178,-2,34,37),(366,187,-3,38,42),
           (381,192,-4,39,42),(387,194,-4,39.5,43),(397,198,-5,40,43),
           (404,201,-5,39,43),(406,202,-5,38,42),(409,202,-5,36,40),
           (409,202,-5,31,34),(406,201,-5,29,32)],
           'gold stripe amber',.83,28,1,lean=.34,bands=[0,0,0,0,1,0,0,0,2,2])
    round_part('Elbow',(214,421,-4),(32,34,32),'purple')
    drum('Elbow_seat',(202,399,-4),(221,444,-4),26,'plum',3)
    drum('Elbow_axis',(207,422,-13),(212,420,-33),12,'amethyst')


def gauntlet():
    fore=radial('Bracer',[(431,229,-3,42,42),(433,230,-3,48,44),
        (436,231,-3,50,45),(451,234,-1,52,48),(477,242,2,54,51),
        (499,249,5,54,52),(518,254,7,52,51),(529,257,7,51,50),
        (532,257,8,50,49)],'gold',.76,24,1,lean=.38)
    radial('Elbow_cap',[(410,248,3,4,8),(414,250,3,10,20),
           (428,256,3,22,36),(440,260,3,28,43),(448,261,3,29,44),
           (451,262,3,27,43),(454,262,3,25,42)],'gold amber',.82,20,1,
           lean=.46,bands=[0,0,0,0,1,1])
    radial('Cuff',[(512,251,7,51,49),(515,251,7,55,52),(518,252,7,56,54),
           (555,263,13,55,54),(562,265,14,55,54),(565,266,14,54,53),
           (566,266,14,50,49),(566,266,14,43,42),(562,265,14,42,42)],
           'gold amber',.71,24,1,lean=.27,bands=[0,0,0,0,0,0,1,1])
    section_mark(fore,'Bracer_stripe_',lambda y:(242+(y-478)*.29,2+(y-478)*.13),[
        (18,146,(454,472,8.2,9,2,.56)),
        (23,153,(472,490,7.4,8,1.3,.54)),
        (32,151,(489,507,5.8,8,1,.66))])
    # A single purple bow wraps the outside of each wrist. The two short
    # turquoise pins are its hinges, as seen from the palm in episode 18.
    drum('Wrist',(256,543,12),(271,589,16),29,'plum')
    rows=[]
    for j in range(23):
        a=pi*j/22
        rows.append([point(289+(36+x)*sin(a),534-29*sin(a)+y,14+(58+x)*cos(a))
                     for x,y in [(-10,-10),(-4,-16),(6,-16),(12,-10),(12,8),(6,13),(-7,13),(-10,8)]])
    loft('Cuff_bow',rows,'purple',2)
    for side in (-1,1):
        d=14+side*56
        drum('Cuff_hinge_'+str(side),(265,544,d),(292,532,d),9,'jade')
        drum('Cuff_pin_'+str(side),(265,544,d-side*13),(265,544,d+side*9),12,'jade',2)
        drum('Bow_pin_'+str(side),(292,532,d-side*2),(292,532,d+side*18),11,'turq',2)


def hand():
    # Palm frame. U follows the silver grip, P points out through the knuckles.
    # Source close-ups show three fingers, one opposed thumb and one open guard.
    def station(u,p,d):
        return (268-.5878*u+.809*p,604+.809*u+.5878*p,15+d)
    round_part('Palm',station(0,-8,-12),(39,39,30),'gold',.68)
    box('Thenar',station(-4,-21,1),(35,53,40),'amber',9,tilt=36)
    drum('Grip_bar',station(-61,0,10),station(61,0,10),10,'alloy',1.8)
    for i in range(3):
        u=(i-1)*24
        offset=(0,3,-1.5)[i]
        # Common violet joint with two orange armoured segments and a
        # recessed knuckle between them. Tips wrap back towards the palm.
        box('Finger_joint_'+str(i),station(u,8,13),(36,19,44),'plum',5,tilt=36)
        box('Proximal_'+str(i),station(u,21+offset,6),(23,21.5,33),'gold',5.3,tilt=36)
        box('Knuckle_'+str(i),station(u,14+offset,31),(27,22,19),'gold',4.5,tilt=36)
        box('Finger_pad_'+str(i),station(u,10+offset,39),(12,16,5),'purple',2.1,tilt=36)
        box('Fingertip_'+str(i),station(u,-10,27),(18,21,22),'gold',4.8,tilt=36)
    # The thumb folds diagonally over the inside of the fist.
    round_part('Thumb_base',station(-14,-29,17),(16,17,16),'purple',.7)
    box('Thumb_joint',station(-5,-34,29),(24,32,21),'gold',5.5,tilt=10)
    box('Thumb_hinge',station(9,-33,33),(19,18,19),'plum',4,tilt=20)
    box('Thumb_tip',station(19,-28,37),(24,22,23),'gold',6,tilt=-18)
    # A single flat, chamfered silver arch with a clear gap around the hand.
    # The outer hooks are shorter than the two central swept teeth.
    rail=[(-61,0),(-61,17),(-57,31),(-43,51),(-19,61),(19,61),(43,51),
          (57,31),(61,17),(61,0)]
    rows=[]
    for i,(u,p) in enumerate(rail):
        a,b=rail[max(0,i-1)],rail[min(i+1,len(rail)-1)]
        du,dp=b[0]-a[0],b[1]-a[1]
        n=math.hypot(du,dp)
        rows.append([point(*station(u-dp*x/n,p+du*x/n,10+z))
             for x,z in [(-8,-9),(-5,-13),(5,-13),(8,-9),(8,9),(5,13),(-5,13),(-8,9)]])
    loft('Guard',rows,'chrome alloy',1,bands=lambda j,i:int(i in (0,1,2)))
    for i,controls in enumerate([
        [(305,565,24,11,10),(326,563,24,17,13),(352,571,23,15,11),
         (371,590,21,10,8),(381,613,16,.85,.8)],
        [(323,617,24,15,11),(351,633,27,22,15),(365,657,33,20,13),
         (365,688,43,14,10),(357,715,56,7,6),(341,742,75,.75,.8)],
        [(292,647,24,15,11),(309,677,28,21,15),(313,706,37,19,13),
         (306,734,52,13,10),(290,757,71,7,6),(273,771,86,.8,.8)],
        [(241,647,24,10,9),(244,669,24,15,11),(240,692,25,12,9),
         (228,710,30,7,6),(212,721,36,.8,.8)]]):
        feather('Talon_'+str(i),controls)



def thigh():
    drum('Hip_journal',(35,571,2),(107,571,2),47,'amethyst',4)
    drum('Hip_cap',(67,518,0),(94,518,0),19,'jade',4)
    round_part('Hip_joint',(84,578,2),(39,53,49),'amethyst')
    # Raised longitudinal cheek and recessed orange reveal on both faces.
    profile=[(-1,0),(-.96,.45),(-.78,.72),(-.48,.91),(-.15,1),(-.08,1.01),
             (-.044,.955),(.039,.955),(.086,1.03),(.19,1.08),(.60,1.055),(.76,.97),
             (.875,.79),(.965,.48),(1,0)]
    rows=[]
    for x,y,d,w,h in [
            (100,510,1,19,39),(101,511,1,24,46),(102,518,0,31,57),
            (104,540,0,40,69),(109,566,0,48,75),(114,600,0,52,76),
            (119,630,0,49,70),(121,654,0,46,62),(122,669,0,41,55),
            (122,677,0,34,47),(122,679,0,27,37)]:
        loop=[]
        for u,k in profile+[(a,-b) for a,b in reversed(profile[1:-1])]:
            # Shape the inboard relief around the purple hip socket.
            dx=w*u
            inset=max(0,-u)**2*max(0,1-abs(y-562)/68)*21
            loop.append(point(x+dx+inset,y-dx*.19,d+k*h))
        rows.append(loop)
    def shade(j,i):
        return 1 if min(i,27-i) in [5,6,7] else 0
    flank=loft('Haunch',rows,'gold amber',2,bands=shade)
    radial('Hip_flare',[(517,117,0,7,27),(521,122,0,10,33),(544,136,0,17,45),
            (577,148,0,17,50),(606,154,0,16,47),(623,154,0,13,40),
            (631,155,0,11,31)],'gold amber',.79,20,1,lean=-.4,
           bands=[0,0,0,0,0,1])
    round_part('Knee',(124,693,1),(41,33,45),'purple',.75)
    drum('Knee_axis',(85,693,1),(163,693,1),29,'amethyst',4)
    drum('Knee_hub',(98,693,0),(150,693,0),34,'purple',4)
    round_part('Rear_patella',(124,695,-38),(21,27,18),'jade',.8)


def shin():
    # A flared gaiter with a lifted front hem over the three toes.
    # The return at its lower rim exposes a dark lip when seen from below.
    rows=[]
    profile=[
        (703,126,44,47,1,0),(706,126,48,49,1,0),
        (717,128,52,54,0,1),(745,131,54,59,-1,2),
        (777,135,57,63,-3,3),(809,141,63,67,-4,6),
        (842,147,73,75,-5,9),(873,151,83,82,-6,18),
        (898,154,88,87,-6,27),(912,156,90,89,-5,33),
        (919,157,89,88,-5,35),(921,157,85,86,-5,35),
        (921,157,79,80,-5,35),(918,157,74,75,-5,35),
        (907,156,71,72,-5,31),(891,154,68,68,-4,27)]
    for y,x,w,h,d,arch in profile:
        row=[]
        for j in range(32):
            a=tau*j/32
            dx=w*signpow(sin(a),.78)
            co=signpow(cos(a),.72)
            dy=-dx*.16-arch*max(co,0)**2+min(1,arch/36)*max(-co,0)*5
            row.append(point(x+dx,y+dy,d+co*h))
        rows.append(row)
    cover=loft('Greave',rows,'gold amber shadow',2,bands=[0]*11+[1,2,2,2])
    for sign in [1,-1]:
        section_mark(cover,'Tiger_'+str(sign)+'_',lambda y:(126+.145*(y-704),-3),
          [(16,152,(744,781,13.8,19,4,.47)),
           (19,161,(784,825,15.0,21,5,.48)),
           (24,154,(824,883,12.5,8,4,.48))] if sign>0 else [
           (26,152,(722,804,11.6,5,5,.50)),
           (28,146,(761,844,13.7,10,4,.50)),
           (22,149,(824,879,14.6,14,4,.49))],sign)
    radial('Knee_skirt',[(688,92,-3,5,18),(693,91,-3,11,29),(708,89,-4,15,42),
        (732,87,-4,17,43),(758,90,-4,13,31),(772,93,-4,8,19),(776,96,-4,3,9)],
        'gold',.84,20,1,lean=.22)
    radial('Knee_spat',[(680,155,-1,4,15),(689,158,-1,12,26),(710,165,-2,16,36),
        (725,167,-3,15,37),(740,168,-3,11,25)],'gold',.82,20,1,lean=-.37)
    box('Upper_panel',(126,735,54),(57,55,29),'gold',5,tilt=-9,pitch=9,taper=.87)
    box('Recess',(139,802,60),(63,86,23),'amber',6,tilt=-9,pitch=8)
    box('Inset',(139,802,69),(57,80,26),'deep',6,tilt=-9,pitch=8)
    rot=Matrix.Rotation(radians(-9),3,'Y') @ Matrix.Rotation(radians(8),3,'X')
    frame=[]
    for d,w,h in [(74,27,38),(83,27,38),(94,21,32),(95,19,30)]:
        frame.append([point(139,802,75)+rot@Vector((x,75-d,z))/UNIT for x,z in
           [(w-3,h),(-w+3,h),(-w,h-3),(-w,3-h),(3-w,-h),(w-3,-h),(w,3-h),(w,h-3)]])
    loft('Jade_panel',frame,'jade turq',0,bevel=1.1,bands=[0,0,1])
    round_part('Heel_hinge',(156,909,-70),(26,34,19),'jade')
    round_part('Ankle',(156,913,6),(60,56,67),'amethyst')
    drum('Ankle_trim',(155,910,0),(155,927,0),66,'plum',3)


def paw():
    # One continuous three-lobed toe shell. Deep interdigital folds fade
    # into the instep, keeping the floor contact of each toe coplanar.
    centre=155
    yaw=radians(12)
    def local(x,y,z):
        return point(centre+x*1.05*cos(yaw)+z*sin(yaw),y-2.5,z*cos(yaw)-x*1.05*sin(yaw))
    half=[(0,159),(19,159),(36,155),(43,146),(45,126),(46,101),
          (48,127),(52,143),(59,149),(77,144),(98,128),(109,109),
          (113,76),(109,49),(99,20),(84,-2),(57,-24),(19,-35),(0,-36)]
    rows=[]
    for y,w,h,back,fill in [
            (891,.338,.25,8,1),(895,.51,.40,6,1),(904,.66,.53,6,1),
            (917,.77,.663,5,.83),(937,.85,.78,4,.47),(960,.925,.89,3,.13),
            (988,.975,.96,1,.018),(1015,1,.99,1,0),(1026,1,1,0,0),
            (1030,.995,1,0,0),(1032,.993,.997,0,0),
            (1032.5,.993,.976,0,0),(1032.9,.993,.914,0,0),
            (1033,.96,.86,0,0)]:
        r=[]
        for i,(x,f) in enumerate(half):
            z=f+fill*max(0,155-f) if 2<=i<=8 else f
            if i==1: z-=fill*1.35
            # End each crease on the perimeter, then run two support loops
            # around the convex sole so the cap cannot fold into the toes.
            if y>1032 and i<=11:
                z=96-.0016*x*x
            r.append((x*w,z*h-back))
        rows.append([local(x,y,z) for x,z in r]+[local(-x,y,z) for x,z in reversed(r[1:-1])])
    loft('Paw',rows,'violet purple',2,bands=[0]*10+[1,1,1])
    rows=[]
    for v,w,h in [(941,44,32),(947,51,37),(960,54,42),(1016,68,51),
                  (1029,69,52),(1033,67,50),(1033,60,45)]:
        rows.append([local(w*signpow(sin(tau*j/20),.42),v,
                           -46+h*signpow(cos(tau*j/20),.45)) for j in range(20)])
    loft('Heel',rows,'purple',1)
    box('Heel_block',(147,943,-51),(64,36,64),'amethyst',6,yaw=12)
    # Four concentric foot pads on the same contact plane. Coordinates are
    # expressed in the rotated foot frame, as are the tread and heel inserts.
    for i,(x,z,r) in enumerate([(0,113,24),(-69,83,21),(69,83,21),(0,-55,27)]):
        p=local(x,1035.5,z)
        a,b=p.x*UNIT,-p.y*UNIT
        for label,v,s,mat in [('rim',1031.6,1,'shadow'),('ring',1032.3,.89,'alloy'),
                              ('pad',1033,.69,'graphite')]:
            drum('Pad_'+str(i)+'_'+label,(a,1025,b),(a,v,b),r*s,mat,.65)
    for name,outline,low,mat in [
            ('Tread',[(-47,53),(-34,82),(34,82),(47,53),(53,22),(36,-3),
                      (-36,-3),(-53,22)],1032,'violet'),
            ('Tread_inlay',[(-29,67),(29,67),(22,24),(-22,24)],1032.7,'amethyst'),
            ('Heel_inlay',[(-35,-30),(35,-30),(32,-6),(-32,-6)],1032,'amethyst')]:
        loft(name,[[local(x,v+2.5,z) for x,z in outline] for v in (1023,low)],
             mat,0,bevel=1.3)


def back():
    # The silhouette on the back is a sealed ornamental casting. There is
    # no internal mechanism, animation or behaviour.
    box('Dorsal_plate',(0,365,-85),(97,169,45),'plum',11)
    for s in [-1,1]:
        box('Tab_'+str(s),(s*83,360,-90),(40,56,42),'gold',5)
        box('Support_'+str(s),(s*43,379,-105),(16,137,53),'alloy',5)
        drum('Stud_'+str(s),(s*87,363,-94),(s*48,363,-94),11,'alloy',2)
    box('Spine',(0,415,-116),(70,98,54),'alloy',7)
    box('Central_trim',(0,416,-145),(51,70,9),'graphite',3)
    box('Spine_face',(0,416,-150),(45,65,5),'alloy',2)
    # Shallow contrasting circular faces close the bundle at the top.
    for j in range(7):
        x=0 if not j else 21*cos((j-1)*tau/6)
        d=-138+(0 if not j else 21*sin((j-1)*tau/6))
        drum('Fluting_'+str(j),(x,BACK_TOP+2,d),(x,363,d),10.1,'graphite',1.3,24)
        drum('Ring_'+str(j),(x,BACK_TOP,d),(x,BACK_TOP+9,d),10.35,'alloy',.8,24)
        drum('Medallion_'+str(j),(x,BACK_TOP-.4,d),(x,BACK_TOP+1,d),7.6,'stripe',.3,24)
    for i,v in enumerate((BACK_TOP+49,238,350)):
        drum('Clasp_'+str(i),(0,v,-138),(0,v+15,-138),34,'alloy',2.1,40)
    # The lower housing narrows into a visible socket. The paint starts
    # below the ring so the stem can no longer look glued to a flat box.
    radial('Fairing',[(444,0,-125,35,25),(448,0,-126,35,26),
           (461,0,-128,35,26),(470,0,-133,28,24),(477,0,-137,23,22),
           (478,0,-137,22,21)],'alloy',.55,24,1)
    drum('Tail_seat',(0,475,-136),(0,483,-138),19.8,'graphite',1.4)
    round_part('Tail_joint',(0,481,-139),(15,15,15),'shadow',.88)
    drum('Tail_collar',(0,486,-140),(0,495,-142),17,'alloy',1.2)


def tail():
    # Two joined cubic arcs. The weight drops from the mount before the
    # lighter end sweeps sideways, then curls up away from the hind leg.
    knots = [Vector(p) for p in [
        (0,490,-141),(0,574,-157),(64,603,-181),(95,683,-211),
        (126,763,-241),(237,878,-288),(301,794,-332)]]
    path = [knots[0]]
    for start in (0,3):
        a,b,c,d = knots[start:start+4]
        for step in range(1,101):
            t=step/100
            path.append(a*(1-t)**3+b*(3*t*(1-t)**2)+c*(3*t*t*(1-t))+d*t**3)
    # Use distance along the arc, so the painted rings stay even at bends.
    from bisect import bisect_left
    lengths=[0]
    for a,b in zip(path,path[1:]):
        lengths.append(lengths[-1]+(b-a).length)
    def location(t):
        k=max(1,min(len(path)-1,bisect_left(lengths,t*lengths[-1])))
        return path[k-1].lerp(path[k],(t*lengths[-1]-lengths[k-1])/(lengths[k]-lengths[k-1]))
    # Parallel transport prevents twisting of the longitudinal edges when
    # the curve changes direction. Each band shares its loops with the next.
    stations=[(0,14,0)]
    for j in range(1,17):
        t=.914*j/16
        r=14-3.6*sin(t*pi)+1.3*t
        stations.extend([(t-.914/32,r,(j-1)%2),(t,r,(j-1)%2)])
    stations.extend([(.925,15.5,1),(.946,17.2,1),(.961,17.5,1),
                     (.975,16.3,1),(.987,13.6,1),(.996,8,1),(1,2.6,1)])
    rows=[]
    tangent=Vector((0,1,0))
    u=Vector((1,0,0))
    for t,r,_ in stations:
        direction=(location(min(1,t+.003))-location(max(0,t-.003))).normalized()
        u=tangent.rotation_difference(direction) @ u
        tangent=direction
        w=direction.cross(u)
        center=location(t)
        rows.append([point(*(center+u*(r*cos(j*tau/20))+w*(r*sin(j*tau/20)))) for j in range(20)])
    loft('Tail',rows,'gold stripe',2,bands=[s[2] for s in stations[1:]])


def lower():
    group('Pack',(0,355,-84),'Thorax')
    back()
    group('Tail',(0,481,-139),'Pack')
    tail()
    group('L_Thigh',(85,568,0),'Hips')
    thigh()
    group('L_Shin',(124,693,1),'L_Thigh')
    shin()
    group('L_Foot',(155,913,5),'L_Shin')
    paw()


def check_and_export(s):
    from types import SimpleNamespace
    h6.parts=SimpleNamespace(objects=PARTS)
    h6.ARGS=[]
    report=h6.audit()
    errors=[x for x in report if x['open_or_nonmanifold'] or x['degenerate'] or
            x['self_intersections'] or x['volume']<=0]
    print('Evaluated',len(report),'parts, faults:',len(errors),flush=True)
    for bad in errors:
        if '_R_' not in bad['name']: print(bad,flush=True)
    data=dict(revision='Humanoid H6.2',visual_approval=False,meshes=len(report),
              triangles=sum(item['triangles'] for item in report),
              groups=len(GROUPS),audit=report,center=[0,CENTER.z,0],angles=VIEWS,
              span=SPAN,reference=REF,head='assets/blender/menghu-head-h6.blend')
    print(data['triangles'],'triangles',flush=True)
    WORK.mkdir(exist_ok=True,parents=True)
    (WORK/'audit.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    if 'export' not in ARGS:
        return
    if errors:
        raise RuntimeError('Repair cages before export.')
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/'models').mkdir(exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in assembly.all_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=GROUPS['Root']
    bpy.ops.export_scene.gltf(filepath=str(OUT/'models/humanoid.glb'),export_format='GLB',
        use_selection=True,export_apply=True,export_cameras=False,export_lights=False,
        export_extras=False,export_animations=False,export_texcoords=False,export_materials='EXPORT')
    bpy.ops.object.select_all(action='DESELECT')
    s.camera=h6.cameras['three_quarter']
    s.render.filepath='//../../docs/model-review/humanoid-h6/renders/three_quarter.png'
    s['Reference']=REF
    s['Revision']='Humanoid H6.2'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_location=CENTER
                space.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion()
                space.region_3d.view_distance=17.5
                space.region_3d.view_perspective='ORTHO'
                space.overlay.show_overlays=False
                space.shading.color_type='MATERIAL'
                space.shading.type='MATERIAL'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/blender/menghu-humanoid-h6.blend'),compress=True)
    (OUT/'build-report.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')


def mirror_side():
    for tag in list(GROUPS):
        if not tag.startswith('L_'):
            continue
        parent=GROUPS[tag].parent.name[4:]
        if parent.startswith('L_'):
            parent='R_'+parent[2:]
        anchor=reflected(GROUPS[tag].matrix_world.translation)
        target=group('R_'+tag[2:],(anchor.x*UNIT,FLOOR-anchor.z*UNIT,-anchor.y*UNIT),parent)
        for src in list(GROUPS[tag].children):
            if src.type!='MESH':
                continue
            o=src.copy()
            o.name=src.name.replace('MH6_L_','MH6_R_')
            o.data=src.data.copy()
            o.data.transform(Matrix.Diagonal((-1,1,1,1)))
            o.data.flip_normals()
            o.parent=target
            target.users_collection[0].objects.link(o)
            PARTS.append(o)


def stage():
    # Reuse the portrait lighting and colour management at the new scale.
    h6.VIEWS=VIEWS
    h6.CENTER=CENTER
    h6.cameras={}
    s=h6.studio()
    for node in s.world.node_tree.nodes:
        if node.type=='MIX_RGB':
            node.inputs[1].default_value=(.135,.144,.173,1)
    s.name='猛虎王 | 人形 H6.2'
    for o in s.objects:
        if o.type=='LIGHT':
            o.location=CENTER+(o.location-CENTER)*4.2
            # Animation frames have small bright highlights on orange plates,
            # softer purple paint and comparatively matte shoulder shells.
            key=o.name=='Key'
            o.data.energy*=4.2**2*(1.18 if key else .45 if 'strip' in o.name or o.name=='Softbox' else .86)
            o.data.size*=4.2*(.48 if key else .82)
            o.data.size_y*=4.2*(.46 if key else .68)
        elif o.type=='CAMERA':
            o.location=CENTER+(o.location-CENTER)*3.2
            o.data.ortho_scale=SPAN
    close=h6.cameras['bust']
    close.data.ortho_scale=5.45
    close.location+=point(0,345,25)-CENTER
    for name,target,height in [('hand',(284,600,25),3.8),('mount',(0,458,-127),3.15)]:
        detail=h6.cameras[name]
        detail.data.ortho_scale=height
        detail.location+=point(*target)-CENTER
    s.cycles.samples=4 if DRAFT else 10
    s.cycles.adaptive_threshold=.052
    s.cycles.max_bounces=4
    s.render.resolution_x=792 if DRAFT else 1320
    s.render.resolution_y=960 if DRAFT else 1600
    # A matte ground with true contact occlusion, fading to the same cool
    # backdrop as the world. It is excluded from all model exports.
    stage_col=s.camera.users_collection[0]
    material=h6.material('Studio | Ground',(.81,.84,.88),0,1)
    nt=material.node_tree
    nt.nodes.clear()
    def node(t):
        return nt.nodes.new('ShaderNode'+t)
    emit=node('Emission')
    ao=node('AmbientOcclusion')
    ao.inputs['Distance'].default_value=1.32
    ao.samples=6
    dist=node('VectorMath')
    dist.operation='DISTANCE'
    dist.inputs[1].default_value=(.5,.46,0)
    nt.links.new(node('TexCoord').outputs['Window'],dist.inputs[0])
    fade=node('ValToRGB')
    fade.color_ramp.elements[0].color=(1.06,1.132,1.23,1)
    fade.color_ramp.elements[1].color=(.67,.79,.96,1)
    fade.color_ramp.elements[1].position=.78
    nt.links.new(dist.outputs['Value'],fade.inputs[0])
    nt.links.new(fade.outputs[0],emit.inputs[0])
    nt.links.new(ao.outputs['AO'],emit.inputs[1])
    nt.links.new(emit.outputs[0],node('OutputMaterial').inputs['Surface'])
    floor=bpy.data.meshes.new('Studio floor')
    floor.from_pydata([(x*250,y*250,-.004) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]],[],[(0,1,2,3)])
    backdrop=bpy.data.objects.new('Studio floor',floor)
    stage_col.objects.link(backdrop)
    floor.materials.append(material)
    backdrop.visible_diffuse=backdrop.visible_glossy=backdrop.visible_shadow=False
    backdrop.hide_set(True)
    return s,backdrop


def render(s,backdrop,view):
    path=(WORK/'figure' if DRAFT else OUT/'renders')/(view+'.png')
    path.parent.mkdir(exist_ok=True,parents=True)
    s.camera=h6.cameras[view]
    backdrop.hide_render=VIEWS[view][1]<=0 or view in ('clay','bust')
    if view=='clay':
        s.view_layers[0].material_override=h6.material('Stone',(.4,.41,.435),.10,.51)
    s.render.filepath=str(path)
    try:
        bpy.ops.render.render(write_still=True)
    finally:
        s.view_layers[0].material_override=None
        backdrop.hide_render=False


def main():
    global assembly
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assembly=bpy.data.collections.new('Meng Hu Wang | Humanoid H6')
    bpy.context.scene.collection.children.link(assembly)
    palette()
    group('Root',(0,FLOOR,0))
    group('Hips',(0,565,0),'Root')
    pelvis()
    group('Thorax',(0,518,0),'Hips')
    surround=breastplate()
    head()
    group('L_Rib',(0,360,0),'Thorax')
    flank_details(surround)
    group('L_Shoulder',(170,348,0),'Thorax')
    shoulder()
    group('L_Arm',(181,348,0),'Thorax')
    arm()
    group('L_Forearm',(214,421,-4),'L_Arm')
    gauntlet()
    group('L_Hand',(262,560,15),'L_Forearm')
    hand()
    lower()
    mirror_side()
    s,backdrop=stage()
    bpy.context.view_layer.update()
    print('Figure assembled',len(PARTS),'meshes',flush=True)
    if 'audit' in ARGS or 'export' in ARGS:
        check_and_export(s)
    for view in VIEWS:
        if view in ARGS or 'all' in ARGS:
            render(s,backdrop,view)


if __name__=='__main__':
    main()
