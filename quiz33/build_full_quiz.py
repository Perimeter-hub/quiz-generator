#!/usr/bin/env python3
import os, sys, json, math, random, shutil, subprocess, tempfile, urllib.request
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

# ── CONFIG ────────────────────────────────────────────────────────────────────
W, H = 1280, 720
FPS = 30
SR = 44100
CHANNEL = "@QuizBlitzGo"
CHANNEL_TITLE = "QuizBlitzGo"
OUT_VIDEO = "quiz33_final.mp4"
SHARED_DIR = os.path.join("..", "shared")
CACHE_DIR = "/tmp/twemoji_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

MUSIC_Q = os.path.join(SHARED_DIR, "music_question.mp3")
MUSIC_C = os.path.join(SHARED_DIR, "music_countdown.mp3")
MUSIC_A = os.path.join(SHARED_DIR, "music_answer.mp3")
AVATAR_PATH = os.path.join(SHARED_DIR, "channel_avatar.png")

COUNTDOWN_SEC = 6
QUESTION_INTRO_SEC = 2.6
ANSWER_SEC = 3.2
INTRO_SEC = 4.5
ROUND_SEC = 2.4
OUTRO_SEC = 7.0

QUESTIONS = [
    # Round 1: Easy
    (1, "ROUND 1: EASY",        "🦁👑", "The Lion King"),
    (1, "ROUND 1: EASY",        "🐠🔍", "Finding Nemo"),
    (1, "ROUND 1: EASY",        "❄️👸", "Frozen"),
    (1, "ROUND 1: EASY",        "🚢🧊", "Titanic"),
    (1, "ROUND 1: EASY",        "⚡🧙", "Harry Potter"),
    # Round 2: Medium
    (2, "ROUND 2: MEDIUM",      "🦖🌴", "Jurassic Park"),
    (2, "ROUND 2: MEDIUM",      "🏴‍☠️🚢", "Pirates of the Caribbean"),
    (2, "ROUND 2: MEDIUM",      "🐭👨‍🍳", "Ratatouille"),
    (2, "ROUND 2: MEDIUM",      "👻🚫", "Ghostbusters"),
    (2, "ROUND 2: MEDIUM",      "💊🕶️", "The Matrix"),
    # Round 3: Expert
    (3, "ROUND 3: EXPERT",      "🌀🛌", "Inception"),
    (3, "ROUND 3: EXPERT",      "🚀🕳️", "Interstellar"),
    (3, "ROUND 3: EXPERT",      "🦈🏊", "Jaws"),
    (3, "ROUND 3: EXPERT",      "🏃🍫", "Forrest Gump"),
    (3, "ROUND 3: EXPERT",      "🤖🌱", "WALL-E"),
]

THEMES = {
    1: ((20, 26, 78), (68, 22, 118), (0, 229, 255)),
    2: ((72, 18, 82), (132, 28, 76), (255, 77, 157)),
    3: ((78, 28, 16), (132, 62, 18), (255, 187, 0)),
}

# ── FONTS ─────────────────────────────────────────────────────────────────────
def load_font(size, bold=True):
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf" if bold else "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

F_HUGE   = load_font(96, True)
F_TITLE  = load_font(62, True)
F_ANS    = load_font(58, True)
F_MED    = load_font(40, True)
F_SUB    = load_font(32, True)
F_BADGE  = load_font(24, True)
F_TIMER  = load_font(74, True)

# ── AUDIO HELPERS ─────────────────────────────────────────────────────────────
def decode_mp3(path):
    if not os.path.exists(path):
        return np.zeros((SR, 2), dtype=np.float32)
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0 or not res.stdout:
        return np.zeros((SR, 2), dtype=np.float32)
    data = np.frombuffer(res.stdout, dtype=np.float32).reshape(-1, 2)
    return data.copy()

def loop_to_len(arr, n_samples):
    if len(arr) == 0:
        return np.zeros((n_samples, 2), dtype=np.float32)
    reps = int(math.ceil(n_samples / len(arr)))
    return np.tile(arr, (reps, 1))[:n_samples].copy()

def synth_tick(freq=950.0, dur=0.06, vol=0.22):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    env = np.exp(-t * 45)
    sig = (np.sin(2 * np.pi * freq * t) * env * vol).astype(np.float32)
    return np.stack([sig, sig], axis=1)

def synth_ding(dur=0.55, vol=0.28):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    env = np.exp(-t * 5.2)
    sig = (0.65 * np.sin(2 * np.pi * 880 * t) + 0.35 * np.sin(2 * np.pi * 1318.5 * t)) * env * vol
    sig = sig.astype(np.float32)
    return np.stack([sig, sig], axis=1)

def make_tts(text, out_wav):
    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    # 1) ElevenLabs API if key is configured in environment
    if api_key:
        try:
            voice_id = os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
            headers = {"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"}
            payload = {"text": text, "model_id": "eleven_multilingual_v2"}
            r = requests.post(url, headers=headers, json=payload, timeout=30)
            if r.status_code == 200 and r.content:
                mp3_tmp = out_wav + ".mp3"
                with open(mp3_tmp, "wb") as f:
                    f.write(r.content)
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3_tmp, "-ac", "2", "-ar", str(SR), out_wav], check=True)
                os.remove(mp3_tmp)
                return True
        except Exception as e:
            print(f"  [TTS fallback] ElevenLabs error: {e}")

    # 2) macOS built-in voice (free, offline, crisp)
    if shutil.which("say"):
        aiff = out_wav + ".aiff"
        voice = os.getenv("MACOS_VOICE", "Daniel")
        cmd = ["say", "-v", voice, "-r", "185", "-o", aiff, text]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode != 0:
            subprocess.run(["say", "-r", "185", "-o", aiff, text], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", aiff, "-ac", "2", "-ar", str(SR), out_wav], check=True)
        os.remove(aiff)
        return True
    return False

def load_wav_f32(path):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0 or not res.stdout:
        return np.zeros((0, 2), dtype=np.float32)
    return np.frombuffer(res.stdout, dtype=np.float32).reshape(-1, 2).copy()

# ── EMOJI / TWEMOJI ───────────────────────────────────────────────────────────
def split_emojis(s):
    """Split an emoji string into grapheme-like sequences for Twemoji lookup."""
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
            continue
        seq = ch
        i += 1
        while i < len(s):
            nxt = ord(s[i])
            if nxt in (0xFE0F, 0x200D) or (0x1F3FB <= nxt <= 0x1F3FF):
                seq += s[i]
                i += 1
                if nxt == 0x200D and i < len(s):
                    seq += s[i]
                    i += 1
            else:
                break
        out.append(seq)
    return out

def fetch_twemoji(seq, size=220):
    cps = [f"{ord(c):x}" for c in seq if ord(c) != 0xFE0F]
    cps_full = [f"{ord(c):x}" for c in seq]
    candidates = ["-".join(cps), "-".join(cps_full)]
    for name in candidates:
        local = os.path.join(CACHE_DIR, f"{name}.png")
        if os.path.exists(local):
            try:
                return Image.open(local).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
            except Exception:
                pass
        url = f"https://cdnjs.cloudflare.com/ajax/libs/twemoji/14.0.2/72x72/{name}.png"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
            with open(local, "wb") as f:
                f.write(raw)
            return Image.open(local).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        except Exception:
            continue
    # Fallback blank circle badge if download fails
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((10, 10, size - 10, size - 10), fill=(255, 255, 255, 45), outline=(255, 255, 255, 200), width=6)
    d.text((size // 2 - 22, size // 2 - 36), "?", font=F_TITLE, fill=(255, 255, 255, 240))
    return img

# ── GRAPHICS ──────────────────────────────────────────────────────────────────
def make_gradient(c1, c2):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    t = np.clip(0.65 * y + 0.35 * x, 0, 1)[..., None]
    arr[:] = (np.array(c1) * (1 - t) + np.array(c2) * t).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    # Subtle glowing bokeh circles
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for cx, cy, r, a in [(180, 140, 160, 22), (1080, 180, 190, 20), (960, 600, 170, 24), (240, 560, 150, 18)]:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, a))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

def load_avatar(size=54):
    if os.path.exists(AVATAR_PATH):
        im = Image.open(AVATAR_PATH).convert("RGBA")
    else:
        im = Image.new("RGBA", (size, size), (120, 45, 220, 255))
        d = ImageDraw.Draw(im)
        d.text((12, 10), "Q", font=F_SUB, fill=(255, 255, 255, 255))
    im = ImageOps.fit(im, (size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    ImageDraw.Draw(out).ellipse((1, 1, size - 2, size - 2), outline=(255, 255, 255, 230), width=3)
    return out

AVATAR = load_avatar(54)

def draw_centered_text(draw, text, y, font, fill=(255, 255, 255), shadow=True):
    bb = draw.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    x = (W - tw) // 2
    if shadow:
        draw.text((x + 3, y + 4), text, font=font, fill=(0, 0, 0, 180))
    draw.text((x, y), text, font=font, fill=fill)

def add_branding(img):
    """Persistent @QuizBlitzGo watermark pill at bottom-left on EVERY frame."""
    d = ImageDraw.Draw(img, "RGBA")
    px, py = 22, H - 72
    d.rounded_rectangle((px, py, px + 266, py + 54), radius=27, fill=(18, 12, 42, 200), outline=(255, 215, 0, 210), width=2)
    img.paste(AVATAR, (px + 2, py), AVATAR)
    d.text((px + 66, py + 13), CHANNEL, font=F_BADGE, fill=(255, 255, 255, 255))
    return img

def compose_base_q_card(q_num, total_q, round_num, round_label, emoji_str):
    c1, c2, accent = THEMES[round_num]
    bg = make_gradient(c1, c2)
    d = ImageDraw.Draw(bg, "RGBA")

    # Top bar: round badge (left) and question counter (right)
    d.rounded_rectangle((28, 22, 340, 72), radius=25, fill=(0, 0, 0, 130), outline=accent, width=3)
    d.text((48, 33), round_label, font=F_BADGE, fill=accent)

    badge_txt = f"{q_num} / {total_q}"
    bb = d.textbbox((0, 0), badge_txt, font=F_BADGE)
    bw = bb[2] - bb[0] + 44
    d.rounded_rectangle((W - 28 - bw, 22, W - 28, 72), radius=25, fill=(0, 0, 0, 140), outline=(255, 255, 255, 200), width=2)
    d.text((W - 28 - bw + 22, 33), badge_txt, font=F_BADGE, fill=(255, 255, 255))

    draw_centered_text(d, "GUESS THE MOVIE!", 92, F_TITLE, fill=(255, 255, 255))

    # Central emoji card
    d.rounded_rectangle((210, 185, W - 210, 495), radius=40, fill=(255, 255, 255, 26), outline=(255, 255, 255, 110), width=4)

    emojis = split_emojis(emoji_str)
    icon_size = 215 if len(emojis) <= 2 else 175
    icons = [fetch_twemoji(e, icon_size) for e in emojis]
    gap = 64
    total_w = len(icons) * icon_size + (len(icons) - 1) * gap
    sx = (W - total_w) // 2
    sy = 232 if icon_size == 215 else 252
    for i, ic in enumerate(icons):
        x = sx + i * (icon_size + gap)
        bg.paste(ic, (x, sy), ic)
        if i < len(icons) - 1:
            plus_x = x + icon_size + gap // 2 - 16
            d.text((plus_x, sy + icon_size // 2 - 36), "+", font=F_TITLE, fill=(255, 215, 0, 240))

    return add_branding(bg), accent

def make_intro_frame(t, dur):
    bg = make_gradient((28, 16, 92), (120, 24, 112))
    d = ImageDraw.Draw(bg, "RGBA")
    pulse = 1.0 + 0.04 * math.sin(t * 6.0)
    # Channel pill top
    d.rounded_rectangle((W // 2 - 220, 68, W // 2 + 220, 132), radius=32, fill=(138, 43, 226, 235), outline=(255, 215, 0, 255), width=4)
    draw_centered_text(d, f"★  {CHANNEL}  ★", 80, F_SUB, fill=(255, 255, 255))

    draw_centered_text(d, "EMOJI MOVIE QUIZ", 210, F_HUGE, fill=(255, 215, 0))
    draw_centered_text(d, "Can You Guess All 15 Movies?", 345, F_TITLE, fill=(255, 255, 255))

    # Info pills
    pills = ["⏱ 6 SEC TIMER", "🎵 MUSIC + VOICE", "🏆 3 ROUNDS"]
    pw = 290
    gap = 30
    sx = (W - (pw * 3 + gap * 2)) // 2
    for i, txt in enumerate(pills):
        x = sx + i * (pw + gap)
        d.rounded_rectangle((x, 470, x + pw, 540), radius=35, fill=(0, 0, 0, 140), outline=(0, 229, 255, 220), width=3)
        bb = d.textbbox((0, 0), txt, font=F_BADGE)
        d.text((x + (pw - (bb[2] - bb[0])) // 2, 492), txt, font=F_BADGE, fill=(255, 255, 255))

    # Subtle bottom callout
    if pulse > 1.0:
        draw_centered_text(d, "Let's Play!", 585, F_MED, fill=(0, 229, 255))
    return add_branding(bg)

def make_round_frame(round_num, label):
    c1, c2, accent = THEMES[round_num]
    bg = make_gradient(c1, c2)
    d = ImageDraw.Draw(bg, "RGBA")
    d.rounded_rectangle((180, 190, W - 180, 500), radius=45, fill=(0, 0, 0, 120), outline=accent, width=6)
    draw_centered_text(d, CHANNEL_TITLE.upper(), 230, F_SUB, fill=(255, 255, 255))
    draw_centered_text(d, label, 315, F_HUGE, fill=accent)
    return add_branding(bg)

def make_firework_seeds(n=18):
    rng = random.Random(42)
    out = []
    colors = [(255, 215, 0), (0, 229, 255), (255, 77, 157), (105, 255, 148), (255, 120, 40)]
    for i in range(n):
        cx = rng.randint(120, W - 120)
        cy = rng.randint(90, H - 180)
        t0 = rng.uniform(0.0, OUTRO_SEC - 1.2)
        col = rng.choice(colors)
        out.append((cx, cy, t0, col))
    return out

FIREWORKS = make_firework_seeds(24)

def make_outro_frame(t):
    bg = make_gradient((30, 12, 86), (112, 22, 118))
    d = ImageDraw.Draw(bg, "RGBA")

    # Animated fireworks
    for cx, cy, t0, col in FIREWORKS:
        dt = t - t0
        if 0 <= dt <= 1.2:
            prog = dt / 1.2
            radius = 25 + prog * 135
            alpha = int(255 * (1 - prog))
            for k in range(14):
                ang = 2 * math.pi * k / 14
                px = int(cx + math.cos(ang) * radius)
                py = int(cy + math.sin(ang) * radius)
                r_dot = max(2, int(7 * (1 - prog)))
                d.ellipse((px - r_dot, py - r_dot, px + r_dot, py + r_dot), fill=(col[0], col[1], col[2], alpha))

    draw_centered_text(d, "THANKS FOR PLAYING!", 125, F_TITLE, fill=(255, 215, 0))
    draw_centered_text(d, "Comment your score out of 15!", 225, F_MED, fill=(255, 255, 255))

    # Big pulsing SUBSCRIBE pill
    pulse = 1.0 + 0.045 * math.sin(t * 7.5)
    bw = int(680 * pulse)
    bh = int(112 * pulse)
    bx = (W - bw) // 2
    by = 345 - (bh - 112) // 2
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=56, fill=(230, 20, 40, 250), outline=(255, 255, 255, 255), width=6)
    draw_centered_text(d, f"🔔 SUBSCRIBE TO {CHANNEL}", by + 30, F_MED, fill=(255, 255, 255))

    draw_centered_text(d, "New Quizzes Every Week on QuizBlitzGo!", 515, F_SUB, fill=(0, 229, 255))
    return add_branding(bg)

# ── BUILD PIPELINE ────────────────────────────────────────────────────────────
def main():
    print("══════════════════════════════════════════════")
    print(f"  {CHANNEL_TITLE} — Building Full Quiz Video")
    print("══════════════════════════════════════════════")

    tmp = tempfile.mkdtemp(prefix="quiz33_")
    try:
        print("▶ Loading brand music from shared/...")
        m_q = decode_mp3(MUSIC_Q)
        m_c = decode_mp3(MUSIC_C)
        m_a = decode_mp3(MUSIC_A)
        tick_sfx = synth_tick(960.0, 0.055, 0.25)
        final_tick = synth_tick(1320.0, 0.08, 0.30)
        ding_sfx = synth_ding(0.6, 0.32)

        tts_mode = "ElevenLabs API" if os.getenv("ELEVENLABS_API_KEY", "").strip() else "macOS built-in voice (say)"
        print(f"▶ Voiceover mode: {tts_mode}")

        # Build timeline segments: (kind, payload, duration_sec, audio_array)
        segments = []

        def seg_audio(music_arr, dur_sec, voice_text=None, music_vol=0.30, sfx_list=None):
            n = int(round(dur_sec * SR))
            aud = loop_to_len(music_arr, n) * music_vol
            if voice_text:
                wpath = os.path.join(tmp, f"tts_{len(segments)}.wav")
                if make_tts(voice_text, wpath):
                    v = load_wav_f32(wpath)
                    if len(v) > 0:
                        # Place voice starting at 0.15s, duck music slightly during voice
                        start = int(0.15 * SR)
                        end = min(n, start + len(v))
                        if end > start:
                            aud[start:end] *= 0.42
                            aud[start:end] += v[: end - start] * 1.05
            if sfx_list:
                for t_off, sfx in sfx_list:
                    idx = int(t_off * SR)
                    if 0 <= idx < n:
                        end = min(n, idx + len(sfx))
                        aud[idx:end] += sfx[: end - idx]
            return np.clip(aud, -0.98, 0.98)

        # Intro
        print("▶ Preparing intro...")
        segments.append(("intro", None, INTRO_SEC, seg_audio(
            m_q, INTRO_SEC,
            f"Welcome to {CHANNEL_TITLE}! Can you guess all 15 movies from just two emojis? Let's go!",
            music_vol=0.32
        )))

        current_round = None
        total_q = len(QUESTIONS)
        for idx, (rnum, rlabel, emoji_str, answer) in enumerate(QUESTIONS, start=1):
            if rnum != current_round:
                current_round = rnum
                print(f"▶ Preparing {rlabel}...")
                segments.append(("round", (rnum, rlabel), ROUND_SEC, seg_audio(
                    m_q, ROUND_SEC, rlabel.replace(":", "."), music_vol=0.28
                )))

            print(f"  [{idx:02d}/{total_q}] {emoji_str}  →  {answer}")
            base_card, accent = compose_base_q_card(idx, total_q, rnum, rlabel, emoji_str)

            # Question intro
            segments.append(("q_intro", base_card, QUESTION_INTRO_SEC, seg_audio(
                m_q, QUESTION_INTRO_SEC, f"Question {idx}. Guess the movie!", music_vol=0.28
            )))

            # Countdown 6s with tick SFX every second
            ticks = [(s, tick_sfx if s < COUNTDOWN_SEC - 1 else final_tick) for s in range(COUNTDOWN_SEC)]
            segments.append(("countdown", (base_card, accent), COUNTDOWN_SEC, seg_audio(
                m_c, COUNTDOWN_SEC, None, music_vol=0.32, sfx_list=ticks
            )))

            # Answer reveal with ding + voiceover
            segments.append(("answer", (base_card, answer), ANSWER_SEC, seg_audio(
                m_a, ANSWER_SEC, f"It's {answer}!", music_vol=0.30, sfx_list=[(0.0, ding_sfx)]
            )))

        # Outro
        print("▶ Preparing outro with @QuizBlitzGo SUBSCRIBE CTA...")
        segments.append(("outro", None, OUTRO_SEC, seg_audio(
            m_a, OUTRO_SEC,
            f"Thanks for playing on {CHANNEL_TITLE}! Comment your score and hit subscribe for new quizzes every week!",
            music_vol=0.34, sfx_list=[(0.0, ding_sfx)]
        )))

        # Concatenate and save master audio
        master_audio = np.concatenate([s[3] for s in segments], axis=0)
        wav_path = os.path.join(tmp, "master.wav")
        pcm16 = (master_audio * 32767.0).astype(np.int16)
        import wave
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm16.tobytes())

        total_sec = sum(s[2] for s in segments)
        print(f"▶ Rendering video ({total_sec:.1f}s @ {FPS}fps) → {OUT_VIDEO} ...")

        ffmpeg_cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
            "-i", "pipe:0",
            "-i", wav_path,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            OUT_VIDEO,
        ]
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

        for kind, payload, dur, _ in segments:
            n_frames = int(round(dur * FPS))
            if kind == "intro":
                for fi in range(n_frames):
                    fr = make_intro_frame(fi / FPS, dur)
                    proc.stdin.write(fr.tobytes())
            elif kind == "round":
                rnum, rlabel = payload
                fr_bytes = make_round_frame(rnum, rlabel).tobytes()
                for _ in range(n_frames):
                    proc.stdin.write(fr_bytes)
            elif kind == "q_intro":
                fr_bytes = payload.tobytes()
                for _ in range(n_frames):
                    proc.stdin.write(fr_bytes)
            elif kind == "countdown":
                base_card, accent = payload
                for fi in range(n_frames):
                    t = fi / FPS
                    left = max(1, int(math.ceil(COUNTDOWN_SEC - t)))
                    frac = max(0.0, 1.0 - t / COUNTDOWN_SEC)
                    fr = base_card.copy()
                    d = ImageDraw.Draw(fr, "RGBA")
                    # Progress bar
                    bar_x1, bar_x2, bar_y = 260, W - 260, 540
                    d.rounded_rectangle((bar_x1, bar_y, bar_x2, bar_y + 38), radius=19, fill=(0, 0, 0, 160), outline=(255, 255, 255, 190), width=3)
                    fill_w = max(20, int((bar_x2 - bar_x1 - 8) * frac))
                    bar_col = (0, 229, 130) if frac > 0.45 else ((255, 195, 0) if frac > 0.22 else (255, 65, 65))
                    d.rounded_rectangle((bar_x1 + 4, bar_y + 4, bar_x1 + 4 + fill_w, bar_y + 34), radius=15, fill=bar_col)
                    # Big countdown badge
                    d.ellipse((W // 2 - 58, 588, W // 2 + 58, 704), fill=(18, 12, 42, 230), outline=bar_col, width=6)
                    num_txt = str(left)
                    bb = d.textbbox((0, 0), num_txt, font=F_TIMER)
                    nw, nh = bb[2] - bb[0], bb[3] - bb[1]
                    d.text((W // 2 - nw // 2, 646 - nh // 2 - 8), num_txt, font=F_TIMER, fill=(255, 255, 255))
                    proc.stdin.write(fr.tobytes())
            elif kind == "answer":
                base_card, answer = payload
                fr = base_card.copy()
                d = ImageDraw.Draw(fr, "RGBA")
                d.rounded_rectangle((170, 528, W - 170, 648), radius=34, fill=(14, 175, 86, 245), outline=(255, 255, 255, 255), width=5)
                draw_centered_text(d, f"✓  {answer}", 558, F_ANS, fill=(255, 255, 255))
                fr_bytes = fr.tobytes()
                for _ in range(n_frames):
                    proc.stdin.write(fr_bytes)
            elif kind == "outro":
                for fi in range(n_frames):
                    fr = make_outro_frame(fi / FPS)
                    proc.stdin.write(fr.tobytes())

        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            sys.exit(f"[ERROR] ffmpeg failed with code {ret}")

        size_mb = os.path.getsize(OUT_VIDEO) / (1024 * 1024)
        print("")
        print("══════════════════════════════════════════════")
        print(f"  ✅ DONE!  quiz33/{OUT_VIDEO}  ({size_mb:.1f} MB, {total_sec:.0f}s)")
        print(f"  🔔 Branded: {CHANNEL} + Subscribe Finale")
        print("══════════════════════════════════════════════")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
