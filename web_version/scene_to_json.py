import re,json,sys,os
W=os.path.dirname(os.path.abspath(__file__))+'/';P=os.path.dirname(W[:-1])+'/'
def parse(path):
    ext={};sub={};nodes=[];cur=None
    for l in open(P+path):
        l=l.rstrip('\n')
        if l.startswith('['):
            kind=l[1:].split()[0].strip(']');a=dict(re.findall(r'(\w+)="([^"]*)"',l));m=re.search(r'instance=ExtResource\("(\w+)"\)',l);cur={}
            if kind=='ext_resource':ext[a['id']]=a
            elif kind=='sub_resource':sub[a['id']]=cur;cur['_t']=a['type']
            elif kind=='node':cur.update(_n=a['name'],_t=a.get('type'),_p=a.get('parent'),_i=m and m[1]);nodes.append(cur)
        elif ' = ' in l:k,v=l.split(' = ',1);cur[k]=v
    return ext,sub,nodes
used=set()
def tree(path):
    ext,sub,nodes=parse(path);by={};root=None
    R=lambda v:ext[re.search(r'"(\w+)"',v)[1]]['path'][6:]
    for e in ext.values():used.add(e['path'][6:])
    for n in nodes:
        o=dict(name=n['_n'],type=n['_t'],kids=[])
        for k,v in n.items():
            if k[0]=='_':continue
            if v.startswith('ExtResource'):assert re.search(r'"(\w+)"',v)[1] in ext;o[k]=R(v)
            elif v.startswith('SubResource'):o[k]=sub[re.search(r'"(\w+)"',v)[1]]
            elif k!='size0' and re.match(r'(Transform3D|Vector3|Color)\(',v):o[k]=[float(x) for x in v[v.index('(')+1:-1].split(',')]
            else:o[k]=v
        if n['_i']:
            p=ext[n['_i']]['path'][6:]
            if p.endswith('.tscn'):
                s=tree(p);
                for k,v in s.items():
                    if k not in('name','kids'):o.setdefault(k,v)
                o['kids']+=s['kids']
            else:o['mesh']=p
        if n['_p'] is None:root=o;by['.']=o
        else:by[n['_p']]['kids'].append(o);by[n['_n'] if n['_p']=='.' else n['_p']+'/'+n['_n']]=o
    return root
import os
t=tree('scenes/test_corridor.tscn');
def fix(o):
    h=o.get('shape')
    if h and isinstance(h.get('size'),str):h['size']=[float(x) for x in h['size'][8:-1].split(',')]
    for k in o['kids']:fix(k)
fix(t);json.dump(t,open(W+'scene.json','w'))
m=[u for u in used if not os.path.exists(P+u)]
for g in os.listdir(P+'scripts'):m+=[x for x in re.findall(r'res://([^"]+)',open(P+'scripts/'+g).read()) if not os.path.exists(P+x)]
print('refs',len(used),'missing',m)
