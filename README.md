# Roblox-Style AI Shorts Studio

A Streamlit starter app that turns a Hindi story into a short-form video workflow:
1. Gemini creates a scene plan and Pixabay search terms.
2. Pixabay API finds video clips for each scene.
3. gTTS creates Hindi narration.
4. FFmpeg crops clips to 1080x1920, mixes optional uploaded BGM, and burns subtitles.
5. Download the finished MP4.

## Important limitation
This project assembles matching stock footage; it does **not** generate new, original Roblox 3D character animation from text. For true generated 3D animation, connect a dedicated text-to-video/3D generation API. The app is structured so this can be added later.

## GitHub files
Upload all files in this ZIP to the root of your existing repository:
- `app.py`
- `requirements.txt`
- `packages.txt`
- `.streamlit/config.toml`
- `README.md`
- `.gitignore`

## Streamlit Community Cloud setup
1. Push these files to the `main` branch of your repository.
2. In Streamlit Community Cloud, open your app and choose **Reboot** (or redeploy).
3. The app reads API keys from sidebar fields. For persistent secrets, open **App settings → Secrets** and add:

```toml
GEMINI_API_KEY = "your_gemini_api_key"
PIXABAY_API_KEY = "your_pixabay_api_key"
GEMINI_MODEL = "gemini-2.5-flash"
```

4. Open the app URL, paste a short Hindi story, click **Generate AI scene plan**, review it, upload an MP3/WAV background track if wanted, then click **Create final 9:16 video**.

## Local run
Python 3.10+ recommended. Install FFmpeg on your computer, then:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Notes
- Pixabay's public API provides video clips, not a general music-generation endpoint. This app therefore lets you upload your own background music.
- Hindi narration uses gTTS and requires internet access.
- Video searches may return stock clips that do not exactly match the storyboard. Review assets and licenses before publishing or monetizing.
- Never commit API keys to GitHub. Use Streamlit Secrets or the sidebar.
