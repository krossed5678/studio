"""Finds the second of a film that looks most like its cover (Buffer's covers are a moment of the film, not a picture of their own).
   img-venv/Scripts/python.exe automation/instagram/cover_time.py FILM COVER   -> prints the milliseconds"""
import subprocess, sys
import imageio_ffmpeg, numpy as np
from PIL import Image
W, H, FPS = 54, 96, 4
raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-threads", "2", "-t", "40", "-i", sys.argv[1], "-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, creationflags=0x08004000).stdout      # no window, below normal
F = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(float); C = np.asarray(Image.open(sys.argv[2]).convert("RGB").resize((W, H)), float)
d = np.sort(np.abs(F - C).mean(3).reshape(len(F), -1), 1)[:, : W * H // 2].mean(1)      # only the half that fits best counts: the title on the cover isn't in the film
print(int(d.argmin() * 1000 / FPS + 125))
