# Step A: Earth + Blue + Gold glyphs (no data ink). ESCAPADE Blue burn plate. Run: blender -b -P buildA.py
# Frame: Earth-centred ecliptic J2000, 1 Blender unit = 1000 km.
import bpy, math, json, os
from mathutils import Vector, Matrix
D=os.path.dirname(os.path.abspath(__file__)); S=D+'/src/'
# --- Epoch 2026-11-07 10:00:00 UTC (UT1~UTC, |dUT1|<0.1s -> <0.0004 deg)
JD=2461351.916666667  # Horizons JD at 10:00 (TDB label; TDB-UTC=69.2s -> 0.29 deg of Earth spin; we use UT for GMST)
JD_UT=2461351.916666667
T=(JD_UT-2451545.0)/36525.0
# IAU 1982 GMST (Meeus 12.4), degrees
gmst=(280.46061837+360.98564736629*(JD_UT-2451545.0)+0.000387933*T*T-T**3/38710000.0)%360.0
eps=math.radians(23.4392911)  # J2000 mean obliquity (IAU 1976 = 84381.448")
# Earth-fixed -> equatorial J2000 (ignores precession/nutation of date ~0.37 deg, polar motion)
Rz=Matrix.Rotation(math.radians(gmst),4,'Z')
# equatorial -> ecliptic: rotate about X by -eps
Rx=Matrix.Rotation(-eps,4,'X')
R=Rx@Rz
# --- Sun direction from src/hz_10.txt (Earth->Sun, ecliptic J2000, km, 10:00 TDB)
sun=Vector((-1.055093067787681E+08,-1.041669005502461E+08,6.714411480911076E+03)).normalized()
blue=Vector((269.8,-7957.4,-1110.8)); gold=Vector((92106,353143,-5109))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=96
sc.render.resolution_x=3840; sc.render.resolution_y=2160
sc.view_settings.view_transform='Standard'
w=bpy.data.worlds.new('W'); sc.world=w; w.use_nodes=True
w.node_tree.nodes['Background'].inputs[1].default_value=0.0
# Earth (WGS84 mean radius sphere 6371 km; oblateness omitted)
bpy.ops.mesh.primitive_uv_sphere_add(segments=256,ring_count=128,radius=6.371)
E=bpy.context.object; bpy.ops.object.shade_smooth(); E.matrix_world=R
m=bpy.data.materials.new('Earth'); m.use_nodes=True; E.data.materials.append(m)
nt=m.node_tree; N=nt.nodes; L=nt.links; N.clear()
tc=N.new('ShaderNodeTexCoord'); sep=N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'],sep.inputs[0])
nrm=N.new('ShaderNodeVectorMath'); nrm.operation='NORMALIZE'; L.new(tc.outputs['Object'],nrm.inputs[0])
sep2=N.new('ShaderNodeSeparateXYZ'); L.new(nrm.outputs[0],sep2.inputs[0])
def mth(op,a,b=None,v=None):
    n=N.new('ShaderNodeMath'); n.operation=op
    for i,x in enumerate((a,b)):
        if x is None: continue
        if isinstance(x,(int,float)): n.inputs[i].default_value=x
        else: L.new(x,n.inputs[i])
    return n.outputs[0]
lon=mth('ARCTAN2',sep2.outputs['Y'],sep2.outputs['X'])   # east longitude, rad (x=Greenwich)
lat=mth('ARCSINE',sep2.outputs['Z'])
u=mth('ADD',mth('DIVIDE',lon,2*math.pi),0.5)
v=mth('ADD',mth('DIVIDE',lat,math.pi),0.5)
cmb=N.new('ShaderNodeCombineXYZ'); L.new(u,cmb.inputs[0]); L.new(v,cmb.inputs[1])
def img(f):
    t=N.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(S+f); t.interpolation='Cubic'; t.extension='EXTEND'
    L.new(cmb.outputs[0],t.inputs[0]); return t
day=img('earth_day_bluemarble_8192.jpg'); night=img('earth_night_13500.jpg')
bs=N.new('ShaderNodeBsdfPrincipled'); L.new(day.outputs[0],bs.inputs['Base Color']); bs.inputs['Roughness'].default_value=0.8
bs.inputs['Specular IOR Level'].default_value=0.2
# night mask: world normal . sun ; lights fade in past terminator
geo=N.new('ShaderNodeNewGeometry'); dp=N.new('ShaderNodeVectorMath'); dp.operation='DOT_PRODUCT'
L.new(geo.outputs['Normal'],dp.inputs[0]); dp.inputs[1].default_value=sun
mr=N.new('ShaderNodeMapRange'); mr.interpolation_type='SMOOTHSTEP'
L.new(dp.outputs['Value'],mr.inputs[0]); mr.inputs[1].default_value=-0.12; mr.inputs[2].default_value=0.0
mr.inputs[3].default_value=1; mr.inputs[4].default_value=0
em=N.new('ShaderNodeEmission'); L.new(night.outputs[0],em.inputs[0]); L.new(mr.outputs[0],em.inputs[1])
ad=N.new('ShaderNodeAddShader'); L.new(bs.outputs[0],ad.inputs[0]); L.new(em.outputs[0],ad.inputs[1])
out=N.new('ShaderNodeOutputMaterial'); L.new(ad.outputs[0],out.inputs[0])
# Sun lamp along real Sun direction
ld=bpy.data.lights.new('Sun','SUN'); ld.energy=4.0; ld.angle=math.radians(0.53)
lo=bpy.data.objects.new('Sun',ld); sc.collection.objects.link(lo)
lo.rotation_euler=(-sun).to_track_quat('-Z','Y').to_euler()
# Camera: perpendicular to Blue's radius, biased sunward; Blue "up"
bh=blue.normalized(); p=(sun-sun.dot(bh)*bh).normalized()
dist=float(os.environ.get('DIST','20.0'))  # camera distance from Earth centre, 1000 km
cpos=p*dist
fwd=-p; up=(bh-bh.dot(fwd)*fwd).normalized()
right=fwd.cross(up)
rot=Matrix((right,up,-fwd)).transposed()
cd=bpy.data.cameras.new('Cam'); cd.sensor_fit='VERTICAL'; vfov=2*math.atan(float(os.environ.get('HH','5.75'))/dist); cd.shift_y=float(os.environ.get('SHY','0.283')); cd.angle_y=vfov
cd.clip_start=1; cd.clip_end=2000
co=bpy.data.objects.new('Cam',cd); sc.collection.objects.link(co); sc.camera=co
co.matrix_world=Matrix.Translation(cpos)@rot.to_4x4()
bpy.context.view_layer.update()
from bpy_extras.object_utils import world_to_camera_view
def px(vk):
    q=world_to_camera_view(sc,co,vk/1000.0); return [round(q.x*3840,1),round((1-q.y)*2160,1),round(q.z*1000,1)]
gd=(gold/1000.0-cpos).normalized(); g2=[gd.dot(right),gd.dot(up)]
info=dict(frame='Earth-centred ecliptic J2000, Blender unit=1000 km',epoch_utc='2026-11-07T10:00:00Z',
 camera_position_km=[round(c*1000,1) for c in cpos],camera_forward=[round(c,6) for c in fwd],camera_up=[round(c,6) for c in up],
 camera_right=[round(c,6) for c in right],vertical_fov_deg=round(math.degrees(vfov),4),
 horizontal_fov_deg=round(math.degrees(2*math.atan(math.tan(vfov/2)*16/9)),4),sensor_fit='VERTICAL',resolution=[3840,2160],
 clip_km=[1000,2000000],gmst_deg=round(gmst,4),obliquity_deg=23.4392911,earth_radius_km=6371,
 earth_matrix='Rx(-eps) @ Rz(GMST): Earth-fixed -> ecliptic J2000',sun_unit=[round(c,6) for c in sun],
 phase_angle_deg=round(math.degrees(math.acos(p.dot(sun))),2),
 blue_pixel_xy_depthkm=px(blue),earth_centre_pixel=px(Vector((0,0,0))),
 gold_pixel_xy_depthkm=px(gold),gold_screen_direction_right_up=[round(g2[0],4),round(g2[1],4)])
# subsolar & sub-camera lon/lat checks
Ri=R.inverted()
for k,vv in (('subsolar',sun),('subcamera',p)):
    f=(Ri.to_3x3()@vv); info[k+'_lon_lat_deg']=[round(math.degrees(math.atan2(f.y,f.x)),2),round(math.degrees(math.asin(f.z)),2)]
json.dump(info,open(D+'/camera.json','w'),indent=1); print(json.dumps(info,indent=1))
# ---- Marker glyphs (enlarged, emissive, no text). Blue: sphere at true position. Gold: diamond at frame edge along true screen direction.
def emis(name,rgb,strength=1.0):
    mm=bpy.data.materials.new(name); mm.use_nodes=True; n=mm.node_tree.nodes; n.clear()
    e=n.new('ShaderNodeEmission'); e.inputs[0].default_value=(*rgb,1); e.inputs[1].default_value=strength
    o=n.new('ShaderNodeOutputMaterial'); mm.node_tree.links.new(e.outputs[0],o.inputs[0]); return mm
def pxsize(depth,npx): return npx*2*depth*math.tan(vfov/2)/2160.0
bb=blue/1000.0; db=(bb-cpos).dot(fwd)
bpy.ops.mesh.primitive_uv_sphere_add(radius=pxsize(db,22),location=bb); B=bpy.context.object; B.name='BlueGlyph'
B.data.materials.append(emis('Blue',(0.18,0.55,1.0)))
bpy.ops.mesh.primitive_torus_add(major_radius=pxsize(db,44),minor_radius=pxsize(db,4),location=bb)
T=bpy.context.object; T.name='BlueRing'; T.rotation_euler=rot.to_euler(); T.data.materials.append(emis('Blue2',(0.18,0.55,1.0)))
# Gold: find frame-edge point along screen ray from Earth-centre pixel toward Gold's projected direction
ec=world_to_camera_view(sc,co,Vector((0,0,0))); gc=world_to_camera_view(sc,co,gold/1000.0)
dx=(gc.x-ec.x)*3840; dy=(gc.y-ec.y)*2160; m_=90
ts=[]
if dx>0: ts.append((3840-m_-ec.x*3840)/dx)
if dx<0: ts.append((m_-ec.x*3840)/dx)
if dy>0: ts.append((2160-m_-ec.y*2160)/dy)
if dy<0: ts.append((m_-ec.y*2160)/dy)
t=min(t for t in ts if t>0); gx=ec.x*3840+t*dx; gy=ec.y*2160+t*dy   # pixel, y up
gdepth=db*0.5
# un-project pixel (gx,gy) at depth gdepth (accounts for shift_y)
hh=math.tan(vfov/2)*gdepth; hw=hh*16/9
sx=(gx/3840-0.5)*2*hw; sy=(gy/2160-0.5)*2*hh+cd.shift_y*2*hh
gpos=cpos+fwd*gdepth+right*sx+up*sy
bpy.ops.mesh.primitive_cone_add(vertices=4,radius1=pxsize(gdepth,46),depth=pxsize(gdepth,1),location=gpos)
G=bpy.context.object; G.name='GoldGlyph'
G.matrix_world=Matrix.Translation(gpos)@rot.to_4x4()
G.data.materials.append(emis('Gold',(1.0,0.72,0.15)))
bpy.context.view_layer.update()
info['blue_glyph_pixel']=px(blue); info['gold_glyph_pixel_xy']=[round(gx,1),round(2160-gy,1)]
info['earth_limb_note']='see notes_A.md'
info['dist_km']=dist*1000; info['shift_y']=cd.shift_y
json.dump(info,open(D+'/camera.json','w'),indent=1); print(json.dumps(info,indent=1))
sc.render.filepath=D+'/A_base_3840x2160.png'
if os.environ.get('NORENDER')!='1': bpy.ops.render.render(write_still=True)
