import struct,numpy as np,sys
from pathlib import Path as P
def nmf(data):
 b=data;sig,k,n,size=struct.unpack_from('<8sIII',b)
 assert size==len(b)
 mats=[b[20+64*i:84+64*i].split(b'\0')[0].decode(errors='replace')for i in range(k)]
 p=20+64*k
 for i in range(n):
  h=b[p:p+260];s=struct.unpack_from('<I',h,4)[0];v,c,m=struct.unpack_from('<3I',h,236);label=h[8:72].split(b'\0')[0].decode(errors='replace')
  s=260+2*c+56*v+40*(c//3)+12*m
  a=p+260;ids=np.frombuffer(b,'<u2',c,a).reshape(-1,3)
  V=np.frombuffer(b,'<f',v*12,a+2*c).reshape(4,v,3);U=np.frombuffer(b,'<f',v*2,a+2*c+48*v).reshape(v,2)
  mat=np.frombuffer(b,'<I',m*3,p+s-m*12).reshape(-1,3)
  yield label,V,U,ids,mat,mats
  p+=s
 assert p==len(b)
import subprocess as sp
from PIL import Image
A=np.array
def unit(v):
 return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-16)
def save(path,mats,items):
 h=bytearray(struct.pack('<8sIII',b'fromObj\0',len(mats),len(items),0))
 for s in mats:h+=struct.pack('64s',s.encode())
 total=0;allx=[]
 for name,x,uv,n,mi in items:
  x=x.astype('<f').astype(float);uv=uv.astype('<f').astype(float);n=n.astype(float)
  e=x[:,1:]-x[:,:1];f=np.cross(e[:,0],e[:,1]);du=uv[:,1:]-uv[:,:1];det=du[:,0,0]*du[:,1,1]-du[:,1,0]*du[:,0,1]
  keep=(np.linalg.norm(f,axis=1)>1.e-10)&(abs(det)>1.e-13)
  x,uv,n,e,f,du,det=(z[keep] for z in [x,uv,n,e,f,du,det])
  assert len(x)>0 and np.isfinite(x).all() and np.isfinite(uv).all() and uv.min()>0 and uv.max()<1,(name,len(x),uv.min(),uv.max())
  f=unit(f);n=unit(n);n=np.where(((n*f[:,None]).sum(-1)>.38)[:,:,None],n,f[:,None])
  t=unit((e[:,0]*du[:,1,1,None]-e[:,1]*du[:,0,1,None])*np.sign(det)[:,None])
  v0=np.concatenate([x,n,uv,np.broadcast_to(np.sign(det)[:,None,None],(*x.shape[:2],1))],2).astype('<f').reshape(-1,9)
  _,vid,I=np.unique(v0.view('V36').ravel(),return_index=True,return_inverse=True)
  w=v0[vid];num=len(w);cnt=len(I);assert num<65536
  tan=np.zeros((num,3));np.add.at(tan,I,np.repeat(t,3,axis=0))
  nn=unit(w[:,3:6].astype(float));tan=tan-(tan*nn).sum(1,keepdims=True)*nn
  ix=np.linalg.norm(tan,axis=1)<1e-7
  tan[ix]=np.cross(nn[ix],np.eye(3)[abs(nn[ix]).argmin(1)])
  tan=unit(tan);bit=np.cross(nn,tan)*w[:,8:]
  a=bytearray(260);sz=260+cnt*2+56*num+40*len(x)+12
  struct.pack_into('<I64s',a,4,sz,name.encode())
  for j in (76,140):struct.pack_into('<16f',a,j,*np.eye(4).ravel())
  struct.pack_into('<6f',a,204,*x.min((0,1)),*x.max((0,1)))
  struct.pack_into('<8I',a,228,1,sz-232,num,cnt,1,0,262458,0)
  h+=a+I.astype('<u2').tobytes()
  for z in (w[:,:3],nn,tan,bit,w[:,6:8],np.c_[f,-(f*x[:,0]).sum(1)],np.c_[x.min(1),x.max(1)]):h+=z.astype('<f').tobytes()
  h+=struct.pack('<III',0,cnt,mi)
  allx.append(x);total+=len(x)
 struct.pack_into('<I',h,16,len(h));path.write_bytes(h)
 g=np.concatenate(allx);bb=A([g.min((0,1)),g.max((0,1))],'<f')
 if path.name=='main.nmf':bb.tofile(path.parent/'bbox.bin')
 return total
def decoded(p,verify=False):
 raw=p.read_bytes();assert len(raw)==struct.unpack_from('<I',raw,16)[0]
 allx=[];result=[]
 for l,V,U,i,m,n in nmf(raw):
  x=V[0,i];u=U[i];nn=V[1,i]
  if verify:
   assert len(m)==1 and m[0,1]==i.size and m[0,2]<len(n) and i.max()<len(U)
   assert np.isfinite(V).all() and U.min()>0 and U.max()<1
   q=V[1:].transpose(1,0,2);assert np.allclose(q@q.transpose(0,2,1),np.eye(3),atol=2e-5),l
   a,b=(u[:,1:]-u[:,:1]).astype(float).transpose(1,0,2);assert abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]).min()>1e-13
   assert np.linalg.norm(np.cross(x[:,1].astype(float)-x[:,0],x[:,2].astype(float)-x[:,0]),axis=1).min()>1e-10
   if l.startswith('tire'):assert abs(x[:,:,1].min())<.009,(p,l,x[:,:,1].min())
  result.append(np.concatenate([x,u,nn],axis=-1));allx.append(x)
 if verify and p.name=='main.nmf':
  x=np.concatenate(allx);assert np.array_equal(np.r_[x.min((0,1)),x.max((0,1))],np.fromfile(p.parent/'bbox.bin','<f'))
 return np.concatenate(result),n
def render(rawpath,tex,view=0,width=768):
 return sp.check_output(['./look',rawpath,str(view),str(width)],input=tex)
def rgb(dds):
 with Image.open(dds) as im:
  assert im.size==(1024,1024);return im.convert('RGB').tobytes()
def mag(inargs,output,data=None):sp.run(['magick',*map(str,inargs),str(output)],input=data,check=True)
def picture(rawpath,pixels,v,path,thumb=True,width=768):
 h=width if not v else width//2
 cmd=['-size',f'{width}x{h}','-depth','8','rgba:-']
 if thumb:cmd+=['-resize','256x'+str(h*256//width),'-define','dds:compression=dxt5','-define','dds:mipmaps=0']
 else:cmd+=['-trim','+repage','-resize','750x400','-background','#ced7db','-gravity','center','-extent','768x415']
 mag(cmd,path,render(rawpath,pixels,v,width))
