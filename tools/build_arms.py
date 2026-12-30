# Builds and animates the first-person arms: python3 build_arms.py gloved|bare   (needs: pip install bpy)
import bpy,sys,math,os
import numpy as np
from mathutils import Matrix,Vector,Quaternion
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/';S=ROOT+'tools/arms_source/';AS=ROOT+'assets/'
VAR=sys.argv[-1];K=.0915;D=math.radians;V=Vector
bpy.ops.wm.open_mainfile(filepath=S+'fps_arms_rig.blend',use_scripts=False)
A=next(o for o in bpy.data.objects if o.type=='ARMATURE');M=next(o for o in bpy.data.objects if o.type=='MESH')
for o in list(bpy.data.objects):
    if o not in(A,M):bpy.data.objects.remove(o)
for a in list(bpy.data.actions):bpy.data.actions.remove(a)
A.animation_data_clear();M.animation_data_clear()
for b in A.pose.bones:
    for c in list(b.constraints):b.constraints.remove(c)
    b.matrix_basis=Matrix()
bpy.context.view_layer.update()
# bake every transform into data, in metres
sc=Matrix.Scale(K,4);mw=M.matrix_world.copy();aw=A.matrix_world.copy();M.parent=None
M.modifiers.clear();M.data.transform(sc@mw);M.matrix_world=Matrix()
A.data.transform(sc@aw);A.matrix_world=Matrix();A.name='Arms'
bpy.context.view_layer.objects.active=A;A.select_set(True)
bpy.ops.object.mode_set(mode='EDIT');E=A.data.edit_bones
for s in'LR':
    E['hand.'+s].parent=E['forearm.'+s];E['hand.'+s].use_connect=False;E.remove(E[f'hand.{s}.control'])
for b in E:b.use_connect=False
def nb(n,h,t,p):b=E.new(n);b.head=h;b.tail=t;b.parent=E[p] if p else None;b.roll=0;return b
root=nb('root',(0,0,0),(0,.1,0),None)
for s in'LR':E['clavicle.'+s].parent=E['root']
# weapon bones are created in weapon space at the origin: barrel along +Y, up +Z
nb('weapon',(0,0,0),(0,.05,0),'hand.R');nb('torch',(0,0,0),(0,.05,0),'hand.L')
nb('slide',(0,.139,.137),(0,.189,.137),'weapon');nb('magazine',(0,-.055,.004),(0,-.005,.004),'weapon');nb('magazine2',(0,-.055,.004),(0,-.005,.004),'weapon');nb('trigger',(0,.022,.113),(0,.042,.113),'weapon');nb('hammer',(0,-.054,.125),(0,-.034,.125),'weapon');nb('muzzle',(0,.158,.137),(0,.2,.137),'weapon');nb('beam',(0,.125,0),(0,.17,0),'torch')
bpy.ops.object.mode_set(mode='OBJECT')
R={b.name:b.matrix_local.copy() for b in A.data.bones};H={b.name:b.head_local.copy() for b in A.data.bones};PAR={b.name:(b.parent.name if b.parent else None) for b in A.data.bones};ORD=[]
def walk(b):
    ORD.append(b.name)
    for c in b.children:walk(c)
walk(A.data.bones['root'])
def frame(f,s,p):return Matrix((f,s,p)).transposed()  # columns
def ortho(f,s,side):
    f=V(f).normalized();s=V(s);s=(s-f*s.dot(f)).normalized();c=f.cross(s);return f,s,(-c if side=='R' else c)
restF={}
for s in'LR':
    f=H[f'f_middle.01.{s}']-H['hand.'+s];q=H[f'f_index.01.{s}']-H[f'f_pinky.01.{s}'];restF[s]=frame(*ortho(f,q,s))
CFG=dict(
  R=dict(f=(-.12,.97,-.06),s=(0,.06,.97),palm=.079,grip=V((0,-.043,.066)),off=.027),
  L=dict(f=(.12,.78,-.6),s=(0,.6,.78),palm=.078,grip=V((0,-.03,0)),off=.036))
def hold(s):
    c=CFG[s];f,q,p=ortho(c['f'],c['s'],s);rot=frame(f,q,p)@restF[s].inverted();wrist=c['grip']-f*c['palm']-p*c['off'];return Matrix.Translation(wrist)@rot.to_4x4()@Matrix.Translation(-H['hand.'+s])
HOLD={s:hold(s) for s in'LR'}      # rest space -> weapon/torch space
CURL={'R':dict(index=(20,40,30),middle=(30,100,48),ring=(32,102,48),pinky=(34,102,48),thumb=(8,18,22)),'L':dict(index=(52,62,40),middle=(56,66,42),ring=(60,68,42),pinky=(64,68,42),thumb=(10,25,25))}
SPREAD={'R':0}
def solve(w,t,extra=None,slide=0,mag=None,trig=0,sh=V((0,0,0)),hand=None,mag2=None):
    """w,t: weapon and torch matrices in camera space. Returns pose matrices."""
    P={'root':R['root'].copy()};X={}   # X: delta from rest, armature space
    for s,item in(('R',w),('L',hand or t)):
        G=item@HOLD[s];sg=1 if s=='R' else -1;X['hand.'+s]=G
        wrist=G@H['hand.'+s];shp=V((.2*sg,-.06,-.27))+sh;l1=(H['forearm.'+s]-H['upper_arm.'+s]).length;l2=(H['hand.'+s]-H['forearm.'+s]).length
        d=wrist-shp
        if d.length>(l1+l2)*.985:shp=wrist-d.normalized()*(l1+l2)*.985;d=wrist-shp
        a=(l1*l1-l2*l2+d.length_squared)/(2*d.length);h=math.sqrt(max(0,l1*l1-a*a));n=d.normalized();pole=V((.75*sg,-.1,-1));pole=(pole-n*pole.dot(n)).normalized();el=shp+n*a+pole*h
        def aim(b,c,p0,p1,ref_r,ref_p):
            r0=(H[c]-H[b]).normalized();r1=(p1-p0).normalized();x0=(ref_r-r0*ref_r.dot(r0)).normalized();x1=(ref_p-r1*ref_p.dot(r1)).normalized()
            return Matrix.Translation(p0)@(frame(r1,x1,r1.cross(x1))@frame(r0,x0,r0.cross(x0)).inverted()).to_4x4()@Matrix.Translation(-H[b])
        palm0=restF[s].col[1];palm1=G.to_3x3()@palm0
        X['forearm.'+s]=aim('forearm.'+s,'hand.'+s,el,wrist,palm0,palm1)
        X['upper_arm.'+s]=aim('upper_arm.'+s,'forearm.'+s,shp,el,H['hand.'+s]-H['upper_arm.'+s],wrist-shp)
        X['deltoid.'+s]=X['clavicle.'+s]=X['upper_arm.'+s]
        Pn=G.to_3x3()@restF[s].col[2]
        for g in('index','middle','ring','pinky','thumb'):
            if g!='thumb':X[f'palm_{g}.{s}']=G
            cur=G
            if g=='index' and s=='R':
                pv=G@H['f_index.01.R'];cur=Matrix.Translation(pv)@Matrix.Rotation(D(SPREAD['R']),4,Pn.normalized())@Matrix.Translation(-pv)@G
            for i in(1,2,3):
                b=f'f_{g}.0{i}.{s}' if g!='thumb' else f'thumb.0{i}.{s}';ang=CURL[s][g][i-1]+((extra or {}).get((s,g),0))
                bone=A.data.bones[b];fd=(cur.to_3x3()@(bone.tail_local-bone.head_local)).normalized()
                if g=='thumb':ax=(G.to_3x3()@restF[s].col[0]) if i==1 else fd.cross(Pn);ax=ax*(-1 if i==1 and s=='L' else 1)
                else:ax=fd.cross(Pn)
                piv=cur@H[b];cur=Matrix.Translation(piv)@Matrix.Rotation(D(ang),4,ax.normalized())@Matrix.Translation(-piv)@cur;X[b]=cur
    X['weapon']=w;X['torch']=t;X['beam']=t;X['muzzle']=w;X['hammer']=w
    X['slide']=w@Matrix.Translation((0,-slide,0));X['magazine']=mag or w;X['magazine2']=mag2 or w@Matrix.Translation((0,-.3,-1.5));p=H['trigger'];X['trigger']=w@Matrix.Translation(p)@Matrix.Rotation(D(trig),4,'X')@Matrix.Translation(-p)
    X['root']=Matrix();return X
def fit_index():
    best=None;tb=A.data.bones['f_index.03.R'];tgt=V((-.006,.028,.106));I=Matrix();T0=tf0=Matrix.Translation((-.25,0,0))
    def cost(p):
        CURL['R']['index']=p[:3];SPREAD['R']=p[3];X=solve(I,T0);m=X['f_index.03.R'];tip=m@tb.tail_local;j=m@tb.head_local
        return (tip-tgt).length+max(0,.012-j.x)*.6+(abs(p[0]-20)+abs(p[1]-45)+abs(p[2]-30))*1e-5,tip,j
    p=[15,45,30,0];c=cost(p);st=16
    while st>.5:
        imp=False
        for i in range(4):
            for d in(st,-st):
                q=list(p);q[i]+=d
                if (i<3 and not -8<=q[i]<=95) or (i==3 and abs(q[i])>22):continue
                k=cost(q)
                if k[0]<c[0]:p,c,imp=q,k,True
        if not imp:st/=2
    CURL['R']['index']=tuple(p[:3]);SPREAD['R']=p[3];print('INDEX',p,'miss',round((c[1]-tgt).length,4),[round(x,3) for x in c[1]],[round(x,3) for x in c[2]])
def key(fr,X):
    for b in ORD:
        if b=='root':continue
        pb=A.pose.bones[b];p=PAR[b];L=(X[p]@R[p]).inverted()@(X[b]@R[b]);Lr=R[p].inverted()@R[b];m=Lr.inverted()@L;l,q,_=m.decompose()
        pb.rotation_mode='QUATERNION'
        if b in PREV and q.dot(PREV[b])<0:q.negate()
        PREV[b]=q.copy();pb.location=l;pb.rotation_quaternion=q;pb.keyframe_insert('location',frame=fr);pb.keyframe_insert('rotation_quaternion',frame=fr)
def tf(p,r=(0,0,0)):return Matrix.Translation(p)@Matrix.Rotation(D(r[2]),4,'Z')@Matrix.Rotation(D(r[0]),4,'X')@Matrix.Rotation(D(r[1]),4,'Y')
WP=V((.11,.36,-.205));TP=V((-.15,.36,-.18));WR=V((1,0,1.5));TR=V((2,0,-3))
def lerpkeys(ks,f):
    ks=sorted(ks);
    if f<=ks[0][0]:return V(ks[0][1])
    for (a,x),(b,y) in zip(ks,ks[1:]):
        if f<=b:u=(f-a)/(b-a);u=u*u*(3-2*u);return V(x).lerp(V(y),u)
    return V(ks[-1][1])
def clip(name,n,fn):
    global PREV;PREV={};A.animation_data_create();act=bpy.data.actions.new(name);act.use_fake_user=True;A.animation_data.action=act
    for f in range(n+1):key(f,solve(**fn(f)))
    print('CLIP',name,n)
z=V((0,0,0));sn=lambda f,n,k=1,p=0:math.sin(2*math.pi*(k*f/n)+p)
def idle(f,n=90):a=sn(f,n);b=sn(f,n,1,1.2);return dict(w=tf(WP+V((.001*b,0,.003*a)),WR+V((.5*a,0,.2*b))),t=tf(TP+V((-.001*a,0,.003*b)),TR+V((.6*b,0,0))))
def walkc(f,n=30):a=sn(f,n);b=sn(f,n,2);return dict(w=tf(WP+V((.007*a,0,.006*b)),WR+V((.6*b,1*a,.6*a))),t=tf(TP+V((.007*a,0,.006*sn(f,n,2,.6))),TR+V((.6*b,1*a,.4*a))))
def sprint(f,n=20):a=sn(f,n);b=sn(f,n,2);return dict(w=tf(WP+V((-.02+.02*a,-.05+.02*a,-.04+.014*b)),WR+V((-28+3*b,8,28+3*a))),t=tf(TP+V((.01+.02*a,-.04-.03*a,-.03+.014*b)),TR+V((-14+4*b,0,-10+3*a))))
def draw(f,n=16):
    u=lerpkeys([(0,(1,0,0)),(n,(0,0,0))],f).x;return dict(w=tf(WP+V((.05,-.1,-.3))*u,WR+V((-50,0,0))*u),t=tf(TP+V((-.04,-.08,-.28))*u,TR+V((-30,0,0))*u))
def fire(f,n=10):
    k=[0,1,.8,.55,.36,.22,.12,.06,.02,0,0][f];sl=[0,.036,.034,.012,0,0,0,0,0,0,0][f];tr=[8,14,12,8,4,0,0,0,0,0,0][f]
    return dict(w=tf(WP+V((.002,-.032,.014))*k,WR+V((8.5,-1.5,.8))*k),t=tf(TP+V((0,-.006,.003))*k,TR+V((1.2,0,0))*k),slide=sl,trig=-tr,extra={('R','index'):tr*.35})
# ---- reloads, timed from reference footage. Times are in seconds.
def curve(ks,t):
    """Smooth curve through (time, value) keys that never overshoots them."""
    ks=[(a,V(v)) for a,v in ks]
    if t<=ks[0][0]:return ks[0][1].copy()
    if t>=ks[-1][0]:return ks[-1][1].copy()
    k=next(i for i in range(len(ks)-1) if t<=ks[i+1][0]);h=[b[0]-a[0] for a,b in zip(ks,ks[1:])];o=[]
    for c in range(3):
        d=[(b[1][c]-a[1][c])/q for a,b,q in zip(ks,ks[1:],h)]
        def m(i):
            if i==0 or i==len(ks)-1 or d[i-1]*d[i]<=0:return 0
            a=2*h[i]+h[i-1];b=h[i]+2*h[i-1];return (a+b)/(a/d[i-1]+b/d[i])
        u=(t-ks[k][0])/h[k];o.append((2*u**3-3*u*u+1)*ks[k][1][c]+(u**3-2*u*u+u)*h[k]*m(k)+(3*u*u-2*u**3)*ks[k+1][1][c]+(u**3-u*u)*h[k]*m(k+1))
    return V(o)
def one(ks,t):return curve([(a,(v,0,0)) for a,v in ks],t).x
def mix(a,b,u):
    if u<=0:return a
    if u>=1:return b
    la,qa,_=a.decompose();lb,qb,_=b.decompose();return Matrix.Translation(la.lerp(lb,u))@qa.slerp(qb,u).to_matrix().to_4x4()
AX=V((0,.3,1)).normalized();MB=V((0,-.06,0))          # magazine direction and bottom, in pistol space
def tr3(v):return Matrix.Translation(V((v[0],AX.y*v[2]+v[1],AX.z*v[2])))   # sideways, forward, along the magazine
def grab(m,up,tilt=30):
    """Left hand wrapped round a magazine, `up` metres above its base. Wraps it as it wraps the torch."""
    return m@Matrix.Translation(MB+AX*up)@Matrix.Rotation(D(tilt),4,AX)@Matrix.Rotation(D(73),4,'X')@Matrix.Translation(-CFG['L']['grip'])
LOW=V((-.03,-.10,-.36));LOWR=V((-25,0,8))             # where the torch goes while the hand is busy
OPEN={'index':-34,'middle':-38,'ring':-38,'pinky':-36,'thumb':-6}
def rl(t,gun,rot,torch,use,hold,old,new,slide=None,thumb=None,open_=None):
    w=tf(WP+curve(gun,t),WR+curve(rot,t));k=one(torch,t);tm=tf(TP+LOW*k,TR+LOWR*k)
    h=w@tr3(curve(hold,t));up=one([(use[0],.045),(use[1],.045),(use[1]+.12,-.012)],t);hand=mix(tm,grab(h,up),one(use[2],t))
    ex={('L',g):OPEN[g]*(one(open_,t) if open_ else 0) for g in OPEN}
    if thumb:ex[('R','thumb')]=one(thumb,t)
    return dict(w=w,t=tm,hand=hand,mag=old(t,w,h),mag2=new(t,w,h),slide=one(slide,t) if slide else 0,extra=ex)
FAR=V((-.10,-.10,-.42))
# 1: magazine still has rounds. New one comes up first, old one is kept in the same hand and put away.
def reload_tactical(f):
    t=f/30;S1=.016
    gun=[(0,z),(.28,(.0,-.02,.05)),(.75,(-.035,-.01,.105)),(1.0,(-.04,-.005,.115)),(1.25,(-.03,0,.112)),(1.42,(-.035,.0,.128)),(1.62,(-.05,0,.12)),(1.85,(-.045,-.005,.105)),(2.65,(-.03,-.01,.09)),(2.95,z)]
    rot=[(0,z),(.28,(10,8,12)),(.75,(20,24,20)),(1.0,(24,30,22)),(1.25,(23,30,20)),(1.42,(25,32,20)),(1.62,(33,38,17)),(1.85,(24,30,19)),(2.65,(17,20,17)),(2.95,z)]
    # hand, in pistol space: up beside the grip, down to the base, out, back in, show the old one, away
    hold=[(.55,FAR),(.72,(-.10,.03,-.20)),(.87,(-.085,.03,-.075)),(.98,(-.034,.012,-.03)),(1.06,(-S1,0,-.012)),(1.12,(-S1,0,-.02)),(1.22,(-.02,-.01,-.17)),(1.29,(-.02,-.02,-.23)),(1.38,(-S1,-.008,-.10)),(1.46,(-S1,0,0)),(1.51,(-S1,0,0)),(1.62,(-.075,.02,.035)),(1.72,(-.09,.02,.01)),(1.86,(-.11,-.02,-.16)),(2.02,FAR)]
    def swap(t):return one([(1.24,-1),(1.34,1)],t)      # the two magazines trade places while out of sight
    def new(t,w,h):
        if t<.45:return None
        if t>=1.46:return w
        return h@Matrix.Translation((S1*swap(t),0,0))
    def old(t,w,h):
        if t<1.10:return w
        return h@Matrix.Translation((-S1*swap(t),0,0))
    return rl(t,gun,rot,[(0,0),(.05,0),(.36,1),(2.3,1),(2.78,0)],(1.38,1.40,[(.36,0),(.5,1),(2.08,1),(2.25,0)]),hold,old,new,open_=[(1.0,.0),(1.06,.45),(1.11,.1),(2.1,.1),(2.2,0)])
def drop(t,t0,w):
    d=max(0,t-t0);return w@tr3((0,0,-min(1.6,6.5*d*d+.25*d)))
# 2 and 3: magazine is empty, slide locked back. The old magazine drops free.
def reload_empty(f,T):
    t=f/30;gun,rot,hold,td,ti,ts,tg=T['gun'],T['rot'],T['hold'],T['drop'],T['in'],T['slide'],T['grip']
    def new(t,w,h):return None if t<ti-.42 else w if t>=ti else h
    return rl(t,gun,rot,[(0,0),(.02,0),(.24,1),(tg-.36,1),(tg,0)],(ti-.09,ti-.08,[(.2,0),(.3,1),(ti+.2,1),(ti+.36,0)]),hold,lambda t,w,h:drop(t,td,w),new,slide=[(0,LOCK),(ts,LOCK),(ts+.05,0)],thumb=[(ts-.14,0),(ts-.03,16),(ts+.03,16),(ts+.16,0)],open_=[(ti-.02,0),(ti+.06,1),(ti+.2,.8),(ti+.34,0)])
LOCK=.032
SPEED=dict(gun=[(0,z),(.2,(.0,-.02,.05)),(.45,(-.01,-.01,.095)),(.70,(-.03,0,.118)),(.80,(-.035,0,.13)),(.92,(-.03,-.005,.085)),(1.12,z),(1.4,z)],
 rot=[(0,z),(.2,(9,12,12)),(.45,(18,20,20)),(.70,(24,32,22)),(.80,(25,30,20)),(.92,(16,14,12)),(1.12,z),(1.4,z)],
 hold=[(.42,FAR),(.58,(-.09,.02,-.24)),(.70,(-.03,-.005,-.125)),(.76,(-.004,0,-.07)),(.83,z),(.90,(-.03,.012,.0)),(1.02,(-.075,.0,-.09)),(1.18,FAR)],drop=.33,slide=.95,grip=1.4)
SPEED['in']=.83
SLIDE=dict(gun=[(0,z),(.17,(.0,-.02,.05)),(.40,(-.005,-.01,.10)),(.70,(-.03,0,.125)),(.82,(-.035,0,.135)),(1.0,(-.055,-.005,.12)),(1.14,(-.045,-.01,.10)),(1.35,z),(1.7,z)],
 rot=[(0,z),(.17,(9,14,12)),(.40,(20,26,22)),(.70,(27,38,25)),(.82,(28,38,24)),(1.0,(34,36,20)),(1.14,(25,22,15)),(1.35,z),(1.7,z)],
 hold=[(.44,FAR),(.60,(-.09,.02,-.25)),(.73,(-.035,-.005,-.13)),(.80,(-.004,0,-.075)),(.89,z),(.97,(-.035,.015,.0)),(1.10,(-.075,.01,-.06)),(1.28,FAR)],drop=.22,slide=1.14,grip=1.7)
SLIDE['in']=.89
fit_index()
# ---- meshes
def rigid(o,fn):
    o.vertex_groups.clear()
    for v in o.data.vertices:
        g=fn(o,v);vg=o.vertex_groups.get(g) or o.vertex_groups.new(name=g);vg.add([v.index],1,'REPLACE')
    md=o.modifiers.new('Armature','ARMATURE');md.object=A;o.parent=A
old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=AS+'player/pistol/animatable_pistol/animatable_pistol.glb');bpy.context.view_layer.update()
rz=Matrix.Rotation(D(90),4,'Z');GR={'Pistol_Slide':'slide','Pistol_Slide4':'slide','Pistol_Magazine.001':'magazine','Pistol_Trigger':'trigger','Pistol_Hammer':'hammer'};parts=[]
for o in set(bpy.data.objects)-old:
    if o.type!='MESH' or o.name=='Pistol_Magazine':continue
    m=o.matrix_world.copy();o.parent=None;o.data=o.data.copy();o.data.transform(rz@m);o.matrix_world=Matrix();g=GR.get(o.name,'weapon');rigid(o,lambda *_:g);parts.append(o);print('PART',o.name,g)
    if g=='magazine':
        o2=o.copy();o2.data=o.data.copy();bpy.context.scene.collection.objects.link(o2);rigid2=o2.vertex_groups[0];rigid2.name='magazine2';parts.append(o2)
        c=np.array([v.co for v in o.data.vertices]);print('MAG',[(round(a,3),c[abs(c[:,2]-a)<.012][:,1].min().round(3),c[abs(c[:,2]-a)<.012][:,1].max().round(3)) for a in(c[:,2].min(),.03,.06,.09,c[:,2].max()) if (abs(c[:,2]-a)<.012).any()])
bpy.ops.object.select_all(action='DESELECT')
for o in parts:o.select_set(True)
bpy.context.view_layer.objects.active=next(o for o in parts if o.name=='Pistol_Frame');bpy.ops.object.join();G=bpy.context.object;G.name=G.data.name='Pistol'
for o in set(bpy.data.objects)-old-{G}:bpy.data.objects.remove(o)
old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=AS+'player/flashlight/small_plastic_torch/small_plastic_torch.gltf');bpy.context.view_layer.update();ts=[o for o in set(bpy.data.objects)-old if o.type=='MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ts:
    m=o.matrix_world.copy();o.parent=None;o.data.transform(Matrix.Rotation(math.pi,4,'Z')@m);o.matrix_world=Matrix();o.select_set(True)
bpy.context.view_layer.objects.active=ts[0]
if len(ts)>1:bpy.ops.object.join()
TT=bpy.context.object;TT.name=TT.data.name='Torch';co=np.array([v.co for v in TT.data.vertices]);print('TORCH',co.min(0).round(3),co.max(0).round(3));
if len(TT.data.polygons)>6000:d=TT.modifiers.new('d','DECIMATE');d.ratio=.4;bpy.context.view_layer.objects.active=TT;bpy.ops.object.modifier_apply(modifier='d')
rigid(TT,lambda *_:'torch')
for o in set(bpy.data.objects)-old-{TT}:bpy.data.objects.remove(o)
def mat(n,alb,rough,nrm=None,uvscale=1):
    m=bpy.data.materials.new(n);m.use_nodes=True;nt=m.node_tree;b=next(x for x in nt.nodes if x.type=='BSDF_PRINCIPLED');b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=0
    t=nt.nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(alb);nt.links.new(t.outputs[0],b.inputs['Base Color'])
    if nrm:
        t=nt.nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(nrm);t.image.colorspace_settings.name='Non-Color';k=nt.nodes.new('ShaderNodeNormalMap');nt.links.new(t.outputs[0],k.inputs[1]);nt.links.new(k.outputs[0],b.inputs['Normal'])
    return m
M.name=M.data.name='Hands';M.data.materials.clear()
for p in M.data.polygons:p.use_smooth=True;p.material_index=0
M.modifiers.new('Armature','ARMATURE').object=A;M.parent=A
if VAR=='gloved':
    M.data.materials.append(mat('Gloves',S+'glove.png',.62))
    SL=M.copy();SL.data=M.data.copy();SL.name=SL.data.name='Sleeves';bpy.context.scene.collection.objects.link(SL)
    import bmesh
    def t_along(co):
        s='R' if co.x>0 else 'L';a,b=H['forearm.'+s],H['hand.'+s];return (co-a).dot(b-a)/(b-a).length_squared
    bm=bmesh.new();bm.from_mesh(SL.data);bmesh.ops.delete(bm,geom=[v for v in bm.verts if t_along(v.co)>.93],context='VERTS');bm.to_mesh(SL.data);bm.free()
    SL.data.update();N=[v.normal.copy() for v in SL.data.vertices]
    for v,nn in zip(SL.data.vertices,N):
        t=t_along(v.co);w=.0075+.0025*math.sin(t*38)*max(0,min(1,t*2))+(.003 if t>.84 else 0);v.co+=nn*w
    s=SL.modifiers.new('thick','SOLIDIFY');s.thickness=.004;s.offset=-1;s.use_rim=True
    while SL.modifiers[0].name!='thick':bpy.context.view_layer.objects.active=SL;bpy.ops.object.modifier_move_to_index(modifier='thick',index=0)
    bpy.context.view_layer.objects.active=SL;bpy.ops.object.modifier_apply(modifier='thick')
    uv=SL.data.uv_layers.active.data
    for p in SL.data.polygons:
        for l in p.loop_indices:
            c=SL.data.vertices[SL.data.loops[l].vertex_index].co;sd='R' if c.x>0 else 'L';a,b=H['forearm.'+sd],H['hand.'+sd];ax=(b-a).normalized();r=c-a-ax*(c-a).dot(ax);e1=ax.orthogonal().normalized();e2=ax.cross(e1);th=math.atan2(r.dot(e2),r.dot(e1));uv[l].uv=(th/(2*math.pi)*3,(c-a).dot(ax)/.1)
        u=[uv[l].uv.x for l in p.loop_indices]
        if max(u)-min(u)>1.5:
            for l in p.loop_indices:
                if uv[l].uv.x<0:uv[l].uv.x+=3
    SL.data.materials.clear();SL.data.materials.append(mat('Sleeves',S+'sleeve.jpg',.92,S+'sleeve_n.jpg'))
    # hide the upper arm skin under the sleeve
    bm=bmesh.new();bm.from_mesh(M.data);bmesh.ops.delete(bm,geom=[v for v in bm.verts if t_along(v.co)<.7],context='VERTS');bm.to_mesh(M.data);bm.free()
else:M.data.materials.append(mat('Skin',S+'skin.png',.6))
bpy.context.scene.render.fps=30
clip('idle',90,idle);clip('walk',30,walkc);clip('sprint',20,sprint);clip('draw',16,draw);clip('fire',10,fire);clip('reload_tactical',88,reload_tactical);clip('reload_speed',42,lambda f:reload_empty(f,SPEED));clip('reload_slide_stop',51,lambda f:reload_empty(f,SLIDE))
A.animation_data.action=bpy.data.actions['idle'];bpy.context.scene.frame_set(0)
o=os.environ.get('OUT') or AS+f'player/arms/fps_arms_{VAR}.glb';bpy.ops.export_scene.gltf(filepath=o,export_format='GLB',export_animations=True,export_animation_mode='ACTIONS',export_apply=False,export_image_format='JPEG',export_optimize_animation_size=True);print('SAVED',o,os.path.getsize(o)//1000,'KB')
