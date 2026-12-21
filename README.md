# Roblox Audio Animator

A free, browser-based audio-to-animation starter project. No API key or backend required.

## Run it
1. Upload these files to a GitHub repository.
2. Open **Settings → Pages**.
3. Under **Build and deployment**, choose **Deploy from a branch**.
4. Select branch `main` and folder `/ (root)`, then Save.
5. Open the GitHub Pages URL on Chrome, choose an audio file, and tap **Generate & Record**.

## What it does
- Runs locally in the browser.
- Uses Web Audio frequency analysis to animate an original blocky, Roblox-inspired avatar.
- Records the canvas and audio together as a `.webm` video.
- Does not need Gemini, Pixabay, or any API key.

## Notes / limitations
- This is a procedural starter: it creates beat-reactive character movement, not a full AI-generated story or detailed Roblox game scene.
- WebM recording support depends on the browser. Chrome is recommended.
- Keep the tab open until recording finishes.
- Three.js is loaded from jsDelivr, so an internet connection is needed to load the 3D renderer; no API key is needed.
