"""WHEEL HUD: the default manifest HUD, unchanged. Everything on it is read from render_data/manifest.json."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kit"))
from hud import ManifestHUD  # noqa: E402

HUD = ManifestHUD(HERE / "render_data" / "manifest.json", verdict="IT TURNS")
draw = HUD.draw
