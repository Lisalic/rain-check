import functools, hashlib, os, pathlib
import yaml

ROOT = pathlib.Path(os.environ.get("RAINCHECK_ROOT", pathlib.Path(__file__).resolve().parents[1]))
DATA = pathlib.Path(os.environ.get("RAINCHECK_DATA", ROOT / "data"))


@functools.cache
def assumptions(stored: str | None = None) -> dict:
    """Today's assumptions, or with "version/hash" the archived ones that an old quote was made with."""
    f = ROOT / "config/assumptions.yaml"
    if stored:
        f = ROOT / f"config/archive/{stored.replace('/', '-')}.yaml"
        if not f.exists():
            raise KeyError(stored)
    raw = f.read_text()
    c = yaml.safe_load(raw)
    c["hash"] = hashlib.sha256(raw.encode()).hexdigest()[:12]
    return c
