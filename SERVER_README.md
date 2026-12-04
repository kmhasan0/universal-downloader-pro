# Universal Downloader Pro — demo backend

Free demo backend for the GitHub Pages site. FastAPI + yt-dlp + ffmpeg.

Run locally:

```
pip install -r requirements.txt
uvicorn main:app --reload
```

Deploy on Render (free tier): create a Web Service from this repo,
root directory `server`, build `pip install -r requirements.txt`,
start `uvicorn main:app --host 0.0.0.0 --port $PORT`.

Endpoints: `GET /`, `GET /api/info?url=...`, `GET /api/download?url=...&format_id=...`

Files are downloaded to a temp folder and are not kept.
Download only videos you have the right to download.
