import io
import os
import re
import json
import math
import tempfile
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import requests
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import edge_tts
from google import genai

W, H, FPS = 1080, 1920, 30
PIXABAY_VIDEO_API = "https://pixabay.com/api/videos/"

THEMES = {
    "Cinematic": ((5, 12, 25), (20, 48, 80), (255, 255, 255)),
    "Motivational": ((35, 10, 5), (135, 48, 15), (255, 242, 205)),
    "Facts": ((4, 30, 35), (10, 95, 105), (245, 255, 255)),
    "Horror": ((3, 2, 8), (55, 5, 25), (255, 230, 230)),
    "Love": ((38, 8, 30), (135, 38, 75), (255, 240, 247)),
    "Travel": ((3, 35, 55), (20, 105, 130), (245, 255, 255)),
    "Business": ((8, 15, 32), (35, 55, 95), (255, 255, 255)),
    "Gaming": ((12, 5, 35), (65, 20, 110), (255, 255, 255)),
    "Nature": ((5, 35, 18), (35, 105, 55), (250, 255, 240)),
    "Minimal": ((15, 18, 25), (55, 60, 72), (255, 255, 255)),
}

def get_secret(name, typed):
    if typed and typed.strip():
        return typed.strip()
    try:
        return st.secrets.get(name, "")
    except Exception:
        return ""

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-2600:])
    return p.stdout.strip()

def ffmpeg_bin():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def font_file():
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ]
    return next((p for p in paths if os.path.exists(p)), None)

def make_caption(text, path, theme, style):
    _, _, fg = THEMES[theme]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fp = font_file()
    size = 66 if style == "Bold" else 56
    font = ImageFont.truetype(fp, size) if fp else ImageFont.load_default()
    # Split captions into short, phone-readable lines.
    words = text.split()
    lines, current = [], ""
    for word in words:
        trial = (current + " " + word).strip()
        if d.textbbox((0, 0), trial, font=font, stroke_width=2)[2] <= 900:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    lines = lines[:4]
    line_h = size + 24
    y = int(H * 0.70) - (len(lines) * line_h) // 2
    top, bottom = y - 30, y + len(lines) * line_h + 22
    d.rounded_rectangle((48, top, W-48, bottom), radius=30, fill=(0,0,0,165))
    for i, line in enumerate(lines):
        b = d.textbbox((0,0), line, font=font, stroke_width=2)
        x = (W - (b[2]-b[0]))//2
        d.text((x, y+i*line_h), line, font=font, fill=fg+(255,),
               stroke_width=2, stroke_fill=(0,0,0,220))
    img.save(path)

def gemini_make_scenes(api_key, model, script, language, style, target_seconds, scene_limit):
    client = genai.Client(api_key=api_key)
    prompt = f"""
You are a professional vertical short-video editor. Turn the user's script into a scene plan.
Return ONLY valid JSON with this exact shape:
{{
  "title": "short title",
  "scenes": [
    {{"narration":"exact words to speak for this scene", "visual_query":"2-5 simple English Pixabay video search keywords", "caption":"short readable on-screen caption"}}
  ]
}}
Rules:
- Preserve the user's meaning; do not invent factual claims.
- Split into at most {scene_limit} scenes, with natural pacing for about {target_seconds} seconds total.
- narration must be in {language}; visual_query must be in simple English.
- Keep each caption short (ideally 3-8 words), suitable for a phone screen.
- Match the visual mood of {style}.
- Every scene must have a concrete, searchable visual_query.
User script:
{script}
"""
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config={"response_mime_type": "application/json", "temperature": 0.4}
    )
    raw = response.text or ""
    data = json.loads(raw)
    scenes = data.get("scenes", [])
    if not scenes:
        raise ValueError("Gemini returned no scenes. Try a shorter or clearer script.")
    cleaned = []
    for item in scenes[:scene_limit]:
        narration = str(item.get("narration", "")).strip()
        query = str(item.get("visual_query", "")).strip()
        caption = str(item.get("caption", narration)).strip()
        if narration and query:
            cleaned.append({"narration": narration, "visual_query": query[:90], "caption": caption[:120]})
    if not cleaned:
        raise ValueError("Gemini's scene plan was empty. Please retry.")
    return {"title": str(data.get("title", "AI Short")), "scenes": cleaned}

def pixabay_search(api_key, query):
    params = {"key": api_key, "q": query, "per_page": 8, "safesearch": "true"}
    r = requests.get(PIXABAY_VIDEO_API, params=params, timeout=35)
    if not r.ok:
        raise ValueError(f"Pixabay API error {r.status_code}: {r.text[:500]}")
    hits = r.json().get("hits", [])
    if not hits:
        # Try a simplified query if no clips matched.
        simple = " ".join(query.split()[:2])
        if simple and simple.lower() != query.lower():
            params["q"] = simple
            r = requests.get(PIXABAY_VIDEO_API, params=params, timeout=35)
            r.raise_for_status()
            hits = r.json().get("hits", [])
    if not hits:
        return None, None
    # Prefer medium landscape footage: reliable size and faster download.
    for hit in hits:
        vids = hit.get("videos", {})
        for quality in ("medium", "large", "small", "tiny"):
            url = vids.get(quality, {}).get("url")
            if url:
                return url, hit.get("pageURL", "https://pixabay.com/")
    return None, None

def download_file(url, path, max_mb=100):
    with requests.get(url, stream=True, timeout=(20, 90)) as r:
        r.raise_for_status()
        total = 0
        with open(path, "wb") as f:
            for chunk in r.iter_content(1024 * 512):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_mb * 1024 * 1024:
                    raise ValueError("A Pixabay clip exceeded the configured download size limit.")
                f.write(chunk)

async def make_tts(text, voice, rate, path):
    await edge_tts.Communicate(text=text, voice=voice, rate=rate).save(str(path))

def audio_duration(ffmpeg, path):
    # ffprobe is normally alongside imageio-ffmpeg's binary.
    probe = str(Path(ffmpeg).with_name("ffprobe"))
    if os.name == "nt":
        probe += ".exe"
    if os.path.exists(probe):
        out = run([probe, "-v", "error", "-show_entries", "format=duration",
                   "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
        return max(1.0, float(out))
    p = subprocess.run([ffmpeg, "-i", str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
    if not m:
        raise RuntimeError("Could not read generated voice duration.")
    return max(1.0, int(m.group(1))*3600 + int(m.group(2))*60 + float(m.group(3)))

def render_scene(ffmpeg, clip, voice, caption, out, duration, theme, cap_style):
    # Fill vertical canvas, add gentle zoom, captions, and soft fade transitions.
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},"
        f"zoompan=z='min(zoom+0.00035,1.08)':d=1:s={W}x{H}:fps={FPS},"
        f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.35,duration-0.35):.3f}:d=0.35,"
        f"format=yuv420p"
    )
    run([ffmpeg, "-y", "-stream_loop", "-1", "-i", str(clip), "-i", str(voice),
         "-loop", "1", "-i", str(caption), "-t", f"{duration:.3f}",
         "-filter_complex", f"[0:v]{vf}[v];[v][2:v]overlay=0:0:shortest=1[vout]",
         "-map", "[vout]", "-map", "1:a", "-r", str(FPS), "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k",
         "-shortest", str(out)])

def make_music_mix(ffmpeg, silent_video, music_file, output):
    # Keep narration audible; music is mixed quietly under the voice.
    run([ffmpeg, "-y", "-i", str(silent_video), "-stream_loop", "-1", "-i", str(music_file),
         "-filter_complex", "[1:a]volume=0.13[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=2[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
         "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(output)])

def build_short(api_key, gemini_key, model, script, language, style, target_seconds,
                scene_limit, voice, rate, caption_style, music_upload, progress):
    import asyncio
    ffmpeg = ffmpeg_bin()
    with tempfile.TemporaryDirectory() as tmp:
        wd = Path(tmp)
        plan = gemini_make_scenes(gemini_key, model, script, language, style, target_seconds, scene_limit)
        scenes = plan["scenes"]
        progress(0.12, f"Gemini planned {len(scenes)} scenes.")
        scene_outputs, sources = [], []
        for i, scene in enumerate(scenes):
            progress(0.15 + 0.70 * i / max(1, len(scenes)), f"Finding footage: {scene['visual_query']}")
            url, source_page = pixabay_search(api_key, scene["visual_query"])
            if not url:
                raise RuntimeError(f"No Pixabay video found for scene: {scene['visual_query']}. Edit this search query and retry.")
            clip = wd / f"clip_{i:02d}.mp4"
            download_file(url, clip)
            sources.append(source_page or "https://pixabay.com/")
            voice_file = wd / f"voice_{i:02d}.mp3"
            asyncio.run(make_tts(scene["narration"], voice, rate, voice_file))
            duration = audio_duration(ffmpeg, voice_file) + 0.25
            cap = wd / f"caption_{i:02d}.png"
            make_caption(scene["caption"], cap, style, caption_style)
            rendered = wd / f"scene_{i:02d}.mp4"
            render_scene(ffmpeg, clip, voice_file, cap, rendered, duration, style, caption_style)
            scene_outputs.append(rendered)

        concat = wd / "concat.txt"
        concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in scene_outputs), encoding="utf-8")
        joined = wd / "joined.mp4"
        run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
             "-c", "copy", "-movflags", "+faststart", str(joined)])
        final = wd / "final.mp4"
        if music_upload is not None:
            music_path = wd / "music_upload"
            music_path.write_bytes(music_upload.getvalue())
            make_music_mix(ffmpeg, joined, music_path, final)
        else:
            run([ffmpeg, "-y", "-i", str(joined), "-c", "copy", "-movflags", "+faststart", str(final)])
        result = final.read_bytes()
        return result, plan, sources

st.set_page_config(page_title="AI Shorts Generator PRO", page_icon="🎬", layout="wide")
st.title("🎬 AI Shorts Generator PRO")
st.caption("Gemini plans the scenes · Pixabay supplies footage · AI voice + captions · MP4 export")

with st.sidebar:
    st.header("🔐 API keys")
    st.caption("Keys are used by this app session. Do not paste them into GitHub code.")
    gemini_key_input = st.text_input("Gemini API key", type="password")
    pixabay_key_input = st.text_input("Pixabay API key", type="password")
    st.divider()
    st.caption("You can also store keys in Streamlit Cloud → App settings → Secrets.")

gemini_key = get_secret("GEMINI_API_KEY", gemini_key_input)
pixabay_key = get_secret("PIXABAY_API_KEY", pixabay_key_input)

left, right = st.columns([1.3, 0.7])
with left:
    script = st.text_area("Paste your script", height=270,
        placeholder="Yahan apni Hindi, Hinglish ya English script paste karo...")
with right:
    style = st.selectbox("Video style", list(THEMES.keys()))
    language = st.selectbox("Script / voice language", ["Hindi", "Hinglish", "English"])
    voice_options = {
        "Hindi Female": "hi-IN-SwaraNeural",
        "Hindi Male": "hi-IN-MadhurNeural",
        "Indian English Female": "en-IN-NeerjaNeural",
        "Indian English Male": "en-IN-PrabhatNeural",
        "US English Female": "en-US-AriaNeural",
        "US English Male": "en-US-AndrewNeural",
    }
    voice_label = st.selectbox("AI voice", list(voice_options.keys()))
    rate = st.select_slider("Voice speed", options=["-15%", "-5%", "+0%", "+10%", "+20%"], value="+0%")
    caption_style = st.radio("Caption style", ["Bold", "Clean"], horizontal=True)
    target_seconds = st.slider("Approx. video length (seconds)", 15, 60, 30, 5)
    scene_limit = st.slider("Maximum scenes", 3, 12, 7)

model = st.text_input("Gemini model", value="gemini-3.8-flash",
    help="If this model is not enabled for your API key, enter a model available in your Google AI Studio account.")
music_upload = st.file_uploader("Optional: upload background music you own or are licensed to use",
                                type=["mp3", "wav", "m4a"])

st.warning("Pixabay API usage rules apply. The app searches a limited number of clips per scene and credits Pixabay below the video. Check each clip's license and suitability before publishing.")
if st.button("🚀 Generate PRO Short", type="primary", use_container_width=True):
    if not script.strip():
        st.error("Pehle apni script paste karo.")
    elif not gemini_key or not pixabay_key:
        st.error("Gemini aur Pixabay dono API keys enter karo, ya Streamlit Secrets mein add karo.")
    else:
        bar = st.progress(0)
        status = st.empty()
        def progress(value, message):
            bar.progress(min(1.0, max(0.0, value)))
            status.write(message)
        try:
            with st.spinner("AI video ban raha hai. Script aur clips ke hisaab se kuch minute lag sakte hain..."):
                video_bytes, plan, sources = build_short(
                    pixabay_key, gemini_key, model, script, language, style, target_seconds,
                    scene_limit, voice_options[voice_label], rate, caption_style, music_upload, progress
                )
            st.success("Tera AI Short ready hai! 🎉")
            st.video(video_bytes)
            st.download_button("⬇️ Download Full HD MP4", video_bytes, "ai_shorts_pro.mp4",
                               "video/mp4", use_container_width=True)
            with st.expander("Gemini scene plan"):
                st.json(plan)
            with st.expander("Pixabay footage credits / source pages"):
                st.markdown("\n".join(f"- [Pixabay clip {i+1}]({u})" for i, u in enumerate(sources)))
        except Exception as exc:
            st.error("Video generation mein problem aayi.")
            st.code(str(exc))
            st.info("Try a shorter script, fewer scenes, or simpler visual keywords. Check that both API keys are valid and your hosting has enough time and memory.")
