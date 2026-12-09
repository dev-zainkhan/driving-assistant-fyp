import cv2, numpy as np, zipfile, io
from pathlib import Path
R=Path(r'D:\fyp-cld'); v=next((R/'server/data/video_cache').glob('abc-*.mp4'))
c=cv2.VideoCapture(str(v)); c.set(1,686); ok,f=c.read(); assert ok
f=cv2.resize(f,(1280,720),interpolation=cv2.INTER_LANCZOS4); h,w=f.shape[:2]
yy,xx=np.mgrid[:h,:w]; d=np.hypot((xx-w/2)/(w*.2),(yy-h*.62)/(h*.32)); m=np.clip(1.5-d*.75,0.02,1)[...,None]
far=cv2.GaussianBlur(f,(0,0),13)
g=f.astype(float)
M=np.array([[.367322,.860646,-.227968],[.280085,.672501,.047413],[-.01182,.04294,.968881]])
out=dict(normal=g, side=g*m, night=np.clip((g/255)**1.5*255*.2,0,255), far=far, colour=np.clip(g[...,::-1]@M.T,0,255)[...,::-1])
for k,i in out.items(): cv2.imwrite(f'v_{k}.jpg',i.astype(np.uint8),[1,90])
z=zipfile.ZipFile(R/'docs/pitch/Driving Assistant Pitch v2.pptx')
Path('med').mkdir(exist_ok=True)
for n in z.namelist():
    if 'media/' in n and z.getinfo(n).file_size: Path('med',Path(n).name).write_bytes(z.read(n)); print(n,z.getinfo(n).file_size)
