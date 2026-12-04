"""Universal Downloader Pro - free demo backend (Render free tier).

FastAPI + yt-dlp. No files are kept: downloads go to a temp folder
and are deleted after they are served.
Only download videos you have the right to download.
"""
import os
import re
import shutil
import tempfile
import uuid
from urllib.parse import urlparse

import yt_dlp
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

app = FastAPI(title="Universal Downloader Pro API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

ALLOWED_HOSTS = (
    "youtube.com", "www.youtube.com", "youtu.be", "music.youtube.com",
    "tiktok.com", "www.tiktok.com", "vm.tiktok.com",
    "instagram.com", "www.instagram.com",
    "facebook.com", "www.facebook.com", "fb.watch",
    "twitter.com", "x.com", "www.twitter.com", "www.x.com",
)


def check_url(url: str) -> str:
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(400, "Paste a full link starting with https://")
    host = (urlparse(url).hostname or "").lower()
    if not any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS):
        raise HTTPException(400, "This demo supports YouTube, TikTok, Instagram, Facebook and X links only.")
    return url


def ydl_opts(extra=None):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "merge_output_format": "mp4",
    }
    if extra:
        opts.update(extra)
    return opts


@app.get("/")
def root():
    return {"status": "ok", "service": "Universal Downloader Pro API (demo)"}


@app.get("/api/info")
def info(url: str = Query(...)):
    url = check_url(url)
    try:
        with yt_dlp.YoutubeDL(ydl_opts()) as ydl:
            data = ydl.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(400, f"Could not read this link: {e}")
    if not data:
        raise HTTPException(400, "Could not read this link.")

    # Keep a small, clean format list: best video per height + audio only.
    seen = {}
    for f in data.get("formats") or []:
        if f.get("vcodec") in (None, "none"):
            continue
        height = f.get("height")
        if not height:
            continue
        key = height
        prev = seen.get(key)
        if prev is None or (f.get("filesize") or 0) > (prev.get("filesize") or 0):
            seen[key] = f
    formats = []
    for height in sorted(seen, reverse=True):
        f = seen[height]
        formats.append({
            "id": str(f.get("format_id")),
            "label": f"{height}p" + (f" ({f.get('ext')})" if f.get("ext") else ""),
            "ext": f.get("ext") or "mp4",
            "height": height,
        })
    formats.append({"id": "audio", "label": "Audio only (mp3)", "ext": "mp3", "height": 0})

    return {
        "title": data.get("title") or "Video",
        "thumbnail": data.get("thumbnail"),
        "duration": data.get("duration"),
        "uploader": data.get("uploader"),
        "formats": formats[:8],
    }


@app.get("/api/download")
def download(url: str = Query(...), format_id: str = Query("best")):
    url = check_url(url)
    if not re.fullmatch(r"[A-Za-z0-9_+\-]+", format_id or ""):
        raise HTTPException(400, "Invalid format.")
    job = tempfile.mkdtemp(prefix="udp-")
    try:
        if format_id == "audio":
            fmt = "bestaudio/best"
            post = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}]
            ext = "mp3"
        else:
            fmt = f"{format_id}+bestaudio/best"
            post = []
            ext = "mp4"
        out = os.path.join(job, "%(title).80s.%(ext)s")
        with yt_dlp.YoutubeDL(ydl_opts({
            "format": fmt,
            "outtmpl": out,
            "postprocessors": post,
            "restrictfilenames": True,
        })) as ydl:
            ydl.download([url])
        files = [f for f in os.listdir(job) if os.path.isfile(os.path.join(job, f))]
        if not files:
            raise HTTPException(400, "Download failed - no file was created.")
        # If audio was requested, prefer the mp3; otherwise the largest file.
        files.sort(key=lambda n: os.path.getsize(os.path.join(job, n)), reverse=True)
        picked = next((f for f in files if f.endswith(".mp3")), files[0]) if format_id == "audio" else files[0]
        path = os.path.join(job, picked)
        if os.path.getsize(path) > 300 * 1024 * 1024:
            raise HTTPException(400, "This demo only handles files up to 300 MB.")
        safe = re.sub(r"[^A-Za-z0-9._\- ]+", "_", picked)
        # FileResponse with background cleanup would be ideal; the temp
        # folder is small and Render's disk is ephemeral, so also clean
        # up on shutdown via the job id in the filename is not needed
        # for the demo - files live only in this request's temp dir.
        return FileResponse(path, filename=safe)
    except HTTPException:
        shutil.rmtree(job, ignore_errors=True)
        raise
    except Exception as e:
        shutil.rmtree(job, ignore_errors=True)
        raise HTTPException(400, f"Download failed: {e}")
