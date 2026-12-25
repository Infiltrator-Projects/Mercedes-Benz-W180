"""HAL • 25 December 2026. Pulse train, exhaust resonators and mechanical transients.
The event routing below sample() is kept compatible with the vehicle pack.
"""
from design import *
import numpy as np
import wave
RATE=44100
EVENTS=dict(drive='engine',ignition='engine_start',shutdown='engine_stop',up='engine_gearup',down='engine_geardown',horn='horn')
cfg=globals().get('P',{})
name=cfg.get('pack','O305')
truck='series' not in cfg
antique=name=='Pioneers' or name.startswith('Benz')
small=name.startswith(('L60','O309','T1'))
cyl=cfg.get('cylinders',1 if antique else 4 if small else 8 if name in ('SK2629','O303') else 6)
rps=cfg.get('rpm',22)
seed=int(ID)*101
tau=np.pi*2
def sample(tag,duration):
    frames=round(duration*RATE)
    t=np.arange(frames)/RATE
    spectral=np.fft.rfftfreq(frames,1/RATE)
    rng=np.random.Generator(np.random.PCG64(seed+list(EVENTS).index(tag)))
    tint=(seed%71)/70.
    def ramp(origin,span):
        u=np.clip((t-origin)/span,0,1)
        return u*u*(3-2*u)
    def voice(x,centre,width):
        # Periodic convolution keeps the two ends of a looping bed contiguous.
        kernel=np.exp(-.5*((spectral-centre)/width)**2)
        kernel*=np.minimum(spectral/36,1)**2
        y=np.fft.irfft(np.fft.rfft(x)*kernel,n=frames)
        return y/max(y.std(),1e-8)
    def air(fc,bw):
        return voice(rng.standard_normal(frames),fc,bw)
    def tap(at,base,decay):
        u=np.maximum(t-at,0)
        return (np.sin(tau*base*u)+.54*np.sin(tau*base*2.23*u)+.22*np.sin(tau*base*4.61*u))*np.exp(-decay*u)
    if tag in ('drive','ignition','shutdown'):
        idle=4.7 if antique else 10.6 if truck else 12.5
        if tag=='drive':
            turns=round(rps*duration/2)*2
            crank=turns*t/duration+(.024 if antique else .008)*np.sin(tau*t*2/duration)+.003*np.sin(tau*t*11/duration)
            fired=1.
        else:
            if tag=='ignition':
                fired=ramp(.34,.19)
                speed=2.6+(idle+4.3)*ramp(.28,.34)-6.9*ramp(.64,.60)
            else:
                speed=idle*(1-ramp(.04,.78))
                fired=1-ramp(.20,.53)
            crank=np.cumsum(speed)/RATE
        # One independently weighted compression and exhaust pulse per cylinder per two turns.
        cycle=(crank*cyl/2)%cyl
        src=0.
        for j in range(cyl):
            distance=(cycle-j+rng.uniform(-.014,.014)+cyl/2)%cyl-cyl/2
            src=src+rng.uniform(.84,1.15)*(np.exp(-.5*(distance/.049)**2)-.48*np.exp(-.5*((distance-.118)/.091)**2))
        low=(81 if truck else 107)+tint*27
        body=voice(src,low,54)
        pipe=voice(src,201+71*tint,97)
        rasp=voice(src,470+152*tint,224)
        breath=air(970,615)*(.27+np.abs(src))
        valves=air(2820,955)*np.maximum(src,0)
        x=body*.49+pipe*.26+rasp*(.19 if truck else .113)+breath*.117+valves*(.29 if truck or antique else .125)
        x+=.058*np.sin(tau*(cyl+1)*crank)+.059*air(118,52)
        x*=fired
        if tag=='ignition':
            x+=(1-ramp(.36,.19))*(.33*np.sin(tau*crank*(34 if antique else 93))+.10*air(520,159)+.24*src)
            x+=.49*tap(.03,340,60)+.31*tap(.432,137,29)
        elif tag=='shutdown':
            x+=.29*tap(.595,128,20)+.18*tap(.758,296,33)+air(1780,810)*(.14 if truck else .042)*ramp(.53,.06)*(1-ramp(.66,.47))
    elif tag in ('up','down'):
        up=tag=='up'
        lag=.113 if up else .17
        hz=(118 if truck else 174)+tint*37
        x=.44*tap(.015,hz,19)+.59*tap(lag,hz*1.38,29)+.16*tap(lag+.021,875,49)
        x+=.21*air(780,446)*np.exp(-t*10)+.13*air(2130,920)*ramp(.04,.05)*(1-ramp(lag,.087))
        x+=.34*np.sin(tau*hz*(t+(-.51 if up else .79)*t*t))*ramp(.02,.05)*(1-ramp(.14,.18))
    elif tag=='horn':
        hz=(190 if antique else 286 if truck else 385)+tint*42
        x=0
        for j,mult in enumerate([1.] if antique else [1.,1.198+.047*tint]):
            a=hz*mult*(t+.0016*np.exp(-t*43)-.00018*np.sin(tau*4*t))
            x+=ramp(j*.014,.027)*sum(g*np.sin(tau*i*a+.36*i*i) for i,g in enumerate([0,1,.75,.46,.34,.26,.15,.06]))
        x=(x+.063*air(1690,550))*(1-ramp(.34 if antique else .56,.166))
    elif tag=='siren':
        lo=round((410+35*tint)*duration/2)*2/duration
        hi=round(lo*4/3*duration/2)*2/duration
        selector=np.tanh(21*np.sin(tau*2*t/duration))
        x=0
        for f,gate in ((lo,(1+selector)/2),(hi,(1-selector)/2)):
            a=tau*f*t
            x+=gate*(np.sin(a)+(.29+.15*((seed%997)/997))*np.sin(2*a+.6)+(.16+.11*tint)*np.sin(3*a)+.081*np.sin(5*a))
    else: raise KeyError(tag)
    loop=tag in ('drive','siren')
    if loop:x-=np.mean(x)
    else:x*=ramp(0,.009)*(1-ramp(duration-.082,.081))
    x=np.tanh(x*.92)
    if loop:
        i=np.argmin(abs(x[:2048]-np.roll(x,1)[:2048])+.003*abs(x[:2048]))
        x=np.roll(x,-int(i))
    pcm=np.rint(25900*x/np.max(abs(x))).astype('<i2')
    with wave.open('sounds/'+tag+'.wav','wb') as file:
        file.setparams((1,2,RATE,frames,'NONE','PCM'))
        file.writeframes(pcm.tobytes())

def audio():
    Path('sounds').mkdir(exist_ok=True)
    events=[]
    sounds=dict(EVENTS)
    if any(v['siren'] for v in V.values()):
        sounds['siren']='emergency'
        EVENTS['siren']='emergency'
    for (name,key),secs in zip(sounds.items(),[2,1.44,1.24,.37,.45,.74,1.60]):
        sample(name,secs)
        vol={'horn':.77,'up':.29,'down':.31}.get(name,.63)
        events.append(f'$EVENT3D v{ID}_{name}\nDISTANCE_HEAR {400 if name=="siren" else 175 if name=="horn" else 110}\nVOLUME {vol}\nVARIATIONS 1\nCAPACITY_PER_VARIATION 24\nsounds/{name}.wav\n')
    Path('customsounds3d.ini').write_text('\n'.join(events+['$END','']))
    for folder,v in V.items():
        params=['$FLOAT wobble 0']
        for name,key in sounds.items():
            if name=='siren' and not v['siren']:continue
            params.append(f'$TEXT {"loop" if name=="siren" else "sound"}_{key} {ID}/v{ID}_{name}')
        speeds=v.get('gears',[round(v['speed']*(i/P['gears'])**1.37,3) for i in range(1,P['gears']+1)])
        for i,s in enumerate(speeds,1):
            for k,x in [('maxspeed',s),('frq_add',.55 if i==1 else .78),('frq_mul',.94 if i==1 else .71),('vol_add',.76),('vol_mul',.31)]:
                params.append(f'$FLOAT gear{i}_{k} {x}')
        (Path(folder)/'custom_params.ini').write_text('\n'.join(params+['$END','']))
