"""How much a finished video moves, how long its shots are, how bright it is. Same formula as in the Dec 26 research.
   python automation/town3d/measure.py VIDEO.mp4 [...]      needs numpy and imageio_ffmpeg (img-venv has both)"""
import sys, subprocess, numpy as np, imageio_ffmpeg
for f in sys.argv[1:]:
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-threads", "4", "-i", f, "-vf", "fps=5,scale=54:96:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(-1, 96, 54, 3).astype(float); g = a @ np.array([.299, .587, .114]); q = (a // 64).astype(int); q = (q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]).reshape(len(a), -1)
    H = np.stack([np.bincount(r, minlength=64) for r in q]); D = np.abs(np.diff(g, axis=0)).mean((1, 2)); HD = np.abs(np.diff(H, axis=0)).sum(1) / (2 * 96 * 54)
    cut = ((HD >= .30) & (D >= 12)) | (D >= 32); ix = np.flatnonzero(cut) + 1; shots = np.diff(np.concatenate([[0], ix, [len(a)]])) / 5; move = np.median(D[~cut])
    print(f"{f}: movement {move:.1f} ({'ok' if move >= 12 else 'too still, aim for 12 or more'}), middle shot {np.median(shots):.1f} s, longest {shots.max():.1f} s, brightness {g.mean():.0f}")
