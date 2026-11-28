"""WHEEL score: the default manifest score. python starter/score.py -> starter/audio/score.wav"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kit"))
from autoscore import score  # noqa: E402

if __name__ == "__main__":
    score(HERE / "render_data" / "manifest.json", HERE / "audio" / "score.wav", root=110.0)
