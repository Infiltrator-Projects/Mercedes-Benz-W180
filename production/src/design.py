from pathlib import Path
import json
P=json.loads(Path(__file__).with_name('pack.json').read_text())
K=P['pack'];ID=P['id'];V=P['vehicles'];MAT='Enamel_'+ID
R=dict(left=(5,5,657,196),right=(5,823,657,196),bonnet=(5,210,226,211),roof=(240,210,205,211),boot=(454,210,208,211),
 nose=(5,430,324,91),tail=(338,430,324,91),wind=(5,530,324,101),rear=(338,530,324,101),sideL=(5,640,324,74),sideR=(338,640,324,74),
 frontbar=(5,723,324,29),rearbar=(338,723,324,29),chrome=(5,761,325,18),black=(339,761,167,18),blue=(515,761,66,18),mirror=(590,761,72,18),
 sill=(5,788,324,26),cowl=(338,788,205,26),handle=(552,788,110,26),
 hub=(672,5,176,176),alloy=(857,5,162,162),grille=(672,190,215,112),star=(896,176,74,74),silver=(979,176,40,74),plate=(896,259,123,43),
 lamps=(672,311,169,81),square=(850,311,169,81),lampL=(672,401,169,60),lampR=(850,401,169,60),
 tread=(672,470,68,216),underside=(749,470,124,108),well=(882,470,137,108),
 stripe=(749,587,270,28),badge=(749,624,270,132),guard=(672,695,68,61),extraL=(672,765,347,122),extraR=(672,896,347,123))
if K=='Pioneers':
 R=dict(extraL=(6,6,498,226),extraR=(516,6,502,226),tuft=(6,245,498,225),lacquer=(516,245,502,225),
   grille=(6,483,235,219),lamps=(253,483,219,219),guard=(484,483,234,219),canvas=(732,483,286,219),
   black=(6,715,322,114),tread=(341,715,271,114),chrome=(625,715,194,114),silver=(832,715,186,114),
   bonnet=(6,842,445,176),nose=(464,842,295,176),frontbar=(772,842,246,176))
font={k:[format(int(c,32),'05b') for c in v] for k,v in zip('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ',
'ehjlphe 4c4444e eh1248v u11e11u 26aiv22 vggu11u 6gguhhe v124888 ehhehhe ehhf11c ehhvh h'.split()[:10]+
'ehhvhhh uhhuhhu eggggge uhhhhhu vgguggv vgguggg eggnhhe hhhvhhh e44444e 71111he hikokih ggggggv hrlhhhh hpljhhh ehhhhhe uhhuggg ehhhloe uhhukih fgg e11u v444444 hhhhhhe hhh hha4 hhhlllh hha4ahh hha4444 v1248gv'.replace('fgg e','fgge').replace('hhh hh','hhhhh').split())}
