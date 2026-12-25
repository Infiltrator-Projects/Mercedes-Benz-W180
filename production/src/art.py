"""HAL • Procedural automotive finishes, 25 December 2026.
Draw geometry in game texels. The second pass encodes gloss and tooling depth
in independent channels. No pictures, samples, installed fonts or network input.
"""
import design as D
from math import sin,cos,tau
passenger=hasattr(D,'R')
layout=D.R if passenger else D.AT
spec=getattr(D,'P',{})
pack=spec.get('pack','O305')
series=spec.get('series',0)
vintage=pack=='Pioneers' or pack.startswith('Benz')
coach='street' in layout
mb=spec.get('brand','MB')=='MB'
letters=dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
'699f999 e99e99e 7888887 e99999e f88e88f f88e888 788b997 999f999 e44444e 7111196 99aca99 888888f 9ff9999 9ddbb99 6999996 e99e888 69999a5 e99ea99 788611e e444444 9999996 9999966 99999f6 9966699 9996444 f11248f 6999996 2622227 e11248f e11611e 1399f11 f88e11e 688e996 f112444 6996996 6997116'.split()))
def mix(c,l):
    return ''.join(f'{max(0,min(255,round(int(c[i:i+2],16)*l+max(0,l-1)*73))):02x}' for i in (0,2,4))
def draw(index,control=False):
    swatch=spec['paints'][str(index)] if passenger else {}
    paint=swatch['rgb'] if passenger else ('bb3032' if pack=='O305' else D.colours[index])
    role=swatch.get('service',0)
    buf=['<svg xmlns="http://www.w3.org/2000/svg" width="4096" height="4096" viewBox="0 0 1024 1024">','<defs>']
    emit=buf.append
    def ramp(key,inks,axis='y'):
        radial=axis=='r'
        kind='radialGradient' if radial else 'linearGradient'
        va={'r':' cx="42%" cy="36%" r="62%"','y':' x2="0" y2="1"','x':' x2="1" y2="0"','d':' x2=".24" y2="1"'}[axis]
        emit(f'<{kind} id="{key}"{va}>')
        stops=inks.split()
        for i,c in enumerate(stops):emit(f'<stop offset="{i/(len(stops)-1):.5f}" stop-color="#{c}"/>')
        emit(f'</{kind}>')
    ramp('coat',' '.join(mix(paint,x) for x in (.71,1,1.12,1.04,1.18,1.02,.95,.88,.72,.57)))
    ramp('deck',' '.join(mix(paint,x) for x in (.72,1.03,1.09,1.02,1.02,1.11,.71)),'x')
    ramp('nickel','63532f ffe6a0 e6bd60 fff6cb 9d6a20 583b12 f4d383 a27439' if vintage else '485563 b4c1c3 f7fcff d3e1e7 74818c 303842 1d2832 8e9da2 dfe6e2 a1aaaa')
    ramp('glass','162127 394e5e 6e8b99 94abb4 516874 314755 233740 18262e 101b22','d')
    ramp('rubber','10131a 292b30 393b3d 191b1d 101112 25272a 18191b','r')
    ramp('lens','fffef0 e8ece5 98b1bf 526977 d1d9d9 f5f9ff 717979 1a2024','r')
    ramp('stop','5d1215 b4201d f85c4a b30d0b 710d12 e52622 5f1010')
    ramp('amber','a34113 ffa629 fff7b2 fb850e a93805')
    ramp('blue','121d69 123bd6 47bcff 2758fd 09238d')
    ramp('ivory','c5b99d f8f3dc fff7df f1e6ce d4c4ab')
    ramp('hide','361b10 8e4e31 b57350 6d3927 3b1e19')
    ramp('ash','593824 96613e b78253 805136 69402b')
    ramp('iron','242d32 56626b 242b31 15191d 3b4248')
    emit('</defs>')
    # Specular response and relief are independent of body colour and painted highlights.
    materials={'nickel':(225,155),'glass':(193,108),'rubber':(21,111),'lens':(199,154),'stop':(157,146),'amber':(149,148),'blue':(175,153),'hide':(51,126),'ash':(45,134),'iron':(67,117),'cut':(15,72),'edge':(164,164),'seat':(174,108),'cloth':(19,120)}
    def ink(c,m):
        if control:
            gloss,z=materials.get(m or c,(111,128))
            return f'#{gloss:02x}{z:02x}00'
        return '#'+c if len(c)==6 and all(i in 'abcdef0123456789ABCDEF' for i in c) else 'url(#'+c+')'
    def box(x,y,a,b,c,r=0,o=1,m=None):
        emit(f'<rect x="{x}" y="{y}" width="{a}" height="{b}" rx="{r}" fill="{ink(c,m)}" opacity="{o}"/>')
    def disc(x,y,r,c,m=None):
        emit(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{ink(c,m)}"/>')
    def line(d,c,b=1,o=1,m=None):
        emit(f'<path d="M{d}" stroke="{ink(c,m)}" stroke-width="{b}" fill="none" opacity="{o}"/>')
    def text(s,x,y,a,b,c,flip=False):
        scale=a/(5*len(s)-1)
        emit(f'<g transform="translate({x+a if flip else x} {y}) scale({-scale if flip else scale} {b/7})">')
        data=[]
        for i,ch in enumerate(s.upper()):
            if ch=='W':
                data.append(f'M{i*5} 0h.87v5.13L{i*5+2} 3.52l1.13 1.61V0H{i*5+4}v6.15l-.96 .85L{i*5+2} 5.45l-1.04 1.55L{i*5} 6.15Z')
                continue
            for j,mask in enumerate(letters.get(ch,'')):
                for bit in range(4):
                    if int(mask,16)&(8>>bit):data.append(f'M{i*5+bit} {j}h1.02v1.02h-1.02Z')
        emit(f'<path fill="{ink(c,"edge")}" d="{"".join(data)}"/></g>')
    def crest(x,y,r):
        disc(x,y,r,'nickel');disc(x,y,r*.915,'18222a','iron')
        for i in range(3):
            emit(f'<g transform="translate({x} {y}) rotate({120*i}) scale({r})"><path fill="{ink("nickel",None)}" d="M0 -.97L.097 -.04L0 .109L-.097 -.04Z"/><path fill="{ink("f1f6fa","edge")}" d="M0 -.97V.08L-.097 -.04Z"/></g>')
    def glass(x,y,a,b,seats=2):
        box(x,y,a,b,'10171c',b*.062,m='cut')
        box(x+2,y+2,a-4,b-4,'glass',b*.05)
        for i in range(seats):
            k=x+a*(i+.5)/seats
            box(k-.135*a/seats,y+.49*b,.27*a/seats,.26*b,'14232e',3,.72,'seat')
            box(k-.20*a/seats,y+.73*b,.40*a/seats,.23*b,'16252d',3,.8,'seat')
        for q,l in [(.19,.081),(.29,.018),(.73,.16)]:
            emit(f'<path d="M{x+q*a} {y+3}h{l*a}l{-a*.15} {b-6}h{-l*a}Z" fill="{ink("d9f4ff","glass")}" opacity=".14"/>')
        box(x+4,y+3,a-8,1.4,'e2fafb',0,.5,'glass')
    def wheel(n):
        x=w/2;y=h/2;r=min(x,y)
        for a,c in [(1,'rubber'),(.944,'101215'),(.932,'rubber'),(.778,'34383c'),(.756,'rubber'),(.693,'0f1215'),(.666,'nickel'),(.609,'iron'),(.56,'141921')]:disc(x,y,a*r,c,'rubber' if a>.68 else None)
        for i in range(64):
            t=i*tau/64
            disc(x+.89*r*cos(t),y+.89*r*sin(t),.65,'4a4d4c','rubber')
        count=10 if n=='wheel' else 16 if n=='hub' else 28 if series==12 else 30 if series==2003 else 10 if series>=200 else 15
        for i in range(count):
            emit(f'<g transform="translate({x} {y}) rotate({360*i/count})">')
            box(-r*.055,-r*.61,r*.11,r*.43,'nickel',1.1)
            box(-r*.04,-r*.57,r*.022,r*.32,'f6fffa',0,.76,'edge')
            emit('</g>')
        for a,c in [(.44 if n!='alloy' else .31,'nickel'),(.39 if n!='alloy' else .235,'coat' if n=='hub' else 'iron')]:disc(x,y,a*r,c)
        studs=10 if n=='wheel' else 5
        for i in range(studs):
            t=tau*i/studs;u=x+.27*r*cos(t);v=y+.27*r*sin(t)
            disc(u,v,3.1,'12191e','cut');disc(u,v-1,2.1,'nickel')
        if mb and not vintage:crest(x,y,r*.151)
        else:disc(x,y,r*.145,'nickel')
    def radiator():
        clean=passenger or getattr(D,'old',False)
        box(0,0,w,h,'nickel' if clean else 'iron',4)
        box(4,4,w-8,h-8,'10151a',3,m='cut')
        pitch=6 if passenger else 9 if clean else 16
        for i in range(7,w-5,6 if clean else 12):box(i,5,1.35,h-10,'343b40',m='iron')
        for j in range(7,h-5,pitch):
            box(5,j,w-10,pitch*.42,'nickel' if clean else 'iron')
            box(5,j,w-10,.9,'becad0',0,.75,'edge')
        if mb:
            box(w*.49,3,w*.02,h-6,'nickel')
            if series in (207,212,222,463) or not clean:
                for j in (.34,.65):box(4,j*h,w-8,h*.057,'nickel')
        if spec.get('brand')=='Ford':
            box(w*.32,h*.29,w*.36,h*.42,'nickel',23);box(w*.33,h*.31,w*.34,h*.38,'113371',21)
            text('FORD',.38*w,.41*h,.24*w,.18*h,'fafafa')
        if series==12:text('DMC',.30*w,.34*h,.40*w,.32*h,'fafafa')
    def light(n):
        tail=n in ('lampL','lampR')
        if tail:
            box(0,0,w,h,'stop');box(0,.19*h,w,.24*h,'amber')
            box(.08*w if n=='lampL' else .74*w,.19*h,w*.18,h*.24,'lens')
        elif n!='guard':
            box(0,0,w,h,'lens')
            pairs=[(.5,.5,.48)]
            if n not in ('head',) and series not in (114,115,210):
                pairs=[(.5,.26,.25),(.5,.74,.25)] if series in (111,112) else [(.255,.5,.452),(.682,.5,.414)]
                box(.885*w,0,.115*w,h,'amber')
            for u,v,r in pairs:
                disc(u*w,v*h,h*r,'nickel');disc(u*w,v*h,h*r*.91,'lens')
                box(w*u-h*r*.56,v*h-h*r*.54,h*r*1.1,h*r*.18,'ffffff',2,.75,'lens')
        for i in range(2,w,4):box(i,0,1,h,'ffffff',0,.27,'edge')
        for i in range(3,h,6):box(0,i,w,1,'252935',0,.41,'cut')
    def fabric(n):
        if n in ('planks','timber') or (vintage and n=='extraL'):
            steps=4 if n=='timber' else 9
            for j in range(steps):
                y=j*h/steps
                box(0,y,w,1.9,'291906',0,.71,'cut');box(0,y+2,w,.9,'ffdd9d',0,.61,'edge')
                for k in range(3):
                    a=(j*47+k*93)%int(.43*w)
                    line(f'{a} {y+5+k*4} q27 -3 88 0 t96 0','5b310f',1,.34,'ash')
                for a in (.04,.41,.92):disc(a*w,y+h/steps*.5,1.6,'nickel')
        elif n=='canvas':
            for j in range(8):
                x=j*w/8
                line(f'{x} 1 q{w/16} {h*.21} {w/8} 0 M{x+2} 0q-3 {h*.64} 0 {h}','332f28',3,.65,'cut')
                disc(x+7,h-8,3.6,'nickel');disc(x+7,h-8,1.9,'1c1e21','cut')
        else:
            for i in range(4,w-3,12):
                line(f'{i} 0V{h}','331b16',1.6,.76,'cut')
                line(f'{i+2} 0V{h}','f7c08e',1,.52,'edge')
            for j in (7,h-7):box(0,j,w,1.1,'edbc86',0,.7,'edge')
    def car(n):
        if n in ('left','right'):
            for u in (.387,.736,.836):
                box(0,u*h,w,1.45,'14161a',0,.64,'cut')
                box(0,u*h-1.4,w,1,'f9fcff',0,.41,'edge')
            if role:
                stripe=['','206246' if series<200 else '234b91','c03224','d79b2f'][role]
                box(0,h*.464,w,.188*h,stripe)
                for y in (.463,.644):box(0,y*h,w,1.7,'f4df8c' if role==1 else 'fefbf0')
                text(['','POLIZEI','RETTUNG','TAXI'][role],w*.369,h*.515,w*.262,h*.095,'fffef0' if role!=3 else '201e1a',n=='right')
            for v in swatch['seams']:
                u=v*w
                line(f'{u} {h*.312}q-4 58 -1 {h*.508}','101920',1.6,.82,'cut')
                line(f'{u+1.6} {h*.312}q-4 58 -1 {h*.508}','ffffff',.93,.48,'edge')
        if n in ('wind','rear','sideL','sideR'):
            glass(0,0,w,h)
            if n=='rear':
                for j in range(17,h-6,8):box(4,j,w-8,.68,'c58263',0,.65,'glass')
            if n=='wind':
                for i in (.07,.5):line(f'{w*i} {h-6}l{w*.26} {-h*.19}','101315',2.4,1,'iron')
        if n in ('lampL','lampR','lamps','square','guard'):light(n)
        if n in ('extraL','extraR') and role==2:
            box(0,0,w,h,'coat')
            for u in (.04,.514):
                glass(u*w,.187*h,.445*w,.575*h,0)
                box(u*w+4,.36*h,.445*w-8,.36*h,'c1d4d6',2,.85,'glass')
                for i in range(1,18):box((u+.024*i)*w,.36*h,1,.355*h,'708f98',0,.63,'glass')
        elif n in ('extraL','extraR','canvas','tuft'):fabric(n)
        if n in ('plate','badge'):
            text(spec['mark'],.07*w,.247*h,.86*w,.504*h,'e5ecea' if n=='plate' else '151d24')
        if n=='star' and mb:crest(w/2,h/2,.474*w)
        if n=='cowl':
            for j in range(6,w-5,6):box(j,3,2,h-6,'101114',1,m='cut')
    def bus(n):
        city=pack=='O305'
        if n in ('street','door'):
            box(0,h*.548,w,h*(.30 if city else .04 if pack=='O302' else .161),'coat')
            box(0,.85*h,w,.105*h,'coat')
            for v in (.54,.953,.981):box(0,v*h,w,2,'nickel')
            if pack=='O302':line('86 163h388l-35 14h470','coat',7)
            for i in range(317,800,121):
                box(i,144,1.5,99,'25272a',0,.71,'cut')
                box(i+14,201,14,4,'nickel',1)
            for a,b in D.LEFT if n=='street' else D.GLASS:
                x=a*w/11;span=(b-a)*w/11
                glass(x,20,span,110,2)
                box(x+3,43,span-6,2.4,'iron')
                if not city:
                    for i in range(5):box(x+4+i*2.2,24,1.6,55-i*3,'c5b794',0,.72,'glass')
            if n=='door':
                for a,b in D.DOORS:
                    x=a*w/11;span=(b-a)*w/11
                    box(x,18,span,h-19,'111a1c',4,m='cut')
                    box(x+2,20,span-4,h-25,'ivory',3)
                    box(x+2,.85*h,span-4,24,'coat')
                    for j in range(2 if city else 1):
                        z=span/(2 if city else 1)
                        glass(x+j*z+3,24,z-6,190 if city else 105,0)
                    box(x+6,149,10,3,'nickel')
            if city:text('STADTBUS',369 if n=='street' else 447,163,124,15,'f9efd4',n=='door')
            for j in range(8):box(854,186+j*3,112,1.5,'242a2f',m='cut')
            for i in (41,289,548,886):box(i,222,9,4,'amber',1)
        if n in ('front','rear'):
            box(0,150,w,85 if city else 31,'coat');box(0,236,w,24,'coat')
            glass(9,35,w-18,106,2 if n=='front' else 0)
            if n=='front':
                box(123,35,4,105,'iron')
                for i in (24,137):line(f'{i} 140l84 -36','101820',3)
            if city:
                box(41,4,168,29,'151712',3,m='cut')
                text('12 BAHNHOF' if n=='front' else '12',53 if n=='front' else 110,10,143 if n=='front' else 29,17,'fff2c8')
            else:box(28,12,194,7,'nickel')
            text('O '+pack[1:],102,158,46,10,'f5f2e3')
            if n=='rear':
                for i in range(6):box(28,190+4*i,194,1.9,'iron',m='cut')
            for i in (11,207):box(i,228,32,12,'stop' if n=='rear' else 'lens',3)
            box(0,259,w,12,'iron');box(0,259,w,3,'nickel')
        if n=='roof':
            for i in range(49,990,113):box(i,4,1.4,h-8,'817e72',m='cut')
            for i in range(6):box(48,53+16*i,w-96,2,'fff6df',m='edge')
        if n=='sign':text('12 BAHNHOF',12,11,w-24,h-22,'121a1c')
    def commercial(n):
        if n in ('screen','bay','cab'):
            glass(2,2,w-4,h-4,2 if n!='cab' else 1)
            if n=='cab':box(w*.248,3,5,h-6,'iron')
            if n=='bay':box(4,h*.29,w-8,4,'nickel')
            if n=='screen':
                if getattr(D,'old',False):box(w/2-3,2,6,h-4,'nickel')
                disc(339,151,29,'121519','iron');disc(339,151,25,'23313b','glass')
                line('313 147l26 8 26 -8M339 155v19','16181a',4)
                for i in (31,243):
                    line(f'{i} 197l76 -60m-44 21l133 -53','171a20',5)
                    line(f'{i} 195l76 -60','a8b2b5',1)
        if n=='panel':
            for i in (5,w-7):
                box(i,0,2,h,'121b23',0,.72,'cut')
                box(i+2,0,1,h,'fafef3',0,.6,'edge')
            for j in (11,h-21):
                box(6,j,w-12,2,'0b141b',0,.51,'cut')
                box(6,j+2,w-12,1,'fafdfd',0,.56,'edge')
            for i in (8,w-21):
                for j in (37,h-68):
                    box(i,j,13,27,'nickel',2)
                    for k in (6,20):disc(i+6,j+k,1.9,'18212a','cut')
        if n=='shutter':
            for y in range(5,h-12,9):box(4,y,w-8,7.8,'nickel',1)
            box(w/2-33,h-32,66,18,'iron',3);box(w/2-25,h-29,50,7,'nickel',2)
        if n in ('planks','canvas','timber'):fabric(n)
        if n in ('belt','door'):
            for i in (6,h-9):
                box(0,i,w,2,'192126',0,.62,'cut');box(0,i+2,w,1,'f4f8fa',0,.47,'edge')
            if n=='door':
                box(11,0,2,h,'11181b',m='cut');box(w-14,0,2,h,'11181b',m='cut')
                box(46,27,72,12,'iron',4);box(49,26,66,8,'nickel',3)
        if n=='vents':
            for i in range(9,w-9,15):
                box(i,4,8,h-8,'12191d',3,m='cut');box(i+8,6,1.7,h-12,'cad3d4',1,.7,'edge')
        if n=='badge' and not vintage:crest(w/2,h/2,min(w,h)*.484)
        if n=='plate':text('HH B '+(pack[1:] if coach else D.code),8,8,w-16,h-16,'121821')
        if n=='head':light(n)
    box(0,0,1024,1024,'232a30',m='iron')
    base=dict(black='16191c',tire='rubber',tread='rubber',silver='nickel',sill='iron',cowl='iron',chrome='nickel',steel='777e83',mirror='glass',plate='1a2028' if passenger else 'ivory',handle='nickel',hub='rubber',alloy='rubber',wheel='rubber',well='13171b',underside='iron',extraL='ash' if vintage else 'hide',extraR='hide',canvas='797565',tuft='hide',guard='amber',blue='blue',bonnet='deck',boot='deck',roof='ivory' if coach else 'deck',lacquer='deck',badge='nickel' if passenger else 'iron',star='iron',street='ivory',door='ivory' if coach else 'coat',front='ivory',rear='ivory' if coach else 'glass',sign='ivory',shutter='iron',planks='ash',red='db2412',white='fffaee',ruby='coat')
    if series in (105,110,111,112,114,115,116,120,121,123,128,180,136,142,150,191):base.update(frontbar='nickel',rearbar='nickel')
    for n,(x,y,w,h) in layout.items():
        rev=n=='right' or (coach and n=='door')
        inv=n=='right' and series in (114,115,116,123,124,126,140,201,202,210)
        emit(f'<g id="part_{n}" transform="translate({x+rev*w} {y+inv*h}) scale({-1 if rev else 1} {-1 if inv else 1})">')
        box(-2,-2,w+4,h+4,base.get(n,n if n in ('iron','rubber','ivory','amber') else 'coat'))
        if n in ('wheel','hub','alloy'):wheel(n)
        if n=='grille':radiator()
        if n=='tread':
            for i in range(1,5):box(w*i/5-1,0,2,h,'0e0f10',m='cut')
            for j in range(1,h-5,8):
                for i in range(5):line(f'{i*w/5} {j}l{w/5-1} {4 if i<3 else -3}','111315',1.7,1,'cut')
        if passenger:car(n)
        else:
            if coach:bus(n)
            commercial(n)
        emit('</g>')
    return '\n'.join(buf+['</svg>'])
