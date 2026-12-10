import os, re, json, math, base64, wave, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import requests

W, H, FPS, DURATION = 720, 1280, 15, 30
OUT = Path("output")
OUT.mkdir(exist_ok=True)
API_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
TITLE = os.environ.get("VIDEO_TITLE", "Science Explained")[:100]
NARRATION = os.environ["VIDEO_NARRATION"].strip()
SCRIPT = os.environ["VIDEO_SCRIPT"]

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)

def extract_scenes(script):
    found = re.findall(r"SCENE\s*[1-5]\s*:\s*(.*?)(?=\n\s*SCENE\s*[1-5]\s*:|\n\s*(?:CAPTIONS|DESCRIPTION|SOURCE)\s*:|$)", script, re.I|re.S)
    scenes = [re.sub(r"\s+", " ", x).strip() for x in found]
    while len(scenes) < 5:
        scenes.append(["A surprising discovery", "Look closer at the science", "A hidden process revealed", "The evidence comes together", "Now you know"][len(scenes)])
    return scenes[:5]

def wrap(draw, text, fnt, width):
    words, lines, line = text.split(), [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textbbox((0,0), test, font=fnt)[2] <= width:
            line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines

def draw_scene(index, description):
    # A clean, high-contrast science-explainer frame with a distinct visual motif.
    im = Image.new("RGB", (W,H))
    px = im.load()
    palettes = [
        ((5,10,32),(22,54,102),(63,190,230)),
        ((7,20,34),(10,78,92),(67,220,190)),
        ((22,9,38),(76,30,93),(229,116,220)),
        ((10,18,38),(35,60,112),(250,180,74)),
        ((5,20,31),(20,82,82),(120,232,183))
    ]
    top, bottom, accent = palettes[index]
    for y in range(H):
        t = y/(H-1)
        c = tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
        for x in range(W):
            glow = max(0, 1-math.sqrt(((x-W*.52)/(W*.85))**2+((y-H*.46)/(H*.8))**2))
            px[x,y] = tuple(min(255,int(c[k]+glow*accent[k]*.16)) for k in range(3))
    d = ImageDraw.Draw(im, "RGBA")
    # Subtle grid and orbiting particles.
    for x in range(0,W,60): d.line((x,0,x,H), fill=(170,220,255,16), width=1)
    for y in range(0,H,60): d.line((0,y,W,y), fill=(170,220,255,16), width=1)
    seed = index + 1
    for n in range(42):
        x = (n*137 + seed*83) % W
        y = (n*211 + seed*119) % H
        r = 2 + (n%4)
        d.ellipse((x-r,y-r,x+r,y+r), fill=(*accent,75))
    cx, cy = W//2, 610
    key = description.lower()
    # Motifs selected from scene meaning; all drawn as original vector graphics.
    if any(k in key for k in ["space","planet","star","black hole","galaxy","universe","gravity"]):
        d.ellipse((cx-185,cy-185,cx+185,cy+185), outline=(*accent,210), width=5)
        d.ellipse((cx-120,cy-120,cx+120,cy+120), outline=(255,255,255,130), width=3)
        d.ellipse((cx-48,cy-48,cx+48,cy+48), fill=(4,6,18,255), outline=(*accent,255), width=6)
        for a in range(0,360,30):
            rad=math.radians(a); x=cx+240*math.cos(rad); y=cy+140*math.sin(rad)
            d.ellipse((x-7,y-7,x+7,y+7), fill=(255,255,255,220))
    elif any(k in key for k in ["ocean","water","sea","deep","whale","fish"]):
        for j in range(5):
            y=cy-150+j*70
            pts=[(x,y+18*math.sin(x/48+j)) for x in range(20,W-20,8)]
            d.line(pts, fill=(*accent,190-j*20), width=5)
        d.ellipse((cx-95,cy-75,cx+95,cy+75), outline=(230,250,255,220), width=5)
        d.polygon([(cx+80,cy),(cx+155,cy-60),(cx+155,cy+60)], fill=(*accent,180))
    elif any(k in key for k in ["brain","mind","neuron","memory","nerve"]):
        for side in [-1,1]:
            for n in range(8):
                x=cx+side*(35+n*13); y=cy-130+n*35
                d.ellipse((x-22,y-22,x+22,y+22), outline=(*accent,220), width=4)
                if n: d.line((x-20,y-20,x-42*side,y-45), fill=(255,255,255,150), width=3)
        d.line((cx,cy-145,cx,cy+145), fill=(255,255,255,180), width=4)
    elif any(k in key for k in ["atom","molecule","quantum","electron","particle","chemical"]):
        for a in [0,60,120]:
            layer=Image.new("RGBA",(W,H),(0,0,0,0)); ld=ImageDraw.Draw(layer)
            ld.ellipse((cx-185,cy-78,cx+185,cy+78), outline=(*accent,230), width=5)
            layer=layer.rotate(a,center=(cx,cy))
            im=Image.alpha_composite(im.convert("RGBA"),layer)
        d=ImageDraw.Draw(im,"RGBA")
        d.ellipse((cx-28,cy-28,cx+28,cy+28),fill=(255,255,255,255))
        for a in [25,145,265]:
            rad=math.radians(a); x=cx+185*math.cos(rad); y=cy+78*math.sin(rad)
            d.ellipse((x-13,y-13,x+13,y+13),fill=(*accent,255))
    else:
        # Abstract scientific core with connected nodes.
        nodes=[]
        for n in range(9):
            a=2*math.pi*n/9
            x=cx+170*math.cos(a); y=cy+150*math.sin(a); nodes.append((x,y))
        for a,b in zip(nodes,nodes[1:]+nodes[:1]):
            d.line((a,b),fill=(*accent,180),width=5)
        for x,y in nodes:
            d.ellipse((x-19,y-19,x+19,y+19),fill=(245,250,255,245),outline=(*accent,255),width=5)
        d.ellipse((cx-65,cy-65,cx+65,cy+65),fill=(*accent,210),outline=(255,255,255,240),width=5)
    # Scene marker and headline.
    d.rounded_rectangle((38,55,205,104), radius=22, fill=(255,255,255,25), outline=(*accent,180), width=2)
    d.text((58,66),f"SCIENCE • 0{index+1}",font=font(20),fill=(245,250,255,240))
    headline = description[:105]
    lines=wrap(d,headline,font(34),W-90)[:3]
    y=930
    for line in lines:
        box=d.textbbox((0,0),line,font=font(34))
        d.text(((W-(box[2]-box[0]))/2,y),line,font=font(34),fill=(255,255,255,255),stroke_width=2,stroke_fill=(0,0,0,110))
        y+=47
    d.rounded_rectangle((44,1160,W-44,1167),radius=4,fill=(255,255,255,65))
    d.rounded_rectangle((44,1160,44+(W-88)*(index+1)/5,1167),radius=4,fill=(*accent,255))
    return im.convert("RGB")

def create_voiceover(path):
    url="https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts:generateContent"
    payload={"contents":[{"parts":[{"text":NARRATION}]}],
             "generationConfig":{"responseModalities":["AUDIO"],
             "speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":"Charon"}}}}}
    r=requests.post(url,headers={"x-goog-api-key":API_KEY,"Content-Type":"application/json"},json=payload,timeout=180)
    r.raise_for_status()
    data=r.json()
    part=next((p.get("inlineData") for p in data.get("candidates",[{}])[0].get("content",{}).get("parts",[]) if p.get("inlineData",{}).get("data")),None)
    if not part: raise RuntimeError("Gemini returned no audio data.")
    raw=base64.b64decode(part["data"])
    if raw[:4] == b"RIFF":
        path.write_bytes(raw)
    else:
        with wave.open(str(path),"wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000); wf.writeframes(raw)

def make_subtitles(path, seconds):
    words=NARRATION.split()
    group=5
    count=max(1,math.ceil(len(words)/group))
    step=seconds/count
    def stamp(t):
        ms=int(t*1000); h=ms//3600000; ms%=3600000; m=ms//60000; ms%=60000; s=ms//1000; ms%=1000
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    with path.open("w",encoding="utf-8") as f:
        for i in range(count):
            phrase=" ".join(words[i*group:(i+1)*group])
            f.write(f"{i+1}\n{stamp(i*step)} --> {stamp(min(seconds,(i+1)*step))}\n{phrase}\n\n")

def main():
    if not API_KEY or not BOT_TOKEN or not CHAT_ID: raise RuntimeError("Required Actions secrets or chat ID are missing.")
    scenes=extract_scenes(SCRIPT)
    images=[]
    for i,scene in enumerate(scenes):
        p=OUT/f"scene_{i+1}.png"; draw_scene(i,scene).save(p); images.append(p)
    audio=OUT/"voice.wav"; create_voiceover(audio)
    probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)],capture_output=True,text=True,check=True)
    audio_seconds=float(probe.stdout.strip())
    duration=min(30,max(20,audio_seconds))
    srt=OUT/"captions.srt"; make_subtitles(srt,duration)
    inputs=[]
    for p in images: inputs += ["-loop","1","-framerate",str(FPS),"-i",str(p)]
    filters=[]
    for i in range(5):
        filters.append(f"[{i}:v]scale=720:1280,zoompan=z='min(zoom+0.0009,1.07)':d={int(duration*FPS/5)}:s=720x1280:fps={FPS},setsar=1[v{i}]")
    concat="".join(f"[v{i}]" for i in range(5))
    filters.append(f"{concat}concat=n=5:v=1:a=0,subtitles={srt.as_posix()}:force_style='FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H90000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=120'[vout]")
    cmd=["ffmpeg","-y",*inputs,"-i",str(audio),"-filter_complex",";".join(filters),"-map","[vout]","-map","5:a","-t",str(duration),"-r",str(FPS),"-c:v","libx264","-preset","veryfast","-crf","24","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-shortest",str(OUT/"science-short.mp4")]
    subprocess.run(cmd,check=True)
    # Send the finished MP4 directly to the requesting Telegram chat.
    with (OUT/"science-short.mp4").open("rb") as f:
        r=requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo",
                        data={"chat_id":CHAT_ID,"caption":TITLE[:900]},
                        files={"video":("science-short.mp4",f,"video/mp4")},timeout=300)
    r.raise_for_status()
    result=r.json()
    if not result.get("ok"): raise RuntimeError("Telegram rejected the video upload.")
    print("Rendered and delivered:", OUT/"science-short.mp4")

if __name__=="__main__":
    main()
