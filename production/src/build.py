"""Build the game tree in an empty working directory from the local source only."""
import subprocess as sp, os, tempfile, hashlib, zipfile, io
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from design import *
import sound,finish,model,codec
SRC=Path(__file__).resolve().parent
def zip_bytes(entries,path):
    with zipfile.ZipFile(path,'w') as z:
        for name,data in sorted(entries.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,24,0,0,0))
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=4)
def obj(path):
    o=io.StringIO();o.write('mtllib paint.mtl\n');offset=1
    for name,v,u,ii,*_ in codec.nmf(path.read_bytes()):
        o.write('o '+name+'\n')
        np.savetxt(o,v[0],fmt='v %.10g %.10g %.10g')
        np.savetxt(o,np.column_stack((u[:,0],1.-u[:,1])),fmt='vt %.12g %.12g')
        np.savetxt(o,v[1],fmt='vn %.10g %.10g %.10g')
        o.write('usemtl Enamel\n')
        for tri in ii.astype(int)+offset:o.write('f '+' '.join(f'{i}/{i}/{i}' for i in tri)+'\n')
        offset+=len(u)
    return o.getvalue().encode()
def files(v):
    return ['main','lod1']+[l.split()[1][:-4] for l in v['script'] if l.split()[0] in ('$LOD2','$JOINT','$LODJOINT1','$CRANE_STATIC','$CRANE_DYNAMIC')]
def write_config():
    title=P['title']
    Path('workshopconfig.ini').write_text('\n'.join(['$ITEM_ID '+ID,'$OWNER_ID 76561197971135890','$ITEM_TYPE WORKSHOP_ITEMTYPE_VEHICLE','$VISIBILITY 2',*['$TAGS '+t for t in P['tags']],'$ADD_CUSTOM_SOUNDS3D customsounds3d.ini',f'$ITEM_NAME "{title}"','$ITEM_DESC "'+P['description']+'"']+['$OBJECT_VEHICLE '+k for k in V]+['$END','']))
    for k,v in V.items():
        d=Path(k);d.mkdir()
        fields=v['script']
        lines=fields[:1]+['$SOUND_PARAMS_WORKSHOP custom_params.ini']+fields[1:]+model.fittings_ini(k,v)
        (d/'script.ini').write_text('\n'.join(lines+['end','']))
        for i,j in enumerate(v['paint']):
            suffix=f'_{i}' if i else ''
            (d/('material'+suffix+'.mtl')).write_text(f"""$SUBMATERIAL {MAT}
$TEXTURE_MTL 0 ../textures/finish_{j}.dds
$TEXTURE_MTL 1 ../textures/surface.dds
$TEXTURE_MTL 2 ../textures/relief.dds
$DIFFUSECOLOR 0.97 0.97 0.97 1.0
$SPECULARCOLOR 0.32 0.32 0.32 1.0
$AMBIENTCOLOR 0.78 0.78 0.78 1.0
$SPECULARPOWER 24.0
$END
""")
def models(k):
    v=V[k];d=Path(k)
    osrc={'paint.mtl':b'newmtl Enamel\nKd 1 1 1\nmap_Kd finish.dds\n','finish.dds':Path('textures',f"finish_{v['paint'][0]}.dds").read_bytes()}
    for level in files(v):
        parts=model.construct(k,v,level)
        path=d/(level+'.nmf')
        items=[(name,*[np.concatenate(a) for a in zip(*blocks)],0) for name,blocks in parts.items() if blocks]
        count=codec.save(path,[MAT],items)
        codec.decoded(path,True)
        osrc[level+'.obj']=obj(path)
    zip_bytes(osrc,'production/masters/'+k+'.zip')
def render_one(job):
    k,work=job;d=Path(k);v=V[k]
    folder=work/k;folder.mkdir()
    for lev in ('main','lod1'):
        geo=codec.decoded(d/(lev+'.nmf'))[0]
        if 'joint' in files(v):
            trailer=codec.decoded(d/('joint.nmf' if lev=='main' else 'lod_joint.nmf'))[0].copy()
            _,a,_,ax,*_=model.plan(k)
            _,_,end,*_=model.plan(k,True)
            shift=ax[-1]-(end-.902) if '_sa' in k else a-.19-(end+.89)
            trailer[:,:,2]+=shift
            geo=np.concatenate([geo,trailer])
        geo.tofile(folder/lev)
    paints=[T[j] for j in v['paint']]
    def view(lev,i,w,maps):
        raw=folder/'pixels.raw'
        with raw.open('wb') as f:
            sp.run([str(work/'look'),str(folder/lev),str(i),str(w),*maps],stdout=f,check=True)
        data=raw.read_bytes()
        raw.unlink()
        return data
    for i,n in enumerate(('preview','preview_side')):
        w=768;h=w if i==0 else w//2
        data=view('main',i,w,paints)
        stride=w*h*4
        assert len(data)==stride*len(paints)
        for j in range(len(paints)):
            im=Image.frombytes('RGBA',(w,h),data[stride*j:stride*(j+1)])
            im.resize((256,128 if i else 256),Image.Resampling.LANCZOS).save(d/(n+(f'_{j}' if j else '')+'.dds'),pixel_format='DXT5')
    tiles=[]
    sheet=Image.new('RGB',(1328,1336),'white')
    for j,(lev,i) in enumerate([('main',0),('main',2),('main',1),('main',6),('main',4),('main',5),('lod1',0),('lod1',2)]):
        w=1280
        raw=view(lev,i,w,paints[:1])
        fn=folder/f'{j}.png';tiles.append(str(fn))
        image=Image.frombytes('RGBA',(w,w if not i else w//2),raw)
        image=image.crop(image.getbbox())
        image.thumbnail((632,306),Image.Resampling.LANCZOS)
        tile=Image.new('RGB',(660,330),'#e7ebea')
        tile.paste(image,((660-image.width)//2,(330-image.height)//2),image)
        sheet.paste(tile,(2+(j%2)*664,2+(j//2)*334))
        if j==0:tile.save(fn)
    sheet.save(f'production/views/{k}.jpg',quality=94,subsampling=0)
    return tiles[0]
def run():
    if not __debug__:raise ValueError('Assertions must be enabled')
    os.environ['MAGICK_THREAD_LIMIT']='1'
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        work=Path(tmp)
        def compile(n):
            sp.run(['g++','-O2','-std=c++17',str(SRC/(n+'.cpp')),'-o',str(work/n)],check=True)
        with ThreadPoolExecutor(2) as pool:list(pool.map(compile,('look','dds')))
        write_config();sound.audio()
        finish.maps(work)
        Path('production/views').mkdir()
        global T
        T={j:codec.rgb(Path('textures',f'finish_{j}.dds')) for j in set(j for v in V.values() for j in v['paint'])}
        for j,data in T.items():
            m=work/f'{j}.rgb'
            m.write_bytes(data)
            T[j]=str(m)
        from multiprocessing import get_context
        with get_context('fork').Pool(min(len(V),3)) as pool:
            # Chassis with different power ratings may have an identical exterior.
            pool.map(models,list(V))
            ref={};copy={}
            for k,v in V.items():
                sig=(tuple(v['paint']),tuple(hashlib.sha256((Path(k)/(f+'.nmf')).read_bytes()).digest() for f in files(v)))
                copy[k]=ref.setdefault(sig,k)
            tiles=dict(zip(ref.values(),pool.map(render_one,[(k,work) for k in ref.values()])))
            for k,base in copy.items():
                if k==base:continue
                for preview in Path(base).glob('preview*.dds'):
                    (Path(k)/preview.name).write_bytes(preview.read_bytes())
                Path('production/views/'+k+'.jpg').write_bytes(Path('production/views/'+base+'.jpg').read_bytes())
            tiles=[tiles[copy[k]] for k in V]
        cols=min(4,max(1,round(len(V)**.5)))
        width=1280//cols
        height=width//2
        montage=Image.new('RGB',(cols*width,((len(tiles)+cols-1)//cols)*height),'white')
        for pos,tile in enumerate(tiles):
            with Image.open(tile) as im:montage.paste(im.resize((width-2,height-2),Image.Resampling.LANCZOS),(pos%cols*width+1,pos//cols*height+1))
        montage.save('previewimage.png')
if __name__=='__main__':run()
