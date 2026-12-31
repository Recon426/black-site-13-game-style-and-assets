# Rewrites every file in scenes/. Changes made by hand in Godot are lost, so commit first.
import sys,math,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bb,numpy as np
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/'
def f(x):
    x=round(float(x),5);x=0.0 if x==0 else x
    return f'{x:g}'
def ry(d):a=math.radians(d);c,s=math.cos(a),math.sin(a);return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def rx(d):a=math.radians(d);c,s=math.cos(a),math.sin(a);return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def T(p,R=None,s=1):
    R=(np.eye(3) if R is None else R)*s
    return 'Transform3D('+', '.join(f(v) for v in[*R.flatten(),*p])+')'
class Scene:
    def __init__(s):s.ext={};s.sub=[];s.n=[];s.names=set()
    def e(s,path,typ=None):
        typ=typ or {'glb':'PackedScene','gltf':'PackedScene','tscn':'PackedScene','gd':'Script','png':'Texture2D','jpg':'Texture2D','exr':'Texture2D','ogg':'AudioStream','wav':'AudioStream','tres':'Material'}[path.split('.')[-1]]
        assert os.path.exists(P+path) or path.endswith('.tscn'),path
        s.ext.setdefault(path,(typ,str(len(s.ext)+1)));return f'ExtResource("{s.ext[path][1]}")'
    def r(s,typ,**k):
        i=f'{typ}_{len(s.sub)+1}';s.sub.append((typ,i,k));return f'SubResource("{i}")'
    def node(s,name,typ,parent='.',inst=None,groups=None,**k):
        b=name;c=2
        while (parent,name) in s.names:name=f'{b}{c}';c+=1
        s.names.add((parent,name));s.n.append((name,typ,parent,inst,k));return name if parent=='.' else parent+'/'+name
    def write(s,path):
        o=[f'[gd_scene load_steps={len(s.ext)+len(s.sub)+1} format=3]\n']
        o+=[f'[ext_resource type="{t}" path="res://{p}" id="{i}"]' for p,(t,i) in s.ext.items()]+['']
        for t,i,k in s.sub:o+=[f'[sub_resource type="{t}" id="{i}"]']+[f'{a} = {v}' for a,v in k.items()]+['']
        for j,(n,t,p,inst,k) in enumerate(s.n):
            h=f'[node name="{n}"'+(f' type="{t}"' if not inst else '')+(f' parent="{p}"' if j else '')+(f' instance={inst}' if inst else '')+']'
            o+=[h]+[f'{a} = {v}' for a,v in k.items()]+['']
        open(P+path,'w').write('\n'.join(o))
V=lambda x,y,z:f'Vector3({f(x)}, {f(y)}, {f(z)})'
C=lambda r,g,b,a=1:f'Color({f(r)}, {f(g)}, {f(b)}, {f(a)})'
A='assets/'
# ---------------- player
s=Scene();s.node('Player','CharacterBody3D',script=s.e('scripts/player.gd'),collision_layer=2,collision_mask=5)
s.node('Collision','CollisionShape3D',transform=T((0,.9,0)),shape=s.r('CapsuleShape3D',radius=.35,height=1.8))
s.node('Head','Node3D',transform=T((0,1.65,0)));s.node('Camera','Camera3D','Head',current='true',fov=75.0,near=.04,far=80.0)
s.node('Flashlight','SpotLight3D','Head/Camera',transform=T((.05,-.1,-.15)),light_color=C(1,.95,.85),light_energy=8.0,light_volumetric_fog_energy=.6,shadow_enabled='true',shadow_bias=.03,spot_range=24.0,spot_attenuation=.9,spot_angle=27.0,spot_angle_attenuation=1.4)
s.node('Weapon','Node3D','Head/Camera')
s.node('Arms',None,'Head/Camera/Weapon',inst=s.e(A+'player/arms/fps_hands.glb'))
s.node('ArmFill','OmniLight3D','Head/Camera',transform=T((0,.2,0)),light_color=C(.8,.88,1),light_energy=.3,light_specular=.2,light_cull_mask=2,omni_range=1.6)
s.node('Muzzle','Node3D','Head/Camera/Weapon',transform=T((.11,-.068,-.518)))
s.node('Light','OmniLight3D','Head/Camera/Weapon/Muzzle',visible='false',light_color=C(1,.75,.4),light_energy=1.0,omni_range=7.0)
_mz=s.e(A+'vfx/particles/muzzle_01.png');s.node('Sprite','Sprite3D','Head/Camera/Weapon/Muzzle',visible='false',pixel_size=.0004,texture=_mz,material_override=s.r('StandardMaterial3D',transparency=1,blend_mode=1,shading_mode=0,albedo_color=C(1,.8,.5),albedo_texture=_mz))
s.node('ShotAudio','AudioStreamPlayer',volume_db=-4.0);s.node('StepAudio','AudioStreamPlayer',bus='"World"',volume_db=-12.0);s.node('MiscAudio','AudioStreamPlayer',bus='"World"',volume_db=-8.0);s.node('PistolAudio','AudioStreamPlayer',bus='"World"',stream=s.r('AudioStreamPolyphonic',polyphony=8),volume_db=-4.0)
s.node('HUD','CanvasLayer',script=s.e('scripts/hud.gd'));s.write('scenes/player.tscn')
# ---------------- ghoul
s=Scene();s.node('Ghoul','CharacterBody3D',script=s.e('scripts/ghoul.gd'),collision_layer=4,collision_mask=7)
s.node('Model',None,inst=s.e(A+'enemies/thin_zombie/thin_zombie.glb'))
s.node('Collision','CollisionShape3D',transform=T((0,.9,0)),shape=s.r('CapsuleShape3D',radius=.32,height=1.8))
s.node('Agent','NavigationAgent3D',path_desired_distance=.4,target_desired_distance=.8,path_max_distance=1.5)
s.node('Voice','AudioStreamPlayer3D',bus='"World"',transform=T((0,1.6,0)),unit_size=5.0,max_distance=35.0);s.write('scenes/ghoul.tscn')
# ---------------- the operative, seen from outside
s=Scene();s.node('Operative','Node3D',script=s.e('scripts/operative.gd'));s.node('Model',None,inst=s.e(A+'player/operative/operative.glb'));s.write('scenes/operative.tscn')
# ---------------- door
s=Scene();s.node('Door','AnimatableBody3D',script=s.e('scripts/door.gd'),sync_to_physics='false')
s.node('Model',None,inst=s.e(A+'environment/corridor_kit/door.glb'));s.node('Collision','CollisionShape3D',transform=T((.49,1.08,0)),shape=s.r('BoxShape3D',size=V(.98,2.16,.12)))
s.node('Audio','AudioStreamPlayer3D',bus='"World"',transform=T((.5,1.1,0)),unit_size=6.0);s.write('scenes/door.tscn')
# ---------------- pickups
for n,m,k,a,b in(('ammo_pickup','pickups/ammo_box/ammo_box.gltf',0,14,(.16,.22,.32)),('medical_pickup','pickups/medical_box/medical_box.gltf',1,50,(.54,.14,.38))):
    s=Scene();s.node(n.title().replace('_',''),'StaticBody3D',script=s.e('scripts/pickup.gd'),kind=k,amount=a);s.node('Model',None,inst=s.e(A+m));s.node('Collision','CollisionShape3D',transform=T((0,b[1]/2,0)),shape=s.r('BoxShape3D',size=V(*b)));s.write(f'scenes/{n}.tscn')
# ---------------- corridor
s=Scene()
# metal and wet surfaces reflect a picture of the corridor, made by tools/capture_reflections.gd; the background itself stays black
sky=s.r('Sky',sky_material=s.r('PanoramaSkyMaterial',panorama=s.e(A+'environment/reflections/corridor.exr')),radiance_size=2)
env=s.r('Environment',sky=sky,reflected_light_source=2,background_mode=1,background_color=C(.004,.005,.006),ambient_light_source=2,ambient_light_color=C(.42,.5,.56),ambient_light_energy=.12,tonemap_mode=3,ssao_enabled='true',ssao_radius=.8,ssao_intensity=2.0,glow_enabled='true',glow_intensity=.5,volumetric_fog_enabled='true',volumetric_fog_density=.018,volumetric_fog_albedo=C(.75,.8,.82),volumetric_fog_length=36.0)
s.node('TestCorridor','Node3D',script=s.e('scripts/test_corridor.gd'));s.node('Environment','WorldEnvironment',environment=env)
nm=s.r('NavigationMesh',geometry_parsed_geometry_type=1,cell_size=.1,cell_height=.1,agent_height=1.8,agent_radius=.3,agent_max_climb=.2)
s.node('Level','NavigationRegion3D',navigation_mesh=nm)
BOX=[]
def col(parent,size,at,key):
    s.node('Collision','CollisionShape3D',parent,transform=T(at),shape=s.r('BoxShape3D',size=V(*size)))
def piece(name,model,p,rot=0,boxes=None,grp='Level/Structure'):
    R=ry(rot);b=s.node(name,'StaticBody3D',grp,transform=T(p,R));s.node('Model',None,b,inst=s.e(A+model))
    if boxes is None:
        lo,hi=bb.bounds(bb.A+model);boxes=[(hi-lo,(hi+lo)/2)]
    for sz,at in boxes:
        col(b,sz,at,None);w=R@np.array(at)+np.array(p);h=np.abs(R)@(np.array(sz)/2);BOX.append((name,w-h,w+h))
K='environment/corridor_kit/'
s.node('Structure','Node3D','Level');s.node('Props','Node3D','Level')
FL=[((4,.1,4),(0,-.05,0))];CE=[((4,.1,4),(0,.05,0))];WA=[((4,3.6,.2),(0,1.8,0))]
cells=[(0,-2-4*i) for i in range(5)]+[(x,z) for z in(-22,-26,-30) for x in(-4,0,4)]
for x,z in cells:piece('Floor',K+'floor_4x4.glb',(x,0,z),0,FL);piece('Ceiling',K+'ceiling_4x4.glb',(x,3.6,z),0,CE)
W=lambda x,z,r:piece('Wall',K+'wall.glb',(x,0,z),r,WA)
W(0,.1,180)
for i in range(5):W(-2.1,-2-4*i,90);W(2.1,-2-4*i,-90)
piece('WallDoor',K+'wall_door.glb',(0,0,-12),0,[((1.45,3.6,.2),(-1.275,1.8,0)),((1.45,3.6,.2),(1.275,1.8,0)),((1.1,1.4,.2),(0,2.9,0))])
for x in(-4.1,4.1):W(x,-19.9,180)
for z in(-22,-26,-30):W(-6.1,z,90);W(6.1,z,-90)
for x in(-4,0,4):W(x,-32.1,0)
G='Level/Props'
def deco(name,model,p,rot=0,R=None):s.node(name,None,G,inst=s.e(A+model),transform=T(p,ry(rot) if R is None else R))
pr=lambda n,m,p,r=0:piece(n,m,p,r,None,G)
# corridor dressing
for z in(-2,-6,-10,-14,-18):deco('WallPipes',K+'wallpipes.glb',(-1.93,2.75,z),90)
pr('HospitalBed','props/medical_lab/hospital_bed/hospital_bed.glb',(1.38,0,-6.5),4)
pr('Wheelchair','props/medical_lab/wheelchair_01/wheelchair_01.gltf',(-1.3,0,-9.6),130)
pr('Barrel','props/facility/barrel_03/barrel_03.gltf',(-1.6,0,-3.2));pr('GasCylinder','props/facility/gas_cylinder/gas_cylinder.glb',(-1.75,0,-4))
pr('UtilityBox','environment/industrial/utility_box_01/utility_box_01.gltf',(1.76,0,-2.2),-90)
deco('ElectricBox','props/facility/electric_box/electric_box.glb',(1.93,1.1,-3.6),-90)
pr('Trolley','props/medical_lab/hospital_bed/hospital_bed.glb' if 0 else 'props/facility/medical_trolley/medical_trolley.glb',(-1.65,0,-15))
pr('Locker','props/facility/security_locker/security_locker.glb',(1.7,0,-14.2),-90);pr('Locker','props/facility/security_locker/security_locker.glb',(1.7,0,-14.85),-90)
# containment room
pr('PressureTank','environment/industrial/pressure_tank_2/pressure_tank_2.glb',(-4.9,0,-31));pr('PressureTank','environment/industrial/pressure_tank_2/pressure_tank_2.glb',(-3.2,0,-31))
pr('SphereTank','environment/industrial/industrial_tank_sphere/industrial_tank_sphere.glb',(4.2,0,-30.3));pr('ControlTerminal','environment/industrial/industrial_control_terminal/industrial_control_terminal.glb',(0,0,-31.45))
pr('Desk','props/facility/metal_office_desk/metal_office_desk.gltf',(-5.4,0,-25),90);deco('Terminal','props/facility/crt_terminal/crt_terminal.glb',(-5.45,.79,-25.3),80);deco('Microscope','props/medical_lab/industrial_microscope/industrial_microscope.gltf',(-5.4,.79,-24.5),110)
pr('Shelving','props/facility/metal_shelving/metal_shelving.glb',(5.4,0,-23),90);pr('Crate','props/facility/old_military_crate/old_military_crate.gltf',(4.6,0,-26),20);pr('Generator','environment/industrial/portable_generator/portable_generator.gltf',(5.3,0,-27.6),-80)
pr('Barrel','props/facility/barrel_03/barrel_03.gltf',(-5.4,0,-21));pr('Barrel','props/facility/barrel_03/barrel_03.gltf',(-4.7,0,-20.6),40)
# lights
s.node('Lights','Node3D')
fl=s.e('scripts/flicker_light.gd')
def lamp(x,z,rot=0,on=1,flick=0,sh=0):
    s.node('Lamp',None,'Lights',inst=s.e(A+K+'lamp_1.glb'),transform=T((x,2.52,z),ry(rot)))
    if on:s.node('Light','OmniLight3D','Lights',transform=T((x,2.4,z)),light_color=C(.8,.95,.9),light_energy=on,omni_range=7.5,omni_attenuation=1.3,**({'shadow_enabled':'true'} if sh else {}),**({'script':fl} if flick else {}))
lamp(0,-3,0,1.3,0,1);lamp(0,-9,0,1.0,1,1);lamp(0,-15,0,.8,1,1);lamp(0,-19,0,0);lamp(-3,-26,90,.9,1,1);lamp(3,-26,90,0)
s.node('Emergency','OmniLight3D','Lights',transform=T((0,2.9,-31.2)),light_color=C(1,.12,.06),light_energy=1.6,omni_range=8.0)
# decals
s.node('Decals','Node3D')
def decal(name,tex,p,n,size,rot=0,mod=None):
    n=np.array(n,float)
    if abs(n[1])>.9:B=ry(rot)
    else:z=np.array([0,-1.,0]);x=np.cross(n,z);B=np.stack([x,n,z],1)
    k=dict(transform=T(p,B),size=V(*size),texture_albedo=s.e(A+tex))
    b=tex[:-4].removesuffix('_albedo');k['texture_normal']=s.e(A+b+'_normal.png');k['texture_orm']=s.e(A+b+'_orm.png')      # made by build_pbr.py
    if mod:k['modulate']=mod
    s.node(name,'Decal','Decals',**k)
BL=C(.2,.008,.006);DK=C(.1,.006,.005)
S='decals/splatter_white/'
decal('BloodFloor',S+'brush010.png',(.3,0,-7.6),(0,1,0),(1.5,.3,1.5),30,mod=BL);decal('BloodFloor',S+'brush022.png',(0,0,-11),(0,1,0),(1.3,.3,1.6),80,mod=DK)
decal('BloodFloor',S+'brush035.png',(.2,0,-16.5),(0,1,0),(1.8,.3,1.8),10,mod=BL);decal('BloodFloor',S+'brush010.png',(-1,0,-26.5),(0,1,0),(2.6,.3,2.6),200,mod=DK)
decal('BloodWall',S+'brush022.png',(-2,1.3,-7.5),(1,0,0),(1.4,.3,1.4),mod=BL);decal('BloodWall',S+'brush035.png',(2,1.2,-17),(-1,0,0),(1.5,.3,1.5),mod=DK)
for l,p,n in(('leaking004',(-2,2.2,-5),(1,0,0)),('leaking007',(2,2.3,-10),(-1,0,0)),('leaking004',(2,2.3,-16),(-1,0,0)),('leaking007',(-1.5,2.4,-32),(0,0,1)),('leaking004',(-6,2.3,-28),(1,0,0))):
    d=f'decals/leaks/{l}/{l}_';decal('Leak',d+'albedo.png',p,n,(1.6,.3,2.2))
decal('Sign','decals/signs/sign001/sign001_albedo.png',(1.25,1.75,-11.9),(0,0,1),(.45,.2,.45))
# interactive
s.node('Door',None,inst=s.e('scenes/door.tscn'),transform=T((-.49,0,-12)))
s.node('AmmoPickup',None,inst=s.e('scenes/ammo_pickup.tscn'),transform=T((-5.3,.79,-25.7),ry(20)));s.node('AmmoPickup',None,inst=s.e('scenes/ammo_pickup.tscn'),transform=T((1.4,.72,-7),ry(70)))
s.node('MedicalPickup',None,inst=s.e('scenes/medical_pickup.tscn'),transform=T((-1.65,.86,-15),ry(90)))
s.node('Ghoul',None,inst=s.e('scenes/ghoul.tscn'),transform=T((.6,.02,-18.3)));s.node('Ghoul',None,inst=s.e('scenes/ghoul.tscn'),transform=T((2.2,.02,-28.5),ry(-60)))
s.node('Player',None,inst=s.e('scenes/player.tscn'),transform=T((0,.02,-1.2)))
s.node('Ambience','AudioStreamPlayer',bus='"World"',stream=s.e(A+'audio/ambience/abandoned_passages_loop.ogg'),volume_db=-14.0)
s.write('scenes/test_corridor.tscn')
# ---- reachability on a 5 cm grid, body radius 0.36, door treated as open
r=.36;g=.05;X=np.arange(-7,7,g);Z=np.arange(-33,1,g);blk=np.ones((len(X),len(Z)),bool)
for x,z in cells:blk[(X>=x-2)&(X<=x+2),:]&=~((Z>=z-2)&(Z<=z+2))
XX,ZZ=np.meshgrid(X,Z,indexing='ij')
for n,a,b in BOX:
    if n in('Floor','Ceiling') or a[1]>1.8:continue
    blk|=np.hypot(np.maximum(np.maximum(a[0]-XX,XX-b[0]),0),np.maximum(np.maximum(a[2]-ZZ,ZZ-b[2]),0))<r
ix=lambda x,z:(int(round((x+7)/g)),int(round((z+33)/g)))
st=[ix(0,-1.2)];seen=np.zeros_like(blk);assert not blk[st[0]];seen[st[0]]=1
while st:
    i,j=st.pop()
    for a,b in((1,0),(-1,0),(0,1),(0,-1)):
        q=(i+a,j+b)
        if 0<=q[0]<len(X) and 0<=q[1]<len(Z) and not blk[q] and not seen[q]:seen[q]=1;st.append(q)
for n,p in(('ghoul 1',(.6,-18.3)),('ghoul 2',(2.2,-28.5)),('desk ammo',(-4.5,-25.7)),('trolley medkit',(-1,-15)),('bed ammo',(.3,-7)),('terminal',(0,-30.4))):print(n,'reachable' if seen[ix(*p)] else 'BLOCKED')
print('bodies',len(BOX))

# the bed's box stops at the mattress, so the ammo box on it can be reached
_p=P+'scenes/test_corridor.tscn';_s=open(_p).read()
for _a,_b in(('size = Vector3(1.15992, 1.05, 2.20198)','size = Vector3(1.15992, 0.7, 2.20198)'),('0, 0.525, 0.00284)','0, 0.35, 0.00284)')):
    assert _s.count(_a)==1;_s=_s.replace(_a,_b)
open(_p,'w').write(_s)
