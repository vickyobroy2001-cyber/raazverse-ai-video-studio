import os, re, sys, json, subprocess, textwrap, tempfile, shutil
from pathlib import Path
import requests
import edge_tts
import asyncio
from PIL import Image, ImageDraw, ImageFont
import cv2

BOT = os.environ["TELEGRAM_BOT_TOKEN"]
WORKER = os.environ["WORKER_URL"].rstrip("/")
SHARED = os.environ["WORKER_SHARED_SECRET"]
JOB_ID = os.environ["JOB_ID"]
API = f"https://api.telegram.org/bot{BOT}"
OUT = Path("output")
OUT.mkdir(exist_ok=True)

def tg(method, data=None, files=None, timeout=180):
    r = requests.post(f"{API}/{method}", data=data, files=files, timeout=timeout)
    r.raise_for_status()
    obj = r.json()
    if not obj.get("ok"):
        raise RuntimeError(obj.get("description", "Telegram API error"))
    return obj["result"]

def say(chat, text):
    tg("sendMessage", {"chat_id": chat, "text": text})

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise RuntimeError(p.stdout[-2500:])
    return p.stdout

def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines, line = [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textbbox((0,0), test, font=font)[2] <= max_width:
            line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines

async def make_voice(text, voice, path):
    communicate = edge_tts.Communicate(text=text, voice=voice, rate="+0%", volume="+0%")
    await communicate.save(str(path))

def make_story_video(text, voice, output):
    # Free storyboard renderer: narrated animated-card style scenes, not generated AI footage.
    paragraphs = [p.strip() for p in re.split(r"(?<=[.!?।])\s+|\n+", text) if p.strip()]
    paragraphs = paragraphs[:18] or [text]
    audio = OUT / "voice.mp3"
    asyncio.run(make_voice(text[:9000], voice, audio))

    font_path = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"
    if not Path(font_path).exists():
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    title_font = ImageFont.truetype(font_path, 54)
    body_font = ImageFont.truetype(font_path, 42)
    images = []
    for i, para in enumerate(paragraphs):
        im = Image.new("RGB", (720, 1280), (15, 18, 38))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((34, 34, 686, 1246), radius=34, outline=(111, 91, 190), width=4)
        d.text((65, 85), "RAAZVERSE", font=title_font, fill=(190, 170, 255))
        lines = wrap_text(d, para, body_font, 570)
        y = 330
        for line in lines[:11]:
            d.text((70, y), line, font=body_font, fill=(250, 250, 255))
            y += 66
        d.text((65, 1160), f"SCENE {i+1:02d}", font=ImageFont.truetype(font_path, 25), fill=(160, 170, 200))
        p = OUT / f"scene_{i:03d}.png"
        im.save(p)
        images.append(p)

    # Equal-duration scenes; narration is mixed over the complete sequence.
    concat = OUT / "slides.txt"
    with concat.open("w", encoding="utf-8") as f:
        for p in images:
            f.write(f"file '{p.resolve()}'\nduration 4\n")
        f.write(f"file '{images[-1].resolve()}'\n")
    silent = OUT / "silent.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
         "-t", "72", str(silent)])
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(audio), "-shortest",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output)])

def cartoon_video(input_path, output_path):
    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        raise RuntimeError("Could not open the uploaded video.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    # Keep the free runner workload manageable: max 45 seconds and max 720p.
    scale = min(1.0, 720 / max(width, height))
    nw, nh = int(width*scale), int(height*scale)
    silent = OUT / "cartoon_silent.mp4"
    writer = cv2.VideoWriter(str(silent), cv2.VideoWriter_fourcc(*"mp4v"), min(fps, 25), (nw, nh))
    count, max_frames = 0, int(min(fps,25)*45)
    while count < max_frames:
        ok, frame = cap.read()
        if not ok: break
        frame = cv2.resize(frame, (nw, nh))
        # OpenCV stylization creates a cartoon/anime-inspired look, not full generative anime.
        smooth = cv2.bilateralFilter(frame, 9, 90, 90)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.medianBlur(gray, 7)
        edges = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                      cv2.THRESH_BINARY, 9, 2)
        edges = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
        cartoon = cv2.bitwise_and(smooth, edges)
        writer.write(cartoon)
        count += 1
    cap.release()
    writer.release()
    if count == 0: raise RuntimeError("No readable video frames found.")
    # Preserve original audio where present.
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(input_path), "-map", "0:v:0",
         "-map", "1:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
         "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(output_path)])

def download_telegram_file(file_id, destination):
    info = tg("getFile", {"file_id": file_id})
    size = info.get("file_size", 0)
    if size > 20 * 1024 * 1024:
        raise RuntimeError("This bot's standard Telegram download route is limited to 20 MB. Send a shorter/compressed clip.")
    url = f"https://api.telegram.org/file/bot{BOT}/{info['file_path']}"
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    destination.write_bytes(r.content)

def main():
    update = requests.get(f"{WORKER}/job", params={"id": JOB_ID},
                          headers={"Authorization": f"Bearer {SHARED}"}, timeout=30)
    update.raise_for_status()
    data = update.json()
    msg = data.get("message", {})
    chat = msg.get("chat", {}).get("id")
    if not chat: return
    text = (msg.get("text") or msg.get("caption") or "").strip()
    command = text.split()[0].split("@")[0].lower() if text.startswith("/") else ""
    body = text[len(text.split()[0]):].strip() if text.startswith("/") else text

    try:
        if command in ("/start", "/help"):
            say(chat, "🎬 RAAZVERSE AI VIDEO STUDIO\n\n/voice male|female followed by text\n/animate followed by a Hindi/English script\n/realvideo followed by a script (storyboard video)\n/anime then attach a video (max 20 MB)\n\nFree mode uses neural Hindi voices and FFmpeg. Video generation is a storyboard, not a text-to-video AI model.")
            return

        if command == "/voice":
            parts = body.split(maxsplit=1)
            gender = parts[0].lower() if parts else "female"
            speech = parts[1] if len(parts) > 1 else ""
            if not speech: raise RuntimeError("Use: /voice male Hello, or /voice female नमस्ते")
            voice = "hi-IN-MadhurNeural" if gender in ("male","m") else "hi-IN-SwaraNeural"
            audio = OUT / "voice.mp3"
            asyncio.run(make_voice(speech[:9000], voice, audio))
            with audio.open("rb") as f:
                tg("sendAudio", {"chat_id": chat, "title": "RAAZVERSE Hindi Voice", "performer": "RAAZVERSE Studio"}, {"audio": f})
            return

        if command in ("/animate", "/realvideo"):
            if not body: raise RuntimeError(f"Send a script after {command}.")
            output = OUT / "raazverse_story.mp4"
            voice = "hi-IN-SwaraNeural"
            make_story_video(body, voice, output)
            with output.open("rb") as f:
                tg("sendVideo", {"chat_id": chat, "caption": "🎬 Your RAAZVERSE storyboard video"}, {"video": f}, timeout=240)
            return

        if command == "/anime":
            video = msg.get("video") or msg.get("document")
            if not video:
                say(chat, "Please attach a video with caption /anime. Free mode supports clips up to 20 MB and 45 seconds.")
                return
            file_id = video["file_id"]
            src = OUT / "source_video.mp4"
            download_telegram_file(file_id, src)
            result = OUT / "anime_style.mp4"
            cartoon_video(src, result)
            with result.open("rb") as f:
                tg("sendVideo", {"chat_id": chat, "caption": "✨ Cartoon/anime-inspired conversion (free OpenCV filter)"}, {"video": f}, timeout=240)
            return

        say(chat, "I didn't recognise that command. Send /help to see available commands.")
    except Exception as e:
        say(chat, "⚠️ Processing failed:\n" + str(e)[:3000])

if __name__ == "__main__":
    main()
