"""Astral Age Sprint — make the pilot video (run on my own machine).

Renders a 45-second vertical (1080x1920) 80s New Age space-magic fantasy
pilot, entirely from code: no borrowed clips, art, music or characters.
Every pixel and every note is generated here (PIL + numpy + ffmpeg):

  * a nebula sky that drifts through four palettes (violet, teal, magenta,
    gold) over the runtime, with a twinkling starfield;
  * a striped synthwave sun sitting on the horizon;
  * a perspective grid floor rushing toward the viewer;
  * one original character, a hooded traveller with a glowing-orb staff,
    who walks toward the camera while a rotating sigil ignites above them;
  * an original synth-pad score with a pentatonic arpeggio (numpy -> WAV).

Outputs (next to this file): video.mp4, keyframes.jpg (the exact sheet
the kit's commands build), and the frame stills under ../frames/.

Run:  python3 make_video.py
Needs: python3, PIL, numpy, ffmpeg/ffprobe on PATH.
"""

import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(os.path.dirname(HERE), "frames")
W, H = 1080, 1920
DUR = 45.0
FPS_RENDER = 12
N_FRAMES = int(DUR * FPS_RENDER)
HORIZON = 1300

# Four palettes, one per ~11.25 s act: (deep sky, nebula A, nebula B, accent)
PALETTES = [
    ((11, 6, 32), (109, 40, 217), (168, 85, 247), (34, 211, 238)),    # violet
    ((4, 20, 31), (14, 165, 165), (37, 99, 235), (240, 171, 252)),    # teal
    ((28, 5, 24), (219, 39, 119), (124, 58, 237), (253, 230, 138)),   # magenta
    ((20, 15, 2), (217, 119, 6), (124, 45, 18), (103, 232, 249)),     # gold
]


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def make_sky(palette):
    """One palette's nebula sky: vertical gradient + soft colour blobs."""
    deep, na, nb, _ = palette
    top = np.array(deep, dtype=np.float32)
    bot = np.array(lerp(deep, na, 0.55), dtype=np.float32)
    grad = np.zeros((H, W, 3), dtype=np.float32)
    for y in range(H):
        f = y / H
        grad[y, :, :] = top * (1 - f) + bot * f
    img = Image.fromarray(grad.astype(np.uint8), "RGB")
    blobs = Image.new("RGB", (W // 4, H // 4), (0, 0, 0))
    bd = ImageDraw.Draw(blobs)
    rng = random.Random(7)
    for _ in range(26):
        x = rng.randint(0, W // 4)
        y = rng.randint(0, H // 3)
        r = rng.randint(20, 90)
        col = na if rng.random() < 0.5 else nb
        bd.ellipse([x - r, y - r, x + r, y + r], fill=col)
    blobs = blobs.filter(ImageFilter.GaussianBlur(18)).resize((W, H))
    return Image.blend(img, Image.composite(blobs, img, blobs.convert("L").point(lambda v: v // 3)), 0.55)


def make_sun(palette):
    """Striped synthwave sun, pre-rendered once (gradient + slits)."""
    _, _, _, accent = palette
    r = 300
    sun = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
    d = ImageDraw.Draw(sun)
    for y in range(2 * r):
        f = y / (2 * r)
        col = lerp((253, 224, 71), (219, 39, 119), f)
        d.line([(0, y), (2 * r, y)], fill=col + (255,))
    mask = Image.new("L", (2 * r, 2 * r), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
    sun.putalpha(mask)
    # Horizontal slits, thicker toward the bottom half.
    d = ImageDraw.Draw(sun)
    y = r + 20
    gap = 6
    while y < 2 * r:
        d.rectangle([0, y, 2 * r, y + gap], fill=(0, 0, 0, 255))
        y += gap + 34
        gap += 5
    return sun


def make_traveller():
    """The hooded traveller with an orb staff, as an RGBA layer."""
    layer = Image.new("RGBA", (560, 980), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ink = (8, 6, 18, 255)
    # Cloak: shoulders wide, hem flaring to the ground.
    d.polygon([(280, 130), (205, 210), (170, 480), (140, 900), (420, 900),
               (390, 480), (355, 210)], fill=ink)
    # Hood: rounded peak over a shadowed face.
    d.ellipse([205, 55, 355, 205], fill=ink)
    d.polygon([(280, 30), (215, 120), (345, 120)], fill=ink)
    d.ellipse([248, 130, 312, 175], fill=(2, 2, 8, 255))
    # Two faint eyes.
    d.ellipse([258, 148, 268, 154], fill=(150, 240, 255, 220))
    d.ellipse([292, 148, 302, 154], fill=(150, 240, 255, 220))
    # Staff: tall, in the right hand, topped with a glowing orb.
    d.rectangle([392, 60, 404, 880], fill=ink)
    d.ellipse([368, 22, 428, 82], fill=(190, 245, 255, 255))
    d.ellipse([378, 32, 418, 72], fill=(255, 255, 255, 255))
    # Cloak folds.
    d.line([(280, 230), (250, 880)], fill=(30, 22, 55, 255), width=6)
    d.line([(280, 230), (315, 880)], fill=(30, 22, 55, 255), width=6)
    return layer


def make_sigil(accent):
    """Rotating sigil: concentric rings, spokes, triangles, centre star."""
    s = 460
    layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = s // 2
    col = accent + (255,)
    faint = accent + (140,)
    for r, w in ((210, 5), (170, 3), (120, 3)):
        d.ellipse([c - r, c - r, c + r, c + r], outline=col, width=w)
    for k in range(12):
        a = math.radians(k * 30)
        d.line([(c + 120 * math.cos(a), c + 120 * math.sin(a)),
                (c + 210 * math.cos(a), c + 210 * math.sin(a))],
               fill=faint, width=3)
    for k in range(8):
        a = math.radians(k * 45 + 22)
        x, y = c + 145 * math.cos(a), c + 145 * math.sin(a)
        d.polygon([(x, y - 14), (x - 12, y + 10), (x + 12, y + 10)],
                  outline=col, width=2)
    d.polygon([(c, c - 55), (c + 48, c + 35), (c - 48, c + 35)],
              outline=col, width=3)
    d.ellipse([c - 16, c - 16, c + 16, c + 16], fill=(255, 255, 255, 230))
    return layer


def build_audio(path):
    """Original synth score: slow pads, pentatonic plucks, soft wind."""
    sr = 44100
    t = np.arange(int(DUR * sr), dtype=np.float32) / sr
    chords = [
        [110.0, 164.81, 220.0, 246.94, 329.63],   # Am9
        [87.31, 174.61, 220.0, 261.63, 329.63],   # Fmaj7
        [130.81, 164.81, 246.94, 329.63, 392.0],  # Cmaj7
        [98.0, 146.83, 196.0, 246.94, 329.63],    # G6
    ]
    pad = np.zeros_like(t)
    seg = DUR / len(chords)
    for i, chord in enumerate(chords):
        lo = max(0.0, i * seg - 1.0)
        hi = min(DUR, (i + 1) * seg + 1.0)
        m = (t >= lo) & (t < hi)
        env = np.sin(np.pi * np.clip((t[m] - lo) / max(hi - lo, 0.01), 0, 1)) ** 0.7
        trem = 0.75 + 0.25 * np.sin(2 * np.pi * 0.09 * t[m] + i)
        for j, f in enumerate(chord):
            pad[m] += (0.05 * env * trem *
                       np.sin(2 * np.pi * f * t[m] + j * 0.6))
            pad[m] += (0.02 * env * trem *
                       np.sin(2 * np.pi * f * 1.005 * t[m]))
    # Pentatonic arpeggio, one pluck every 0.45 s.
    scale = [440.0, 523.25, 659.25, 783.99, 880.0, 1046.5, 783.99, 659.25]
    arp = np.zeros_like(t)
    step = 0.45
    for n in range(int(DUR / step)):
        f = scale[n % len(scale)]
        s0 = int(n * step * sr)
        ln = int(0.9 * sr)
        tt = np.arange(ln, dtype=np.float32) / sr
        note = 0.11 * np.exp(-3.0 * tt) * np.sin(2 * np.pi * f * tt)
        note += 0.04 * np.exp(-5.0 * tt) * np.sin(2 * np.pi * f * 2 * tt)
        end = min(s0 + ln, arp.shape[0])
        arp[s0:end] += note[:end - s0]
    rng = np.random.default_rng(11)
    wind = rng.standard_normal(t.shape).astype(np.float32)
    wind = np.convolve(wind, np.ones(400) / 400, mode="same") * 0.012
    mix = pad + arp + wind
    fade = np.minimum(np.clip(t / 2.0, 0, 1), np.clip((DUR - t) / 2.0, 0, 1))
    mix *= fade
    mix /= np.max(np.abs(mix)) * 1.12
    stereo = np.stack([mix, mix * 0.98], axis=1)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((stereo * 32767).astype(np.int16).tobytes())
    print("wrote", path)


def render():
    os.makedirs(WORK, exist_ok=True)
    skies = [make_sky(p) for p in PALETTES]
    suns = [make_sun(p) for p in PALETTES]
    traveller = make_traveller()
    sigils = [make_sigil(p[3]) for p in PALETTES]
    rng = random.Random(42)
    stars = [(rng.randint(0, W), rng.randint(0, HORIZON - 80),
              rng.uniform(0.5, 2.6), rng.uniform(0.3, 1.6),
              rng.uniform(0, 6.28)) for _ in range(420)]
    motes = [(rng.randint(0, W), rng.randint(0, H),
              rng.uniform(0.5, 2.0), rng.uniform(0.15, 0.5))
             for _ in range(70)]
    seg = DUR / len(PALETTES)
    for fi in range(N_FRAMES):
        t = fi / FPS_RENDER
        phase = min(int(t / seg), len(PALETTES) - 1)
        f = (t - phase * seg) / seg
        base = Image.blend(skies[phase], skies[(phase + 1) % len(PALETTES)],
                           f * 0.9 if phase < len(PALETTES) - 1 else 0.0)
        frame = base.convert("RGBA")
        # Sun on the horizon, sinking slowly as the acts pass.
        sun = suns[phase]
        sun_y = HORIZON - 300 + int(40 * math.sin(t / DUR * math.pi))
        sun_glow = sun.filter(ImageFilter.GaussianBlur(24))
        frame.alpha_composite(sun_glow, (W // 2 - 300, sun_y))
        frame.alpha_composite(sun, (W // 2 - 300, sun_y))
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        # Stars with twinkle.
        for x, y, r, sp, ph in stars:
            a = int(90 + 165 * (0.5 + 0.5 * math.sin(sp * t + ph)))
            od.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
        # Perspective grid floor.
        gy = HORIZON
        for k in range(-6, 7):
            x0 = W // 2 + k * 60
            od.line([(x0, gy), (W // 2 + k * 320, H)], fill=(103, 232, 249, 70), width=2)
        for k in range(9):
            z = ((t * 0.25 + k / 9.0) % 1.0) ** 2
            y = gy + int(z * (H - gy))
            od.line([(0, y), (W, y)], fill=(103, 232, 249, int(30 + 90 * z)), width=2)
        # Rising motes.
        for x, y, r, sp in motes:
            yy = (y - t * 22 * sp) % H
            od.ellipse([x - r, yy - r, x + r, yy + r],
                       fill=(190, 245, 255, 130))
        frame.alpha_composite(overlay)
        # Sigil ignites above the staff from t=12 s, rotating slowly.
        if t > 12:
            a = min(1.0, (t - 12) / 4.0)
            sg = sigils[phase].rotate(t * 6, resample=Image.BICUBIC, center=(230, 230))
            scale = 0.62 * (1 + 0.06 * math.sin(t * 0.8))
            sg = sg.resize((int(460 * scale), int(460 * scale)), Image.LANCZOS)
            sg.putalpha(sg.split()[3].point(lambda v: int(v * a)))
            tx = int(W * 0.5 + 60 * math.sin(t * 0.2))
            frame.alpha_composite(sg, (tx - sg.width // 2, 180))
        # Traveller: drifts centre-ward and grows as they approach.
        sc = 0.72 + 0.45 * (t / DUR)
        tw = int(560 * sc)
        th = int(980 * sc)
        tv = traveller.resize((tw, th), Image.LANCZOS)
        bob = int(6 * math.sin(t * 2.2))
        tx = int(W * (0.30 + 0.20 * (t / DUR))) - tw // 2
        ty = H - th - 60 + bob
        rim = tv.filter(ImageFilter.GaussianBlur(6))
        glow = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.bitmap((0, 0), rim.split()[3], fill=PALETTES[phase][3] + (90,))
        frame.alpha_composite(glow, (tx - 3, ty - 3))
        frame.alpha_composite(tv, (tx, ty))
        # Vignette.
        vig = Image.new("L", (W, H), 0)
        vd = ImageDraw.Draw(vig)
        vd.ellipse([-W * 0.25, -H * 0.25, W * 1.25, H * 1.25], fill=255)
        vig = vig.filter(ImageFilter.GaussianBlur(160))
        black = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        frame = Image.composite(frame, black, vig.point(lambda v: 255 - (255 - v) // 3))
        frame.convert("RGB").save(os.path.join(WORK, f"f{fi:04d}.png"))
        if fi % 90 == 0:
            print(f"frame {fi}/{N_FRAMES} t={t:.1f}s")
    print("frames done")


def assemble():
    wav = os.path.join(WORK, "score.wav")
    build_audio(wav)
    video = os.path.join(HERE, "video.mp4")
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-framerate", str(FPS_RENDER), "-i", os.path.join(WORK, "f%04d.png"),
        "-i", wav,
        "-vf", "fps=30,format=yuv420p",
        "-c:v", "libx264", "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", "-shortest", video,
    ], check=True)
    print("wrote", video, os.path.getsize(video), "bytes")


def sheet():
    video = os.path.join(HERE, "video.mp4")
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", video],
                       capture_output=True, text=True, check=True).stdout.strip()
    print("duration", d)
    for i in range(8):
        tt = (i + 0.5) * float(d) / 8
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-ss", f"{tt:.3f}", "-i", video,
            "-frames:v", "1", "-vf",
            "scale=248:441:force_original_aspect_ratio=decrease,"
            "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
            os.path.join(HERE, f"still-{i}.png"),
        ], check=True)
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, "still-%d.png"),
        "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
        os.path.join(HERE, "keyframes.jpg"),
    ], check=True)
    for i in range(8):
        os.remove(os.path.join(HERE, f"still-{i}.png"))
    kf = os.path.join(HERE, "keyframes.jpg")
    print("wrote", kf, os.path.getsize(kf), "bytes")


if __name__ == "__main__":
    # --skip-render reuses the frames already on disk (re-run after an
    # assemble/sheet-only fix without paying for another full render).
    if "--skip-render" not in sys.argv:
        render()
    assemble()
    sheet()
