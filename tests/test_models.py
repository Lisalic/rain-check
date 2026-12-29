"""No rain model may see the period it prices. The active tests run the real R scripts on a small invented lake and are
skipped without Docker or the R image."""
import shutil, subprocess, os
import numpy as np, pandas as pd, pytest

from raincheck.config import DATA, ROOT

THRESHOLD_DIRS = ("walk", "walk_0.25", "walk_0.50")


@pytest.mark.parametrize("folder", THRESHOLD_DIRS)
def test_no_stored_walk_model_has_seen_its_own_year(folder):
    files = sorted((DATA / "models" / folder).glob("*.parquet"))
    if not files:
        pytest.skip(f"{folder} not built")
    for f in files:
        assert pd.read_parquet(f, columns=["trained_through"]).trained_through.max() < int(f.stem), f.name


def has_image():
    return bool(shutil.which("docker")) and subprocess.run(["docker", "image", "inspect", "raincheck-r:dev"], capture_output=True).returncode == 0


needs_r = pytest.mark.skipif(not has_image(), reason="Docker or the R image is missing")


def r(folder, *args):
    cmd = ["docker", "run", "--rm", "--cpus", "2", "--memory", "1500m", "--cpu-shares", "128", "--user", f"{os.getuid()}:{os.getgid()}",
           "-v", f"{folder}:/work", "-e", "HOME=/tmp", "raincheck-r:dev", "Rscript", "--no-site-file", *args]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def small_lake(folder, alter_from=None):
    """150 invented stations, 1988 to 2001. With alter_from, every record from that year on is changed."""
    shutil.copytree(ROOT / "R", folder / "R")
    rng = np.random.default_rng(1)
    n = 150
    st = pd.DataFrame({"station": [f"USW{i:08d}" for i in range(n)], "lat": rng.uniform(30, 47, n), "lon": rng.uniform(-120, -75, n),
                       "elev": rng.uniform(0, 1500, n), "region": "Central", "first_year": 1988, "last_year": 2001})
    (folder / "data/lake").mkdir(parents=True)
    st.to_parquet(folder / "data/lake/stations.parquet")
    for year in range(1988, 2002):
        d = pd.DataFrame({"station": np.repeat(st.station, 73), "bin": np.tile(np.arange(73), n), "n": 5})
        for col, p in (("wet10", .3), ("wet25", .2), ("wet50", .1)):
            d[col] = rng.binomial(5, p, len(d))
        if alter_from and year >= alter_from:
            d[["wet10", "wet25", "wet50"]] = 5
            d = d[d.station != st.station[0]]
        out = folder / f"data/lake/model_bins/year={year}"
        out.mkdir(parents=True)
        d.to_parquet(out / "a.parquet", index=False)


@needs_r
def test_later_data_cannot_change_a_walk_forward_model(tmp_path):
    got = {}
    for name, alter_from in (("plain", None), ("priced_year_altered", 2000), ("year_before_altered", 1999)):
        small_lake(tmp_path / name, alter_from)
        r(tmp_path / name, "R/walk_forward.R", "2000", "2000")
        got[name] = {d: pd.read_parquet(tmp_path / name / "data/models" / d / "2000.parquet") for d in THRESHOLD_DIRS}
    for d in THRESHOLD_DIRS:
        pd.testing.assert_frame_equal(got["plain"][d], got["priced_year_altered"][d])
        # Without this the comparison above could pass because the model ignores the data altogether.
        both = got["plain"][d].merge(got["year_before_altered"][d], on=["station", "bin"], suffixes=("", "_altered"))
        assert len(both) and not np.allclose(both.p, both.p_altered)
    assert not np.allclose(got["plain"]["walk"].p, got["plain"]["walk_0.50"].p)


@needs_r
def test_a_finished_model_is_never_overwritten(tmp_path):
    shutil.copytree(ROOT / "R", tmp_path / "R")
    run = tmp_path / "data/models/m-old"
    run.mkdir(parents=True)
    (run / "info.json").write_text("{}")
    assert "already trained" in r(tmp_path, "R/train.R", "m-old", "1995", "2024")
    assert [f.name for f in run.iterdir()] == ["info.json"] and (run / "info.json").read_text() == "{}"
