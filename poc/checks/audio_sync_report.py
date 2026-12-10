import json,subprocess,sys,numpy as np
sys.path.insert(0,'.')
from pathlib import Path
from studio.production import narration_sync as ns
import os
d=Path(os.environ.get("CHILLI_OUT","data/poc/chilli-sample")); T=json.load(open(d/"timing.json")); F=d/"render"/(json.load(open(d/"project.json"))["slug"]+".mp4")
IDS=T.get("ids",["s14","s15"])
T0=T.get("t0",.3)
P=T["phrases"]; acts=T["actions"]
# 1 narration integrity
src=Path(T["narration"]["file"]); a=T["narration"]["pieces"][IDS[0]][0]; b=T["narration"]["pieces"][IDS[-1]][1]
o,sr=ns.read_pcm(src,a,b); n,_=ns.read_pcm(d/"audio/narration.wav")
print("1. narration identical to the supplied recording (same samples, order, timing):", np.array_equal(o,n), "| inserted silence:", T["inserted_pauses"])
# 2 phrases vs speech
segs=[(s+T0,e+T0) for s,e in ns.speech_segments(n,sr)]
# a phrase may span several detected speech segments (a short pause inside it): compare each phrase start with the
# nearest segment start and each end with the nearest segment end
dmax=max(max(min(abs(p['start']-s[0]) for s in segs),min(abs(p['end']-s[1]) for s in segs)) for p in P)
print("2. phrase timing vs actual speech: max diff %.3f s over %d phrases (%d speech segments)"%(dmax,len(P),len(segs)))
# 3 mouth
x16=n.astype(float)[::sr//8000*2][:]  # rough downsample
x16=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(d/"audio/narration.wav"),"-ac","1","-ar","16000","-f","s16le","-"],capture_output=True).stdout,np.int16).astype(float)
e=np.array([np.sqrt(np.mean(x16[i:i+400]**2)) for i in range(0,len(x16)-400,160)]); e=20*np.log10(e/32768+1e-9); t=np.arange(len(e))*.01+T0
v=json.load(open(d/"vars.json")); m=json.loads(v["mouth"])
op={"X":0,"A":.1,"B":.35,"C":.6,"D":1,"E":.6,"F":.3,"G":.3,"H":.5}; mo=np.zeros_like(t)
for i,(ts,s) in enumerate(m):
    te=m[i+1][0] if i+1<len(m) else 99; mo[(t>=ts)&(t<te)]=op[s]
own=np.zeros_like(t,bool); wins=[]
for a_ in acts:
    if a_["do"]=="bite": w=(a_["t"]-.25,a_["swallow"]+.25)
    elif a_["do"]=="drink": w=(a_["t"]+.35,a_["t"]+a_["dur"]-.1)
    else: continue
    own|=(t>=w[0])&(t<w[1]); wins.append((a_["do"],w))
sp=e>-35; gap=np.ones_like(t,bool)
for p in P: gap&=~((t>=p["start"])&(t<p["end"]+.06))
free=~own
print("3. lip-sync (mouth free): energy~opening corr %.2f; mouth open in pauses %.0f%%; closed while voice loud (>-25 dB) %.0f%%"%(np.corrcoef(e[free],mo[free])[0,1],100*np.mean(mo[gap&free]>.3),100*np.mean(mo[(e>-25)&free]==0)))
for k,w in wins:
    ov=((t>=w[0])&(t<w[1])&sp).sum()*.01
    print("   %s %.2f-%.2f s: mouth used by the action; narration continues as voice-over for %.2f s"%(k,w[0],w[1],ov))
# 4 sfx: build sfx-only track, compare with the narration level at that moment
SR=48000; dur=T["duration"]; tr=np.zeros(int((dur+1)*SR))
import wave
def rd(p):
    w=wave.open(str(p)); y=np.frombuffer(w.readframes(w.getnframes()),np.int16 if w.getsampwidth()==2 else np.int32).astype(float)
    y=y.reshape(-1,w.getnchannels()).mean(1)/(32768 if w.getsampwidth()==2 else 2**31); return y
ev={"crunch":"bite (chomp)","swallow":"chilli swallow","fire":"burn reaction","gulp":"gulp (drink)","clink":"glass set down","alarm":"alarm bell (sensor)"}
nn=np.interp(np.arange(len(tr))/SR-T0, np.arange(len(n))/sr, n.astype(float)/32768, left=0,right=0)
for name,at,vol in T["sfx"]:
    y=rd(d/"sfx"/f"{name}.wav")*vol; s=int(at*SR); L=min(len(y),len(tr)-s)
    rms=lambda z: 20*np.log10(np.sqrt(np.mean(z**2))+1e-9)
    sv=rms(y[:min(L,int(.2*SR))]); nv=rms(nn[s:s+int(.2*SR)])
    on=np.argmax(np.abs(y)>np.abs(y).max()*.3)/SR
    rel="voice silent" if nv<-50 else "%.1f dB under the voice"%(nv-sv) if nv>sv else "%.1f dB OVER the voice"%(sv-nv)
    print("4. %-8s %-24s at %.2f s (onset +%.0f ms): %s"%(name,ev[name],at,on*1000,rel))
# 5 motion
r=subprocess.run(["ffmpeg","-v","error","-i",str(F),"-vf","scale=270:480,format=gray","-f","rawvideo","-"],capture_output=True).stdout
fr=np.frombuffer(r,np.uint8).reshape(-1,480,270).astype(float)
dif=np.abs(np.diff(fr,axis=0)).mean((1,2))
still=0;mx=0
for k in dif:
    still=still+1 if k<0.02 else 0; mx=max(mx,still)
print("5. frames %d; longest run of identical frames: %d (%.2f s); largest frame-to-frame change %.2f (median %.2f) at %.2f s"%(len(fr),mx,mx/30,dif.max(),np.median(dif),(np.argmax(dif)+1)/30))
big=np.where(dif>np.median(dif)*12)[0]
print("   frame jumps >12x median:", [round((i+1)/30,2) for i in big][:12])
print("6. arm movement only inside these actions:", [(a_["do"],a_["t"]) for a_ in acts if a_["do"] in("pick","bite","grab","drink","wipe","thumb")])
# 7. effects present in the FINAL audio: level jump at each effect onset (meaningful where the voice is silent)
fa=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(F),"-ac","1","-ar","48000","-f","s16le","-"],capture_output=True).stdout,np.int16).astype(float)/32768
db=lambda z:20*np.log10(np.sqrt(np.mean(z**2))+1e-9)
for name,at,vol in T["sfx"]:
    s=int((at+(.25 if name=="fire" else 0))*48000); print("7. final mix %-8s at %.2f s: %+.1f dB vs the 150 ms before"%(name,at,db(fa[s:s+int(.12*48000)])-db(fa[s-int(.15*48000):s])))
# 8. music vs voice (music track as mixed, before the extra ducking)
import glob
mf=sorted(glob.glob(str(d/"music/*.wav")))
if mf:
    mu=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",mf[0],"-ac","1","-ar","16000","-f","s16le","-"],capture_output=True).stdout,np.int16).astype(float)/32768
    pj=json.load(open(d/"project.json")); mv=pj.get("music",{}).get("volume",.18) if isinstance(pj.get("music"),dict) else .18
    nv=x16/32768; sp_=[(int((p["start"]-T0)*16000),int((p["end"]-T0)*16000)) for p in P]
    vv=np.concatenate([nv[a:b] for a,b in sp_]); mm=np.concatenate([mu[int(a+T0*16000):int(b+T0*16000)] for a,b in sp_])*mv
    print("8. music during speech: %.1f dB below the voice before ducking (volume %.2f, then sidechain-ducked)"%(db(vv)-db(mm),mv))
