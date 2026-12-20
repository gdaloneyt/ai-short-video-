import os
import re
import json
import time
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote

import requests
import streamlit as st
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont

APP_TITLE = "Roblox-Style AI Shorts Studio"
PIXABAY_API = "https://pixabay.com/api/videos/"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

st.set_page_config(page_title=APP_TITLE, page_icon="🎬", layout="wide")

def ffmpeg_available():
    return shutil.which("ffmpeg") is not None

def gemini_storyboard(script, api_key, model, scene_count, language):
    prompt = f"""
You are a short-form video director. Turn the user's story into exactly {scene_count} short visual scenes.
Narration language: {language}.
Visual direction: colorful blocky Roblox-inspired 3D game world, expressive block characters,
cinematic camera angles, bright lighting, family-friendly, vertical 9:16.
Return ONLY valid JSON in this exact shape:
{{
  "title": "short title",
  "scenes": [
    {{"narration":"one short spoken sentence in {language}",
      "pixabay_query":"2 to 5 simple English search keywords for a matching video clip",
      "visual_prompt":"one concise visual description for a Roblox-inspired 3D scene"}}
  ]
}}
Do not include markdown fences. Keep narration faithful to the user's story.
USER STORY:
{script}
"""
    url = GEMINI_ENDPOINT.format(model=quote(model, safe=""), key=api_key)
    r = requests.post(url, json={"contents":[{"parts":[{"text":prompt}]}],
                                 "generationConfig":{"temperature":0.7, "responseMimeType":"application/json"}},
                      timeout=90)
    r.raise_for_status()
    data = r.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.I|re.M).strip()
    result = json.loads(text)
    scenes = result.get("scenes", [])
    if not scenes:
        raise ValueError("Gemini ne koi scenes return nahi kiye.")
    return result

def pixabay_video(query, api_key):
    params = {"key": api_key, "q": query, "per_page": 10, "safesearch": "true",
              "video_type": "all", "min_width": 480}
    r = requests.get(PIXABAY_API, params=params, timeout=40)
    r.raise_for_status()
    hits = r.json().get("hits", [])
    if not hits:
        return None
    # Prefer a landscape/high-resolution MP4; final render will crop to vertical.
    for hit in hits:
        videos = hit.get("videos", {})
        for size in ("large", "medium", "small", "tiny"):
            item = videos.get(size)
            if item and item.get("url"):
                return item["url"]
    return None

def download_file(url, path):
    with requests.get(url, stream=True, timeout=90) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1024 * 256):
                if chunk:
                    f.write(chunk)

def make_srt(lines, duration, out_path):
    # Approximate subtitle timing based on sentence character lengths.
    weights = [max(1, len(x)) for x in lines]
    total = sum(weights)
    cursor = 0.0
    def stamp(seconds):
        ms = int(round(seconds * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    with open(out_path, "w", encoding="utf-8") as f:
        for i, line in enumerate(lines, 1):
            seg = duration * weights[i-1] / total
            start, end = cursor, min(duration, cursor + seg)
            f.write(f"{i}\n{stamp(start)} --> {stamp(end)}\n{line.strip()}\n\n")
            cursor = end

def render_video(clips, voice_path, music_path, subtitle_path, output_path, music_volume=0.16):
    # Normalize clips, crop to 9:16, concatenate, then add Hindi narration + optional music.
    list_path = output_path.parent / "clips.txt"
    with open(list_path, "w", encoding="utf-8") as f:
        for clip in clips:
            f.write("file '" + str(clip).replace("'", "'\\''") + "'\n")
    normalized = output_path.parent / "normalized.mp4"
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,format=yuv420p"
    cmd1 = ["ffmpeg","-y","-f","concat","-safe","0","-i",str(list_path),
            "-vf",vf,"-an","-c:v","libx264","-preset","veryfast","-crf","23",str(normalized)]
    subprocess.run(cmd1, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    # Voice is the primary audio. Optional uploaded music is mixed quietly underneath.
    if music_path:
        cmd2 = ["ffmpeg","-y","-i",str(normalized),"-i",str(voice_path),"-stream_loop","-1","-i",str(music_path),
                "-filter_complex",f"[1:a]volume=1.0[voice];[2:a]volume={music_volume}[music];[voice][music]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map","0:v:0","-map","[a]","-vf",f"subtitles={subtitle_path.as_posix()}:force_style='FontSize=18,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=150'",
                "-c:v","libx264","-preset","veryfast","-crf","22","-c:a","aac","-b:a","192k","-shortest",str(output_path)]
    else:
        cmd2 = ["ffmpeg","-y","-i",str(normalized),"-i",str(voice_path),
                "-map","0:v:0","-map","1:a:0","-vf",f"subtitles={subtitle_path.as_posix()}:force_style='FontSize=18,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=150'",
                "-c:v","libx264","-preset","veryfast","-crf","22","-c:a","aac","-b:a","192k","-shortest",str(output_path)]
    subprocess.run(cmd2, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

st.title("🎬 Roblox-Style AI Shorts Studio")
st.caption("Hindi story → AI scene plan → Pixabay clips → Hindi voice → subtitles → vertical MP4")

with st.sidebar:
    st.header("API settings")
    gemini_key = st.text_input("Gemini API key", value=os.getenv("GEMINI_API_KEY",""), type="password")
    pixabay_key = st.text_input("Pixabay API key", value=os.getenv("PIXABAY_API_KEY",""), type="password")
    model = st.text_input("Gemini model", value=os.getenv("GEMINI_MODEL","gemini-2.5-flash"))
    scene_count = st.slider("Scenes", 3, 8, 5)
    st.caption("Keys are used only for this app session. You can also add them in Streamlit Secrets.")

st.info("Note: This ZIP makes a working Shorts editor using AI story planning, Pixabay video clips and Hindi TTS. It does not magically create original 3D character animation from text. For that, connect a dedicated AI video-generation API later.")

script = st.text_area("Apni story / script Hindi mein paste karo", height=180,
                      placeholder="Ek din Roblox city mein ek ladka...")
music_file = st.file_uploader("Background music upload karo (optional MP3/WAV)", type=["mp3","wav","m4a","ogg"])
music_volume = st.slider("BGM volume", 0.05, 0.40, 0.16, 0.01)

if "storyboard" not in st.session_state:
    st.session_state.storyboard = None

col1, col2 = st.columns([1,1])
with col1:
    generate_plan = st.button("✨ Generate AI scene plan", type="primary", use_container_width=True)
with col2:
    build_video = st.button("🎥 Create final 9:16 video", use_container_width=True)

if generate_plan:
    if not script.strip():
        st.error("Pehle apni story likho.")
    elif not gemini_key:
        st.error("Gemini API key sidebar mein paste karo.")
    else:
        try:
            with st.spinner("Gemini story ko scenes mein convert kar raha hai..."):
                st.session_state.storyboard = gemini_storyboard(script, gemini_key, model, scene_count, "Hindi")
            st.success("Scene plan ready!")
        except Exception as e:
            st.error(f"Scene plan error: {e}")

if st.session_state.storyboard:
    st.subheader(st.session_state.storyboard.get("title","Your story"))
    for scene in st.session_state.storyboard["scenes"]:
        with st.expander(f"Scene {scene.get('n','')} — {scene.get('pixabay_query','')}"):
            st.write("**Hindi voice:**", scene.get("narration",""))
            st.write("**3D visual idea:**", scene.get("visual_prompt",""))
            st.write("**Stock search:**", scene.get("pixabay_query",""))

if build_video:
    if not st.session_state.storyboard:
        st.error("Pehle AI scene plan generate karo.")
    elif not pixabay_key:
        st.error("Pixabay API key sidebar mein paste karo.")
    elif not ffmpeg_available():
        st.error("FFmpeg nahi mila. Streamlit Cloud par packages.txt upload karke app redeploy karo.")
    else:
        work = Path(tempfile.mkdtemp(prefix="shorts_"))
        try:
            scenes = st.session_state.storyboard["scenes"]
            narration = [s.get("narration","").strip() for s in scenes if s.get("narration","").strip()]
            if not narration:
                raise ValueError("Scene narration khaali hai.")
            clip_paths = []
            progress = st.progress(0)
            status = st.empty()
            for i, scene in enumerate(scenes, 1):
                q = scene.get("pixabay_query") or "colorful 3d game animation"
                status.write(f"Pixabay par scene {i}/{len(scenes)} ke liye clip dhoondh rahe hain: {q}")
                url = pixabay_video(q, pixabay_key)
                if not url:
                    # A broad fallback search for game-like footage.
                    url = pixabay_video("3d animation cartoon game", pixabay_key)
                if not url:
                    raise ValueError(f"Pixabay par clip nahi mila: {q}. Search keywords edit karke dobara try karo.")
                clip = work / f"scene_{i:02}.mp4"
                download_file(url, clip)
                clip_paths.append(clip)
                progress.progress(i / (len(scenes) + 2))
            status.write("Hindi voice bana rahe hain...")
            voice_path = work / "hindi_voice.mp3"
            gTTS(text=" ".join(narration), lang="hi", slow=False).save(str(voice_path))
            from mutagen.mp3 import MP3
            duration = MP3(str(voice_path)).info.length
            srt = work / "captions.srt"
            make_srt(narration, duration, srt)
            music_path = None
            if music_file is not None:
                music_path = work / ("bgm" + Path(music_file.name).suffix)
                music_path.write_bytes(music_file.getvalue())
            output = work / "roblox_style_hindi_shorts.mp4"
            status.write("Final vertical video render ho rahi hai...")
            render_video(clip_paths, voice_path, music_path, srt, output, music_volume)
            progress.progress(1.0)
            status.success("Video ready! 🎉")
            st.video(str(output))
            st.download_button("⬇️ Download MP4", data=output.read_bytes(),
                               file_name="roblox_style_hindi_shorts.mp4", mime="video/mp4")
            st.caption("Pixabay clips and uploaded music are subject to their respective licenses/terms. Check each asset's license before commercial use.")
        except subprocess.CalledProcessError as e:
            st.error("FFmpeg rendering failed. Streamlit logs mein detail check karo. " + str(e))
        except Exception as e:
            st.error(f"Video generation error: {e}")
        finally:
            shutil.rmtree(work, ignore_errors=True)

st.divider()
st.caption("Tip: Short 30–45 second story aur 5 scenes se shuru karo. Better matching clips ke liye scene search keywords English mein rakho.")
