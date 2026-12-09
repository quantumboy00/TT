"""탁구 랠리 편집기용 합성 시험 영상 만들기

탁구대·선수·흰 공을 3D 공간에 놓고 카메라로 찍은 것처럼 그려 50초짜리 mp4를 만듭니다.
들어 있는 장면: 우리 탁구대 포인트 3개(가운데 것은 서브 에이스),
뒤쪽 옆 탁구대 랠리, 공 건네주기(28초), 공 줍기(17~21초), 탁구대 위에 놓인 공(29.5~31초),
공 움직임 번짐, 피부색 머리와 빨간 옷.

필요: python3, numpy, pillow, ffmpeg
사용: python gen_test_video.py side   (옆에서 찍은 영상 → side_r.mp4)
      python gen_test_video.py back   (뒤쪽 높은 곳에서 → back_r.mp4)
끝나면 탁구대 모서리 좌표(원본 픽셀)와 실제 포인트 구간(초)을 출력합니다.
"""
import numpy as np, subprocess, sys, math
from PIL import Image, ImageDraw
view=sys.argv[1]; W,H,FPS,D=1280,720,30,50; G=9.8; EXP=1/60
# ---------- 카메라 ----------
if view=='side': cam=np.array([1.37,-4.0,0.9]); tgt=np.array([1.37,0.9,-0.1])
else:            cam=np.array([-4.5,0.3,3.4]); tgt=np.array([1.5,0.76,-0.3])
fwd=(tgt-cam)/np.linalg.norm(tgt-cam); right=np.cross(fwd,[0,0,1]); right/=np.linalg.norm(right); up=np.cross(right,fwd)
f=W/2/math.tan(math.radians(31))
def P(p):
    v=np.array(p,float)-cam; z=v@fwd; return (W/2+f*(v@right)/z, H/2-f*(v@up)/z, z)
# 우리 탁구대(원점), 옆 탁구대
NB=np.array([0,3.2,0]) if view=='side' else np.array([0,-2.8,0])
# ---------- 공 궤적 ----------
def seg(t0,p0,t1,p1):
    p0=np.array(p0,float);p1=np.array(p1,float);T=t1-t0;vz=(p1[2]-p0[2]+0.5*G*T*T)/T
    return (t0,t1,p0,p1,vz)
def rally(t,server,shots,off=np.zeros(3),last='miss'):
    S=[];ends=[-0.25,2.99]; hz=0.22
    e=ends[server]; Y=0.55
    S.append(seg(t-0.9,[e-0.1*(1 if server==0 else -1),Y,0.05],t-0.45,[e-0.1*(1 if server==0 else -1),Y,0.45]))
    S.append(seg(t-0.45,[e-0.1*(1 if server==0 else -1),Y,0.45],t,[e,Y,hz]))
    own=0.6 if server==0 else 2.14; opp=2.1 if server==0 else 0.64
    S.append(seg(t,[e,Y,hz],t+0.25,[own,0.7,0])); S.append(seg(t+0.25,[own,0.7,0],t+0.6,[opp,0.8,0]))
    side=1-server; tt=t+0.6; pos=[opp,0.8,0]; bounces=[t+0.25,t+0.6]
    for k in range(shots):
        e2=ends[side]; hit=[e2,0.5+0.4*((k*37)%5)/5,hz]
        S.append(seg(tt,pos,tt+0.3,hit)); tt+=0.3
        b=[(2.0+0.3*((k*13)%3)/3) if side==0 else (0.7-0.2*((k*7)%3)/3),0.4+0.6*((k*29)%5)/5,0]
        S.append(seg(tt,hit,tt+0.42,b)); tt+=0.42; bounces.append(tt); pos=b; side=1-side
    # 마지막: 받지 못해 바닥으로
    e2=ends[side]+(0.8 if side==1 else -0.8)
    S.append(seg(tt,pos,tt+0.55,[e2,0.8,-0.76]))
    return [(a+0, b+0, p0+off, p1+off, vz) for (a,b,p0,p1,vz) in S], (t-0.9, tt+0.2)
segs=[];truth=[]
for (t,sv,n) in [(6.0,0,6),(22.0,1,0),(34.0,0,9)]:
    s,tr=rally(t,sv,n); segs+=s; truth.append(tr)
for (t,sv,n) in [(15.0,1,5),(27.0,0,4),(38.5,1,3)]:
    s,_=rally(t,sv,n,off=NB); segs+=s
segs.append(seg(28.0,[-0.45,0.6,0.5],29.0,[3.2,0.7,0.5]))   # 공 건네주기 (탁구대에 안 튐)
def ball(t):
    for (a,b,p0,p1,vz) in segs:
        if a<=t<=b:
            s=t-a; x=p0+(p1-p0)*(s/(b-a)); x=x.copy(); x[2]=p0[2]+vz*s-0.5*G*s*s; return x
    if 29.5<t<31: return np.array([1.0,0.4,0.02])
    return None
def inrally(t,off): 
    return any(a<=t<=b for a,b in ([(5,13.5),(21,23),(33,45)] if not off.any() else [(14,19),(26,30.5),(37.5,41)]))
# ---------- 그리기 ----------
p=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-f','lavfi','-i','sine=f=440:r=48000','-shortest','-c:v','libx264','-crf','24','-g','60','-pix_fmt','yuv420p','-c:a','aac',f'{view}_r.mp4'],stdin=subprocess.PIPE)
def table(dr,off):
    c=[P(np.array(q)+off)[:2] for q in [(0,0,0),(2.74,0,0),(2.74,1.525,0),(0,1.525,0)]]
    dr.polygon(c,fill=(28,62,140)); dr.line(c+[c[0]],fill=(235,235,235),width=3)
    m=[P(np.array(q)+off)[:2] for q in [(1.37,-0.15,0),(1.37,1.675,0),(1.37,1.675,0.15),(1.37,-0.15,0.15)]]; dr.polygon(m,fill=(40,40,40))
    lg=[P(np.array(q)+off)[:2] for q in [(0.2,0.2,-0.76),(0.2,0.2,0)]]; dr.line(lg,fill=(30,30,30),width=6)
def person(dr,x,y,off,shirt):
    b=[P(np.array([x,y+dy,z])+off) for dy in (-0.25,0.25) for z in (-0.76,1.0)]
    xs=[q[0] for q in b];ys=[q[1] for q in b]
    dr.rectangle([min(xs),min(ys)+(max(ys)-min(ys))*0.12,max(xs),max(ys)],fill=shirt)
    hcx=(min(xs)+max(xs))/2;hr=(max(xs)-min(xs))*0.35; dr.ellipse([hcx-hr,min(ys)-hr*0.2,hcx+hr,min(ys)+hr*1.8],fill=(215,165,135))
rng=np.random.default_rng(3)
for k in range(FPS*D):
    t=k/FPS; im=Image.new('RGB',(W,H),(150,147,140)); dr=ImageDraw.Draw(im)
    hz=P([1.37,30,-0.76])[1]; dr.rectangle([0,hz,W,H],fill=(120,95,70))
    items=[]
    for off,cols in [(NB,((40,60,40),(60,60,90))),(np.zeros(3),((150,30,30),(35,35,55)))]:
        act=inrally(t,off); sw=lambda ph:(0.3*math.sin(t*5+ph) if act else 0)
        xa,xb=-0.7,3.44
        if not off.any() and 17<t<21: xb=3.44+1.5*math.sin(math.pi*(t-17)/4)  # 공 주우러 감
        items.append((P(np.array([1.37,0.76,0])+off)[2],off,[(xa,0.76+sw(0),cols[0]),(xb,0.76+sw(2),cols[1])]))
    items.sort(key=lambda r:-r[0])
    for zc,off,pl in items:
        pl=sorted(pl,key=lambda q:-P(np.array([q[0],q[1],0])+off)[2])
        for (x,y,c) in pl:
            if P(np.array([x,y,0])+off)[2]>zc: person(dr,x,y,off,c)   # 탁구대 뒤 선수 먼저
        table(dr,off)
        for (x,y,c) in pl:
            if P(np.array([x,y,0])+off)[2]<=zc: person(dr,x,y,off,c)
    arr=np.asarray(im).astype(np.float32)
    # 흰 공 + 번짐
    pts=[ball(t+s*EXP/5) for s in range(6)]
    if all(q is not None for q in pts):
        pp=[P(q) for q in pts]; dpx=max(2,f*0.04/pp[0][2]); L=Image.new('L',(W,H),0); ld=ImageDraw.Draw(L)
        ld.line([q[:2] for q in pp],fill=255,width=int(round(dpx))); ld.ellipse([pp[0][0]-dpx/2,pp[0][1]-dpx/2,pp[0][0]+dpx/2,pp[0][1]+dpx/2],fill=255)
        ln=math.hypot(pp[-1][0]-pp[0][0],pp[-1][1]-pp[0][1]); a=np.asarray(L,np.float32)/255*min(1,dpx/(dpx+ln)*1.3)
        arr=arr*(1-a[...,None])+np.array([242,242,238])*a[...,None]
    arr=np.clip(arr+rng.normal(0,2.5,arr.shape),0,255).astype(np.uint8)
    p.stdin.write(arr.tobytes())
p.stdin.close(); p.wait()
c=[P(q)[:2] for q in [(0,0,0),(0,1.525,0),(2.74,0,0),(2.74,1.525,0)]]
print(view+'_r.mp4')
print('모서리:', ' '.join(f'{x:.0f},{y:.0f}' for x,y in c))
print('실제 포인트(초):', [(round(a,1),round(b,1)) for a,b in truth])
