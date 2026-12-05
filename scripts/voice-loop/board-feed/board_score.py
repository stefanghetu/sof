"""Score the board outputs of feedrun.sh against the host simulation. usage: board_score.py DATA_DIR OFFLINE_BIN_DIR"""
import sys, subprocess, numpy as np, soundfile as sf, scipy.signal as ss
sys.path.insert(0,sys.argv[1].rstrip("/")+"/aecmos")
from aecmos import AECMOSEstimator
from pesq import pesq
from pystoi import stoi
D=sys.argv[1].rstrip("/")+"/"; M=sys.argv[2].rstrip("/")+"/"   # DATA_DIR (fetch_aec_challenge.sh + board_out/), dir with wo_fc2
est=AECMOSEstimator(D+"aecmos/Run_1663915512_Stage_0.onnx")
rd=lambda p: sf.read(p,dtype="float64")[0]
def offline(mic,far):
    np.clip(mic*32768,-32768,32767).astype("<i2").tofile("/tmp/_m5.raw"); np.clip(far*32768,-32768,32767).astype("<i2").tofile("/tmp/_f5.raw")
    subprocess.run([M+"wo_fc2","float","float","0","0","1","/tmp/_m5.raw","/tmp/_f5.raw","/tmp/_o5.raw"],check=True,capture_output=True)
    o=np.fromfile("/tmp/_o5.raw","<i2").astype(float)/32768; return np.pad(o,(0,max(0,len(mic)-len(o))))[:len(mic)]
rows={"mic":[],"offline (host, C paths)":[],"board (DSP)":[]}; lags=[]
for n in range(24):
    mic=rd(f"{D}syn/nearend_mic_{n}.wav"); far=rd(f"{D}syn/farend_speech_{n}.wav"); ref=rd(f"{D}syn/nearend_speech_{n}.wav")
    L=min(len(mic),len(far),len(ref)); mic,far,ref=mic[:L],far[:L],ref[:L]
    off=offline(mic,far)
    b=rd(f"{D}board_out/out_{n}.wav")
    # find where the clip starts in the board recording: correlate with the offline output
    tgt=np.pad(off,(16000,0))
    c=ss.correlate(b,tgt,mode="full",method="fft"); sh=int(np.argmax(c))-(len(tgt)-1); lags.append(sh)
    st=sh+16000
    seg=b[max(st,0):st+L]; seg=np.pad(seg,(max(0,-st),max(0,L-len(seg)-max(0,-st))))[:L]
    for k,o in (("mic",mic),("offline (host, C paths)",off),("board (DSP)",seg)):
        e,g=est.run("dt",far.astype("float32"),mic.astype("float32"),o.astype("float32"))
        try: pq=pesq(16000,ref,o,"wb")
        except Exception: pq=float("nan")
        rows[k].append((e,g,pq,stoi(ref,o,16000)))
print("alignment lag of the board output vs the feed, samples at 16 kHz: min %d max %d"%(min(lags),max(lags)))
print("24 clips, mean")
print("%-26s %9s %9s %6s %6s %7s"%("","echo MOS","degr MOS","avg","PESQ","STOI"))
for k,v in rows.items():
    m=np.nanmean(np.array(v),0); print("%-26s %9.2f %9.2f %6.2f %6.2f %7.3f"%(k,m[0],m[1],(m[0]+m[1])/2,m[2],m[3]))
