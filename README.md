# AI Shorts Generator PRO

A Streamlit app that turns a user-provided script into a vertical MP4 short.

## Features
- Gemini breaks the script into scenes and creates searchable visual prompts/captions.
- Pixabay Video API searches for relevant stock clips.
- Edge TTS creates narration.
- Captions are burned into 9:16 video scenes.
- Optional user-supplied licensed music is mixed quietly under narration.
- Exports an MP4 suitable for Shorts/Reels.

## API keys
You need:
1. Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Pixabay API key from [Pixabay API](https://pixabay.com/api/docs/)

Do not commit API keys to GitHub.

### Local run
Install Python 3.10+ then:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Paste the API keys in the app sidebar.

### Streamlit Community Cloud
1. Push the project files to a GitHub repository.
2. Deploy `app.py` at [Streamlit Community Cloud](https://share.streamlit.io/).
3. Open app settings → Secrets and add:

```toml
GEMINI_API_KEY = "your_gemini_key"
PIXABAY_API_KEY = "your_pixabay_key"
```

4. Reboot the app.

## Important notes
- The app searches Pixabay videos and downloads selected clips for rendering. Pixabay asks API users to cache results for 24 hours, avoid systematic mass downloads, and show attribution when results are displayed. This app makes a small number of user-triggered searches and shows source links after generation. Read [Pixabay API terms/docs](https://pixabay.com/api/docs/) and the license for every asset before publishing.
- Gemini API quotas and pricing depend on your account/model. The API is not guaranteed to be unlimited or free.
- Edge TTS requires internet access; voice availability can change.
- Free hosting resources/time limits may make longer or high-resolution renders fail. For longer projects, run locally or use a machine with FFmpeg and more memory.
- This starter uses hard cuts between scene clips with short fade-in/fade-out effects, not advanced beat-synced transitions.
- Always review facts, subtitles, voice pronunciation, stock footage rights, and final output before publishing.
- No automatic upload to YouTube or Instagram is included.

## License
MIT. See LICENSE.
