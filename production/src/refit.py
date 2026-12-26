"""Constrain the game body and glazing together, without moving animation origins.
Requires NumPy and SciPy. The inputs are dimensionless survey tracings, in grid
pixels (ground, sill, then front to rear outline). The source JPGs aren't used
at build time. Only measured end views contribute to transverse displacement.
"""
from pathlib import Path
import json
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from photo_refit import fade, sample, extent, fair

spec = json.loads(Path(__file__).with_name('profiles.json').read_text())

def mask(hi,lo):
    t = np.linspace(1,0,401)[:,None]
    b = ((t<=hi)&(t>=lo)).astype('uint8')
    return b,None,{'box_xywh':(0,0,b.shape[1],b.shape[0])}

def end(widths):
    z = np.linspace(0,1,401)[::-1]
    w = np.interp(z,[0,.2,.45,.63,.78,.89,.975,1],[.93,.96,*widths,0.46])
    b = (np.abs(np.linspace(-1,1,501))<=w[:,None]).astype('uint8')
    return b,None,{'box_xywh':(0,0,501,401)}

def unit(v):
    return v/np.maximum(1.e-14,np.linalg.norm(v,axis=-1,keepdims=True))

def refit(k,level,groups):
    if level not in ('main','lod1','lod2'):return groups
    tag = spec['map'][k]
    conf = spec['profiles'][tag]
    kind = spec['kind']
    pieces = [(name,rows) for name,rows in groups.items() if rows and name.lower() in ('body','glass','shell','coachwork','windows','cabin')]
    if not pieces:raise ValueError((k,list(groups)))
    blocks = [r for _,rows in pieces for r in rows]
    raw = np.concatenate([row[0].reshape(-1,3) for row in blocks])
    xyz,take = np.unique(raw,axis=0,return_inverse=True)
    xmin,_,back = xyz.min(0)
    xmax,H,front = xyz.max(0)
    wheels = [np.concatenate([r[0].reshape(-1,3) for r in rows])
              for name,rows in groups.items() if rows and name.lower().startswith(('tire','tyre','wheel'))]
    L = front-back
    W = max(xmax,-xmin)*2
    r = np.median([np.ptp(x[:,1])*.5 for x in wheels if np.ptp(x[:,1])>.2]) if wheels else .214*H
    if not np.isfinite(r) or r<.09 or r>.48*H:r=.208*H
    ax = []
    for g in wheels:
        if np.ptp(g[:,2])<2.45*r:
            ax.append(front-.5*(g[:,2].min()+g[:,2].max()))
    if not ax:ax=[.21*L,.79*L]
    ax = np.unique(np.round(ax,4))
    dims = np.array([L,W,H])
    lab = np.stack((front-xyz[:,2],xyz[:,0],xyz[:,1]),1)
    s,y,h = (lab/dims).T
    q = np.linspace(0.,1.,601)
    g,b,*coords = conf['side']
    xx,yy = np.reshape(coords,(-1,2)).T
    xp = (xx-xx[0])/np.ptp(xx)
    yp = (g-yy)/(g-yy.min())
    top = PchipInterpolator(xp,yp)(q)
    lower = np.full_like(q,(g-b)/(g-yy.min()))
    for a in ax:
        d = (q*L-a)/r
        lower=np.minimum(lower,(1-np.sqrt(np.maximum(0,1-d*d)))*r/H)
    sides = mask(top,lower)
    ends = conf.get('ends')
    # Without perpendicular photographs only the side solution is retained.
    cap = end([1.]*5)
    angles = {'side':sides,'front':end(ends[:5]) if ends else cap,
              'rear':end(ends[5:]) if ends else cap}
    d = fair(lab,angles,dims,dict(radius=r,ax=ax))
    if not ends:d[:,:2]=0
    q = np.linspace(0.,1.,121)
    _,want = sample(sides,q,0)
    _,have = extent(s,h,q)
    # Fit a smooth residual along the roof and the horizontal panels. Reject
    # outliers such as the aerial, roof beacon and protruding bonnet star.
    have = nd.percentile_filter(have,42,5)
    error = nd.gaussian_filter1d(np.clip(want-have,-.051,.051),2.25)
    clearance = np.min(np.abs(s[:,None]*L-ax),axis=1)
    lock = fade((np.hypot(clearance/r,h*H/r-1)-1.03)/.34)
    upper = fade((h-.33)/.33)*lock
    crown = H*np.interp(s,q,error)
    taper = fade((1-h)/.065)
    lower = fade((h-.14)/.27)
    d[:,2] = .62*d[:,2]*lower + crown*upper*(.21+.52*fade((h-.72)/.20))*taper
    d[:,1] *= .51
    d[:,0] *= .32
    # Ease front guard returns under the lamps, preserve the middle of
    # the grille and the bumper contact planes.
    u = np.abs(y)
    roll = fade((u-.31)/.17)*fade((h-.20)/.20)*(1-fade((h-.63)/.23))
    delta = (1-fade(s/.11))-(1-fade((1-s)/.10))
    d[:,0] += min(.024,.004*L)*delta*roll*lock
    mod = 1.
    if kind=='truck':
        # Limit the measurement to the cab. Rear decks and motion groups
        # have different datums for each application.
        cab = min(.52,(min(ax)+max(.94,2.55*r))/L)
        mod=(1-fade((s-cab+.085)/.085))*fade((h-.23)/.18)*.71
    elif kind=='open':
        mod=(.20+.17*fade((h-.27)/.32))*(1-fade((h-.73)/.14))
    elif kind=='special':
        mod=.38*(1-fade((s-.31)/.24))
    elif kind=='bus':
        mod=.74
    if any(x in k for x in ('ambulance','hearse','pickup','panel_van','fire','police','kombi','kasten','cabrio')):
        mod=mod*(1-.88*fade((s-.31)/.15))
    if tag in ('x116','x123','x124','a124','s123','s124','c123','c124'):mod=mod*.48
    if tag in ('x110','x111','x112','x114','x115','x120','x121','x105','x128','x180'):mod=mod*.68
    d *= np.broadcast_to(mod,s.shape)[:,None]
    d = np.clip(d,[-.027,-.034,-.055],[.027,.034,.055])
    shift = np.stack((d[:,1],d[:,2],-d[:,0]),1)
    change = shift[take.ravel()]
    pos=0
    for name,rows in pieces:
        result=[]
        for x,uv,n in rows:
            m=x.size//3
            v=x+change[pos:pos+m].reshape(x.shape)
            pos+=m
            # Rotate smoothed normals together with the face, keeping UV seams.
            def face(a):
                return unit(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]))
            a,c=face(x),face(v)
            w = np.cross(a,c)[:,None]
            dot = (a*c).sum(-1)[:,None,None]
            nn = unit(n+np.cross(w,n)+np.cross(w,np.cross(w,n))/np.maximum(1+dot,.1))
            result.append((v,uv,nn))
        groups[name]=result
    assert pos==len(change) and np.isfinite(change).all() and np.max(abs(change))>1e-5
    return groups
