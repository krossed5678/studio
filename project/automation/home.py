"""Where things lie, and which channel a video belongs to. Works in every Python here, Blender's too (standard library only).
Video numbers: C01-... Town Tales (channels/channel-01), C02... Choice Stories (channels/channel-02), xname-001 every channel that was added in the Studio (channels/xname)."""
import os, re
from pathlib import Path
R = Path(os.environ.get("STUDIO_ROOT", Path(__file__).resolve().parents[1])); T = Path(os.environ.get("STUDIO_TOOLS", "C:/Studio/tools"))
NEW = r"x[a-z0-9]{1,30}-\d{3,4}"                                          # the number of a video on an added channel
OLD = {"C01": ("c1", "channel-01"), "C02": ("c2", "channel-02")}
VOTES = R / "channels/channel-02/knowledge/votes_live.json" if (R / "channels/channel-02").exists() else R / "channels/votes_live.json"
def brand(i):
    """c1, c2 or the short name of an added channel."""
    return OLD[i[:3]][0] if i[:3] in OLD else i.split("-")[0]
def folder(i):
    """The folder of the channel a video belongs to."""
    if i[:3] in OLD: return R / "channels" / OLD[i[:3]][1]
    if re.fullmatch(r"C0\d.*", i): return R / f"channels/channel-{i[1:3]}"
    return R / "channels" / i.split("-")[0]
def font(name="ARLRDBD.TTF"):
    """The round caption font comes with Office, not with Windows. Without it: Segoe UI Black, which every Windows has."""
    f = Path("C:/Windows/Fonts") / name; return str(f if f.exists() else Path("C:/Windows/Fonts/seguibl.ttf"))
