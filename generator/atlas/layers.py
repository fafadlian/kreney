"""Build atlas raster layers and per-land climate stats from the climate grids."""
import numpy as np, json, csv, os
from PIL import Image
G='/home/user/v7work/generator/'
OUT='/home/user/atlas/out/layers'; os.makedirs(OUT,exist_ok=True)
c=np.load(G+'climate_main.npz'); k=np.load(G+'climate_classes_main.npz')
lab=np.load(G+'lands_main.npz')['lab'].astype(int)
Tm=c['Tm'].astype(np.float32); Pm=c['Pm'].astype(np.float32)
land=c['l3']; lake=c['lake']; e3=c['e3']; ice=c['ice3']
m=land & ~lake
H,W=m.shape
DAYS=np.array([31,28,31,30,31,30,31,31,30,31,30,31],np.float32)

# --- snow: monthly degree-day snowpack, 3-year spin-up, Jan..Dec ---
swe=np.zeros((H,W),np.float32); S=np.zeros((12,H,W),np.float32)
for yr in range(4):
    for i in range(12):
        T=Tm[i]; f=np.clip((1-T)/3,0,1)
        swe+=Pm[i]*f
        melt=np.clip(T,0,None)*3.5*DAYS[i]
        swe=np.maximum(swe-melt,0)
        if yr==3: S[i]=swe
snow=(S>10)&m[None]
perm=snow.all(0)|(ice&m)
# occasional snow: cold, wet month where snow falls on some days but does not lie all month
occ=(Tm<3.5)&(Pm>10)&m[None]
nsnow=snow.sum(0)

def hexrgb(h): h=h.lstrip('#'); return tuple(int(h[i:i+2],16) for i in (0,2,4))
def save(rgb,alpha,name,lossless=False):
    a=np.dstack([rgb.astype(np.uint8),(alpha*255).astype(np.uint8)])
    Image.fromarray(a,'RGBA').save(f'{OUT}/{name}.webp',quality=82,lossless=lossless,method=6)
def ramp(v,stops):
    xs=np.array([s[0] for s in stops],np.float32); cs=np.array([hexrgb(s[1]) for s in stops],np.float32)
    out=np.zeros(v.shape+(3,),np.float32)
    for ch in range(3): out[...,ch]=np.interp(v,xs,cs[:,ch])
    return out

# relief: hypsometric tint + hillshade
gy,gx=np.gradient(e3,3000.0)
sl=np.arctan(np.hypot(gx,gy)); asp=np.arctan2(-gx,gy)
az,alt=np.radians(315),np.radians(40)
hs=np.clip(np.sin(alt)*np.cos(sl)+np.cos(alt)*np.sin(sl)*np.cos(az-asp),0,1)
HYP=[(0,'#5f8f5a'),(200,'#86a868'),(600,'#c2c08a'),(1200,'#c9a877'),(2000,'#a98a6e'),(3000,'#d8d0c8'),(4500,'#ffffff')]
rgb=ramp(e3,HYP)*(0.55+0.6*hs[...,None]); rgb=np.clip(rgb,0,255)
save(rgb,m.astype(float),'relief')

def cat(arr,csvf,name):
    rows=list(csv.DictReader(open(csvf))); pal=np.zeros((256,3),np.uint8)
    for r in rows: pal[int(r['value'])]=hexrgb(r['colour'])
    used=set(np.unique(arr[m]).tolist())
    save(pal[arr],(m&(arr>0)).astype(float),name,lossless=True)
    return [{'v':int(r['value']),'code':r.get('code',''),'name':r['name'],'c':r['colour']} for r in rows if int(r['value']) in used]
LEG={}
LEG['koppen']=cat(k['kop'],'/home/user/kreney/data/legends/koppen_classes.csv','koppen')
LEG['biome']=cat(k['bio'],'/home/user/kreney/data/legends/biome_classes.csv','biome')

TST=[(-20,'#3b2c8c'),(-10,'#3f6fc7'),(0,'#a7d3ef'),(8,'#e8f1c8'),(15,'#f6d77c'),(22,'#ef8a3c'),(30,'#c0262b'),(36,'#6e0d24')]
PST=[(0,'#f7f1e1'),(10,'#e9e2b8'),(30,'#c2dba0'),(60,'#7fc29b'),(100,'#3fa3b7'),(170,'#2a6db3'),(280,'#3b3c99'),(450,'#2a0f5c')]
for i in range(12):
    save(ramp(Tm[i],TST),m.astype(float),f'temp_{i+1:02d}')
    save(ramp(Pm[i],PST),m.astype(float),f'rain_{i+1:02d}')
    s=snow[i]; o=occ[i]&~s&~perm
    rgb=np.zeros((H,W,3),np.float32); rgb[:]=hexrgb('#ffffff'); rgb[perm]=hexrgb('#9fd3ff'); rgb[o]=hexrgb('#c9c2e8')
    save(rgb,(s|perm|o).astype(float)*0.95,f'snow_{i+1:02d}',lossless=True)
# snow base: relief greyed
g=(0.35+0.65*hs)*170+40; save(np.dstack([g,g*1.02,g*1.05]),m.astype(float),'grey')
LEG['temp']=[[a,b] for a,b in TST]; LEG['rain']=[[a,b] for a,b in PST]; LEG['relief']=[[a,b] for a,b in HYP]

# --- per-land stats ---
L=json.load(open(G+'lands.json')); L=L if isinstance(L,list) else L['lands']
stats={}
for l in L:
    i=l['id']; sel=(lab==i)&m
    if sel.sum()==0: sel=(lab==i)
    n=int(sel.sum())
    if n==0: continue
    t=[round(float(Tm[j][sel].mean()),1) for j in range(12)]
    p=[int(round(float(Pm[j][sel].mean()))) for j in range(12)]
    sf=[round(float(snow[j][sel].mean()),2) for j in range(12)]
    stats[f'LDS-{i+0:04d}']=dict(t=t,p=p,snow=sf,perm=round(float(perm[sel].mean()),3),
        snow_months=round(float(nsnow[sel].mean()),1),occ=[round(float((occ[j]&~snow[j])[sel].mean()),2) for j in range(12)],emax=int(e3[sel].max()),emean=int(e3[sel].mean()))
json.dump({'legend':LEG,'stats':stats,'bounds':[-1980,-1559,2088,1540]},open('/home/user/atlas/out/climate.json','w'))
print('lands',len(stats),'perm snow km2',int(perm.sum()*9),'any-snow km2',int((nsnow>0).sum()*9))
print('occasional by month km2',[int((occ[i]&~snow[i]).sum()*9) for i in range(12)]);print('snow area by month km2',[int(snow[i].sum()*9) for i in range(12)])
