import asyncio
import argparse
import os
import re
import textwrap
from pathlib import Path

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy import AudioFileClip, ImageClip, concatenate_videoclips


WIDTH, HEIGHT = 1080, 1920
FPS = 30
VOICE = "tr-TR-AhmetNeural"


def font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for item in candidates:
        if os.path.exists(item):
            return ImageFont.truetype(item, size)
    return ImageFont.load_default()


def make_background(index):
    # Clean, high-contrast vertical background with subtle gradient.
    top = np.array([12, 18, 38], dtype=np.float32)
    bottom = np.array([34, 12, 52], dtype=np.float32)
    arr = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        color = (top * (1 - t) + bottom * t).astype(np.uint8)
        arr[y, :, :] = color
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    # Decorative accent bars and soft geometric shapes.
    draw.rounded_rectangle((64, 150, 1016, 1770), radius=48,
                           outline=(255, 255, 255, 35), width=3)
    draw.ellipse((760, 160, 1220, 620), fill=(115, 65, 220, 28))
    draw.ellipse((-180, 1280, 300, 1760), fill=(0, 190, 210, 22))
    draw.rounded_rectangle((90, 210, 270, 226), radius=8,
                           fill=(0, 220, 210, 230))
    return img


def wrap_words(draw, text, fnt, max_width):
    words = text.split()
    lines, current = [], ""
    for word in words:
        test = (current + " " + word).strip()
        if draw.textbbox((0, 0), test, font=fnt)[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def render_scene(text, index, total):
    img = make_background(index)
    draw = ImageDraw.Draw(img)
    title_font = font(68, True)
    body_font = font(78, True)
    small_font = font(34, True)

    draw.text((96, 275), "KISA BİLGİ", font=small_font, fill=(0, 235, 220))
    draw.text((96, 345), f"{index + 1:02d} / {total:02d}",
              font=small_font, fill=(190, 198, 220))

    lines = wrap_words(draw, text, body_font, 820)
    line_heights = [draw.textbbox((0, 0), line, font=body_font)[3] for line in lines]
    total_h = sum(line_heights) + (len(lines) - 1) * 28
    y = (HEIGHT - total_h) // 2
    for line, h in zip(lines, line_heights):
        box = draw.textbbox((0, 0), line, font=body_font)
        x = (WIDTH - (box[2] - box[0])) // 2
        # dark shadow improves readability
        draw.text((x + 3, y + 5), line, font=body_font, fill=(0, 0, 0))
        draw.text((x, y), line, font=body_font, fill=(255, 255, 255))
        y += h + 28

    footer = "Takip et • Yeni videolar için"
    box = draw.textbbox((0, 0), footer, font=title_font)
    draw.text(((WIDTH - (box[2] - box[0])) // 2, 1510),
              footer, font=title_font, fill=(0, 235, 220))
    return np.array(img)


async def make_voice(text, output):
    await edge_tts.Communicate(text, VOICE, rate="+4%", volume="+0%").save(output)


def main():
    parser = argparse.ArgumentParser(description="Türkçe dikey kısa video üreticisi")
    parser.add_argument("--metin", required=True,
                        help='Videoda anlatılacak metin. Cümleleri nokta ile ayır.')
    parser.add_argument("--cikti", default="video.mp4")
    args = parser.parse_args()

    narration = re.sub(r"\s+", " ", args.metin).strip()
    scenes = [s.strip() for s in re.split(r"(?<=[.!?])\s+", narration) if s.strip()]
    if not scenes:
        raise SystemExit("Video metni boş olamaz.")

    temp_audio = Path("seslendirme.mp3")
    asyncio.run(make_voice(narration, str(temp_audio)))
    audio = AudioFileClip(str(temp_audio))

    # Give each sentence a proportional screen duration.
    weights = [max(1, len(s.split())) for s in scenes]
    durations = [audio.duration * w / sum(weights) for w in weights]
    clips = [
        ImageClip(render_scene(sentence, i, len(scenes))).with_duration(duration)
        for i, (sentence, duration) in enumerate(zip(scenes, durations))
    ]
    video = concatenate_videoclips(clips, method="compose").with_audio(audio)
    video.write_videofile(args.cikti, fps=FPS, codec="libx264",
                          audio_codec="aac", bitrate="8000k")
    audio.close()
    video.close()
    print(f"Hazır: {args.cikti}")


if __name__ == "__main__":
    main()
