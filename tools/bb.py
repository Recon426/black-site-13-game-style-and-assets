import json,struct,sys,os
import numpy as np
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/assets/'
def load(p):
    if p.endswith('.glb'):
        b=open(p,'rb').read();n=struct.unpack('<I',b[12:16])[0];return json.loads(b[20:20+n]),[b[28+n:]]
    j=json.load(open(p));return j,[open(os.path.join(os.path.dirname(p),b['uri']),'rb').read() for b in j['buffers']]
def M(n):
    if 'matrix' in n:return np.array(n['matrix']).reshape(4,4).T
    t=np.eye(4);x,y,z,w=n.get('rotation',[0,0,0,1]);R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]);t[:3,:3]=R*np.array(n.get('scale',[1,1,1]));t[:3,3]=n.get('translation',[0,0,0]);return t
def bounds(p,verts=False):
    j,bs=load(p);lo=np.full(3,1e9);hi=-lo;V=[]
    def go(i,m):
        nonlocal lo,hi
        n=j['nodes'][i];m=m@M(n)
        if 'mesh' in n:
            for q in j['meshes'][n['mesh']]['primitives']:
                a=j['accessors'][q['attributes']['POSITION']];v=j['bufferViews'][a['bufferView']];o=v.get('byteOffset',0)+a.get('byteOffset',0);s=v.get('byteStride',12);x=np.array([struct.unpack_from('<3f',bs[v['buffer']],o+k*s) for k in range(a['count'])]);x=(m@np.c_[x,np.ones(len(x))].T).T[:,:3];lo=np.minimum(lo,x.min(0));hi=np.maximum(hi,x.max(0));V.append((n.get('name'),x))
        for c in n.get('children',[]):go(c,m)
    for r in j['scenes'][j.get('scene',0)]['nodes']:go(r,np.eye(4))
    return (lo,hi,V) if verts else (lo,hi)
if __name__=='__main__':
    for p in sys.argv[1:]:
        lo,hi=bounds(A+p);print(p.split('/')[-1],lo.round(2),hi.round(2))
