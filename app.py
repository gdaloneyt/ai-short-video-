import os, re, math, tempfile, subprocess, shutil
from pathlib import Path
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from gtts import gTTS

st.set_page_config(page_title="Free Roblox Shorts", page_icon="🎮", layout="wide")
st.title("🎮 Free Roblox-Style Hindi Shorts")
st.caption("Hindi story → animated block-game scenes → Hindi voice → optional BGM → MP4")
st.info("Free procedural animation: creates simple moving block characters and game-like scenes. It is not a text-to-video AI model and does not reproduce the exact Roblox game engine.")

def getfont(size, bold=False):
    paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for p in paths:
        if os.path.exists(p): return ImageFont.truetype(p,size)
    return ImageFont.load_default()

def split_story(text,n):
    parts=[x.strip() for x in re.split(r'(?<=[।!?])\s+',text) if x.strip()]
    if len(parts)<n:
        w=text.split(); step=max(1,math.ceil(len(w)/n))
        parts=[" ".join(w[i:i+step]) for i in range(0,len(w),step)]
    if len(parts)>n:
        parts=[" ".join(parts[round(i*len(parts)/n):round((i+1)*len(parts)/n)]) for i in range(n)]
    return parts[:n]

def avatar(d,cx,cy,s,shirt,pants,skin,monster=False,phase=0):
    # Shadow, legs, torso, arms and shaded block head.
    d.ellipse((cx-50*s,cy+116*s,cx+52*s,cy+137*s),fill=(30,45,55))
    for dx in (-18,18):
        x=cx+dx*s+int(math.sin(phase)*5*s)
        d.rectangle((x-11*s,cy+48*s,x+12*s,cy+119*s),fill=pants)
        d.polygon([(x+12*s,cy+48*s),(x+19*s,cy+54*s),(x+19*s,cy+119*s),(x+12*s,cy+119*s)],fill=tuple(max(0,c-35) for c in pants))
    d.rectangle((cx-37*s,cy-8*s,cx+37*s,cy+69*s),fill=shirt)
    d.polygon([(cx+37*s,cy-8*s),(cx+49*s,cy-16*s),(cx+49*s,cy+61*s),(cx+37*s,cy+69*s)],fill=tuple(max(0,c-35) for c in shirt))
    for side in (-1,1):
        ax=cx+side*44*s
        d.polygon([(ax-9*s,cy),(ax+9*s,cy),(ax+13*s,cy+62*s),(ax-8*s,cy+65*s)],fill=skin)
    d.rectangle((cx-31*s,cy-82*s,cx+31*s,cy-15*s),fill=skin)
    d.polygon([(cx+31*s,cy-82*s),(cx+41*s,cy-89*s),(cx+41*s,cy-22*s),(cx+31*s,cy-15*s)],fill=tuple(max(0,c-35) for c in skin))
    ey=cy-55*s
    if monster:
        for ex in (-13,13): d.ellipse((cx+(ex-5)*s,ey-3*s,cx+(ex+5)*s,ey+9*s),fill=(255,20,20))
    else:
        for ex in (-13,13): d.ellipse((cx+(ex-4)*s,ey,cx+(ex+4)*s,ey+8*s),fill=(20,25,35))
        d.arc((cx-12*s,cy-46*s,cx+12*s,cy-28*s),5,170,fill=(120,55,40),width=max(2,int(3*s)))

def scene_frame(text, frame, size=(720,1280)):
    W,H=size
    im=Image.new("RGB",size,(75,155,225)); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,95),fill=(15,20,40))
    d.text((25,24),"ROBLOX STORY",font=getfont(34,True),fill=(255,220,50))
    d.ellipse((W-140,120,W-60,200),fill=(255,225,135))
    for x,y in [(55,250),(350,300),(170,420)]:
        d.ellipse((x,y,x+95,y+35),fill=(230,245,255)); d.ellipse((x+25,y-18,x+75,y+35),fill=(230,245,255))
    colors=[(85,105,155),(115,125,175),(65,85,135),(130,105,150)]
    for i,x in enumerate(range(-10,W,115)):
        h=230+(i*73%230); d.rectangle((x,590-h,x+88,590),fill=colors[i%4])
        for yy in range(610-h,575,45):
            for xx in range(x+14,x+78,30): d.rectangle((xx,yy,xx+12,yy+18),fill=(255,220,125))
    d.polygon([(0,850),(W,800),(W,H),(0,H)],fill=(55,155,90))
    low=text.lower()
    if any(k in low for k in ["pool","पूल","पानी","water","swim"]):
        d.polygon([(60,840),(640,790),(690,1080),(95,1140)],fill=(25,165,225))
        for k in range(7):
            xx=90+k*88+(frame%25); d.arc((xx,900,xx+55,940),180,350,fill=(200,250,255),width=4)
    if any(k in low for k in ["key","चाबी","दरवाज़ा","दरवाजा","door"]):
        d.rectangle((485,590,660,920),fill=(95,55,30)); d.rectangle((505,610,640,920),fill=(25,30,60))
        d.ellipse((540,700,620,780),fill=(255,220,40)); d.rectangle((572,760,588,840),fill=(255,220,40))
    if any(k in low for k in ["monster","राक्षस","काला","भूत"]):
        avatar(d,535,800,1.3,(35,25,45),(20,20,30),(45,40,55),True,frame/4)
    avatar(d,290+int(math.sin(frame/10)*20),800+int(math.sin(frame/5)*8),1.5,(35,115,235),(35,55,145),(238,178,125),False,frame/4)
    words=text.split(); lines=[]; line=""
    for word in words:
        test=(line+" "+word).strip()
        if d.textbbox((0,0),test,font=getfont(32,True))[2] < W-65: line=test
        else:
            if line: lines.append(line)
            line=word
    if line: lines.append(line)
    lines=lines[:3]; y=H-220-48*len(lines)
    d.rounded_rectangle((22,y-18,W-22,H-48),radius=18,fill=(0,0,0))
    for line in lines:
        box=d.textbbox((0,0),line,font=getfont(32,True))
        d.text(((W-(box[2]-box[0]))/2,y),line,font=getfont(32,True),fill=(255,225,35),stroke_width=2,stroke_fill=(20,20,20)); y+=48
    return im

story=st.text_area("Apni Hindi story paste karo",height=220,placeholder="Ek din Roblox City mein...")
n=st.slider("Scenes",3,8,5)
fps=st.select_slider("Animation smoothness",options=[12,15,20],value=15)
music=st.file_uploader("BGM upload karo (optional MP3/WAV)",type=["mp3","wav"])
if st.button("🎬 Generate free animated Shorts",type="primary",use_container_width=True):
    if not story.strip(): st.error("Pehle story paste karo.")
    elif not shutil.which("ffmpeg"): st.error("FFmpeg missing. packages.txt check karo.")
    else:
        tmp=Path(tempfile.mkdtemp(prefix="free_roblox_"))
        try:
            scenes=split_story(story,n); video=tmp/"silent.mp4"; frames_per_scene=45
            cmd=["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s","720x1280","-r",str(fps),"-i","-","-an","-c:v","libx264","-preset","ultrafast","-pix_fmt","yuv420p",str(video)]
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            bar=st.progress(0); status=st.empty(); count=0; total=len(scenes)*frames_per_scene
            for si,txt in enumerate(scenes):
                for f in range(frames_per_scene):
                    p.stdin.write(scene_frame(txt,f).tobytes()); count+=1
                    if count%15==0: bar.progress(count/total*.75)
                status.write(f"Scene {si+1}/{len(scenes)} render ho gaya")
            p.stdin.close(); err=p.stderr.read().decode("utf8","ignore"); code=p.wait()
            if code: raise RuntimeError(err[-1000:])
            status.write("Hindi voice bana rahe hain...")
            voice=tmp/"voice.mp3"; gTTS(text=" ".join(scenes),lang="hi").save(str(voice))
            output=tmp/"free_roblox_hindi_shorts.mp4"
            if music:
                bgm=tmp/("bgm"+Path(music.name).suffix); bgm.write_bytes(music.getvalue())
                mix=["ffmpeg","-y","-i",str(video),"-i",str(voice),"-stream_loop","-1","-i",str(bgm),"-filter_complex","[1:a]volume=1[v];[2:a]volume=0.13[m];[v][m]amix=inputs=2:duration=first[a]","-map","0:v","-map","[a]","-shortest","-c:v","copy","-c:a","aac",str(output)]
            else:
                mix=["ffmpeg","-y","-i",str(video),"-i",str(voice),"-map","0:v","-map","1:a","-shortest","-c:v","copy","-c:a","aac",str(output)]
            subprocess.run(mix,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            bar.progress(1.0); status.success("Video ready!")
            st.video(str(output)); st.download_button("⬇️ Download MP4",output.read_bytes(),"roblox_hindi_shorts.mp4","video/mp4")
            st.caption("720×1280 vertical output. Original procedural block-game animation, Hindi TTS and scene captions. Not a generative video model.")
        except Exception as e: st.error(f"Generation error: {e}")
        finally: shutil.rmtree(tmp,ignore_errors=True)
