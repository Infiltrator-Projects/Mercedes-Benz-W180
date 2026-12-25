"""Render each vector master at 4096 px, then build mipmapped game maps."""
import ctypes as C,subprocess as sp
from PIL import Image
import numpy as np
from design import *
import art
def pixels(svg):
    # librsvg 2, opaque RGB canvas, no external font or image references
    cairo=C.CDLL('libcairo.so.2');svgapi=C.CDLL('librsvg-2.so.2')
    size=4096
    data=np.zeros((size,size,4),dtype='uint8')
    cairo.cairo_image_surface_create_for_data.restype=C.c_void_p
    surface=C.c_void_p(cairo.cairo_image_surface_create_for_data(C.c_void_p(data.ctypes.data),0,size,size,4*size))
    cairo.cairo_create.restype=C.c_void_p
    ctx=C.c_void_p(cairo.cairo_create(surface))
    svgapi.rsvg_handle_new_from_data.restype=C.c_void_p
    doc=C.c_void_p(svgapi.rsvg_handle_new_from_data(svg,C.c_size_t(len(svg)),None))
    if not doc or not svgapi.rsvg_handle_render_cairo(doc,ctx):raise ValueError('Invalid original SVG')
    cairo.cairo_surface_flush(surface)
    cairo.cairo_destroy(ctx);cairo.cairo_surface_destroy(surface)
    C.CDLL('libgobject-2.0.so.0').g_object_unref(doc)
    return np.asarray(Image.frombytes('RGB',(size,size),data,'raw','BGRX'))
def maps(work=None):
    # Render new vector geometry twice. Material values come from part IDs,
    # so a black car and a white one keep the same surface response.
    solo=work is None
    if solo:work=Path.cwd()
    folder=Path('masters' if solo else 'production/masters')
    folder.mkdir(parents=True,exist_ok=True)
    Path('textures').mkdir(exist_ok=True)
    indices=[0] if solo else sorted(set(i for v in V.values() for i in v['paint']))
    def encode(tag,data,res,keep=False):
        if keep:Image.fromarray(data).save(folder/(tag+'.png'),compress_level=4)
        raw=work/(tag+'.bin')
        data.tofile(raw)
        sp.run([str(work/'dds'),'4096',str(res),str(1 if data.ndim==2 else 3),str(raw),'textures/'+tag+'.dds'],check=True)
        raw.unlink()
    def render(j):
        vector=art.draw(j).encode()
        (folder/('panels.svg' if solo else f'finish_{j}.svg')).write_bytes(vector)
        data=pixels(vector)
        encode('enamel' if solo else f'finish_{j}',data,1024,solo)
        if not solo and j==indices[0]:Image.fromarray(data).save(folder/'enamel.png',compress_level=4)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(3,len(indices))) as pool:list(pool.map(render,indices))
    channels=pixels(art.draw(indices[0],True).encode())
    encode('surface',channels[:,:,0].copy(),512,True)
    height=channels[:,:,1].astype('float32')*.094
    del channels
    # Separable triangular filter and centred slope at the master resolution.
    for axis in (0,1):
        for distance in (1,2,3):
            height=.25*(np.roll(height,distance,axis)+np.roll(height,-distance,axis)+2*height)
    vertical,horizontal=np.gradient(height)
    length=127/np.sqrt(1+horizontal**2+vertical**2)
    normal=np.empty((4096,4096,3),dtype=np.uint8)
    normal[:,:,0]=np.rint(128-horizontal*length)
    normal[:,:,1]=np.rint(128+vertical*length)
    normal[:,:,2]=np.rint(128+length)
    encode('relief',normal,1024,True)
