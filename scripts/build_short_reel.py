#!/usr/bin/env python3
"""Build a crisp 15-20s 1080x1920 vertical Instagram Reel with Hindi voiceover from a JSON spec in queue/specs/."""
import asyncio
import json
import os
import subprocess
import sys
import glob
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE_DIR = os.path.join(REPO_ROOT, "queue")
SPECS_DIR = os.path.join(QUEUE_DIR, "specs")
POSTED_FILE = os.path.join(REPO_ROOT, "posted.json")

W, H = 1080, 1920
FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"

GOLD = (255, 209, 51)
CYAN = (56, 214, 245)
EMERALD = (52, 211, 153)
CORAL = (251, 113, 133)
WHITE = (255, 255, 255)
MUTED = (203, 213, 225)
DARK = (15, 23, 42)
CARD_BG = (11, 20, 44, 235)


def fnt(path: str, size: int):
    if not os.path.exists(path):
        path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return ImageFont.truetype(path, size)


def tsize(draw, text, font):
    b = draw.textbbox((0, 0), text, font=font)
    return b[2] - b[0], b[3] - b[1]


def draw_centered(draw, y, text, font, fill, stroke_fill=None, stroke_width=0):
    tw, th = tsize(draw, text, font)
    draw.text(((W - tw) // 2, y), text, font=font, fill=fill, stroke_fill=stroke_fill, stroke_width=stroke_width)
    return y + th


def draw_pill(draw, xy, text, font, bg, fg, border=None, border_w=2, radius=999):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=radius, fill=bg, outline=border, width=border_w if border else 0)
    tw, th = tsize(draw, text, font)
    b = draw.textbbox((0, 0), text, font=font)
    draw.text(((x1 + x2 - tw) // 2 - b[0], (y1 + y2 - th) // 2 - b[1]), text, font=font, fill=fg)


def draw_wrap(draw, y, text, font, fill, max_w, gap=10):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if tsize(draw, t, font)[0] <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    for ln in lines:
        y = draw_centered(draw, y, ln, font, fill) + gap
    return y


def make_gradient_bg(accent_rgb):
    img = Image.new("RGB", (W, H), (8, 15, 34))
    d = ImageDraw.Draw(img)
    r0, g0, b0 = 8, 15, 34
    ar, ag, ab = accent_rgb
    for y in range(H):
        t = y / H
        r = int(r0 + (ar - r0) * 0.14 * (t ** 1.6))
        g = int(g0 + (ag - g0) * 0.14 * (t ** 1.6))
        b = int(b0 + (ab - b0) * 0.14 * (t ** 1.6))
        d.line([(0, y), (W, y)], fill=(r, g, b))
    # Subtle geometric rings for modern editorial look
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for rad in (220, 380, 560):
        od.ellipse((W // 2 - rad, H - 300 - rad, W // 2 + rad, H - 300 + rad), outline=(*accent_rgb, 36), width=2)
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def synth_hindi(text: str, mp3_path: str):
    """Use gTTS Hindi with 1.24x crisp Reel tempo (reliable on GitHub Actions runners)."""
    from gtts import gTTS
    tmp = mp3_path + ".raw.mp3"
    gTTS(text, lang="hi").save(tmp)
    subprocess.run(
        ["ffmpeg", "-y", "-i", tmp, "-filter:a", "atempo=1.24", "-ar", "24000", "-ac", "1", "-b:a", "64k", mp3_path],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    os.remove(tmp)
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", mp3_path],
        text=True,
    ).strip())


def render_slide(sc: dict, idx: int, total: int, handle: str, out_png: str):
    accent = {"gold": GOLD, "cyan": CYAN, "emerald": EMERALD, "coral": CORAL}.get(sc.get("accent", "gold"), GOLD)
    bg = make_gradient_bg(accent).convert("RGBA")
    d = ImageDraw.Draw(bg)

    # Top progress bars
    gap, mx = 12, 60
    sw = (W - 2 * mx - gap * (total - 1)) / total
    for i in range(total):
        x1 = int(mx + i * (sw + gap))
        d.rounded_rectangle((x1, 64, int(x1 + sw), 74), radius=5, fill=GOLD if i < idx else (255, 255, 255, 70))

    draw_pill(d, (60, 100, 410, 156), "15s BUSINESS FACT", fnt(FONT_BOLD, 25), GOLD, DARK)
    draw_pill(d, (W - 330, 100, W - 60, 156), handle, fnt(FONT_BOLD, 26), (12, 22, 46, 210), CYAN, border=CYAN, border_w=2)

    # Big Title
    y = 260
    y = draw_wrap(d, y, sc["headline"], fnt(FONT_BOLD, 74), accent, W - 120, gap=14)
    if sc.get("subheadline"):
        draw_wrap(d, y + 10, sc["subheadline"], fnt(FONT_REG, 36), MUTED, W - 140, gap=8)

    # Main data card
    rows = sc.get("rows", [])
    if rows:
        cy1 = 580
        row_h = 112
        cy2 = cy1 + 76 + len(rows) * row_h + 68
        d.rounded_rectangle((64, cy1, W - 64, cy2), radius=34, fill=CARD_BG, outline=accent, width=3)
        ry = cy1 + 50
        for r in rows:
            d.text((112, ry + 8), r["label"], font=fnt(FONT_REG, 34), fill=WHITE)
            val_col = {"gold": GOLD, "cyan": CYAN, "emerald": EMERALD, "coral": CORAL}.get(r.get("tone", "gold"), GOLD)
            tw, _ = tsize(d, r["value"], fnt(FONT_BOLD, 38))
            d.text((W - 112 - tw, ry + 4), r["value"], font=fnt(FONT_BOLD, 38), fill=val_col)
            ry += row_h
            d.line([(112, ry - 18), (W - 112, ry - 18)], fill=(255, 255, 255, 36), width=2)
        if sc.get("badge"):
            draw_pill(d, (108, cy2 - 96, W - 108, cy2 - 28), sc["badge"], fnt(FONT_BOLD, 30), accent, DARK, radius=20)
    elif sc.get("big_stat"):
        d.rounded_rectangle((84, 620, W - 84, 1080), radius=36, fill=CARD_BG, outline=accent, width=4)
        draw_centered(d, 700, sc["big_stat"], fnt(FONT_BOLD, 118), WHITE)
        draw_wrap(d, 875, sc.get("badge", ""), fnt(FONT_BOLD, 38), accent, W - 240, gap=10)

    if sc.get("cta"):
        draw_pill(d, (130, 1280, W - 130, 1384), sc["cta"], fnt(FONT_BOLD, 44), GOLD, DARK)
        if sc.get("comment_hook"):
            draw_pill(d, (96, 1418, W - 96, 1498), sc["comment_hook"], fnt(FONT_BOLD, 30), (14, 24, 52, 235), WHITE, border=CYAN, border_w=2)

    if sc.get("source"):
        draw_centered(d, 1660, sc["source"], fnt(FONT_REG, 22), MUTED)

    bg.convert("RGB").save(out_png, quality=94)


def build_from_spec(spec_path: str):
    spec = json.load(open(spec_path, "r", encoding="utf-8"))
    reel_id = spec["id"]
    out_dir = os.path.join(QUEUE_DIR, reel_id)
    os.makedirs(out_dir, exist_ok=True)
    handle = spec.get("handle", "@daily.idea8")

    scenes = spec["scenes"]
    clips = []
    total_dur = 0.0
    for i, sc in enumerate(scenes):
        mp3 = os.path.join(out_dir, f"scene_{i+1}.mp3")
        dur = synth_hindi(sc["narration"], mp3) + 0.25
        total_dur += dur
        png = os.path.join(out_dir, f"scene_{i+1}.png")
        render_slide(sc, i, len(scenes), handle, png)
        if i == 0:
            # Save cover.jpg from Scene 1
            Image.open(png).convert("RGB").save(os.path.join(out_dir, "cover.jpg"), quality=93)
        clip = os.path.join(out_dir, f"clip_{i+1}.mp4")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-t", f"{dur:.3f}", "-i", png, "-i", mp3,
                "-vf", f"fade=t=in:st=0:d=0.18,fade=t=out:st={max(0, dur-0.15):.3f}:d=0.15,format=yuv420p",
                "-af", f"apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}",
                "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-r", "30",
                "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "2",
                clip,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        clips.append(clip)
        print(f"  scene {i+1}: {dur:.2f}s", flush=True)

    concat = os.path.join(out_dir, "concat.txt")
    with open(concat, "w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    final_mp4 = os.path.join(out_dir, "reel.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat,
            "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart", final_mp4,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    with open(os.path.join(out_dir, "caption.txt"), "w", encoding="utf-8") as f:
        f.write(spec["caption"].strip() + "\n")

    # Clean intermediate clips/png/mp3 to keep git repo lightweight
    for p in clips + [concat]:
        if os.path.exists(p):
            os.remove(p)
    for i in range(len(scenes)):
        for ext in ("png", "mp3"):
            p = os.path.join(out_dir, f"scene_{i+1}.{ext}")
            if os.path.exists(p):
                os.remove(p)

    print(f"BUILT {reel_id}: {final_mp4} ({total_dur:.2f}s, {os.path.getsize(final_mp4)/(1024*1024):.2f} MB)")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--build-next":
        posted_ids = set()
        if os.path.exists(POSTED_FILE):
            posted_ids = {x["id"] for x in json.load(open(POSTED_FILE)).get("posted", [])}
        # Only build a spec if no unposted pre-rendered folder exists in queue/
        for name in sorted(os.listdir(QUEUE_DIR)):
            folder = os.path.join(QUEUE_DIR, name)
            if name != "specs" and os.path.isdir(folder) and name not in posted_ids:
                if os.path.exists(os.path.join(folder, "reel.mp4")):
                    print(f"Pre-rendered Reel already waiting: {name} (skipping spec build)")
                    return 0
        for sp in sorted(glob.glob(os.path.join(SPECS_DIR, "*.json"))):
            sid = json.load(open(sp, encoding="utf-8"))["id"]
            if sid not in posted_ids and not os.path.exists(os.path.join(QUEUE_DIR, sid, "reel.mp4")):
                print(f"Building next spec: {sp}")
                build_from_spec(sp)
                return 0
        print("All specs already built or posted.")
        return 0
    if len(sys.argv) > 1:
        build_from_spec(sys.argv[1])
        return 0
    print("Usage: build_short_reel.py --build-next | <spec.json>")


if __name__ == "__main__":
    main()
