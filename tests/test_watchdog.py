import importlib.util
import os
import time
from pathlib import Path

# Load the script by its path; it is not part of the app package.
spec = importlib.util.spec_from_file_location(
    "wm_watchdog", Path(__file__).parent.parent / "watchdog" / "watchdog.py"
)
watchdog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watchdog)


def make_file(folder, name, hours_old, content=b"data"):
    path = folder / name
    path.write_bytes(content)
    when = time.time() - hours_old * 3600
    os.utime(path, (when, when))


def test_a_recent_backup_is_fresh(tmp_path):
    make_file(tmp_path, "wm-1.dump", hours_old=25)
    assert watchdog.backup_is_fresh(tmp_path)


def test_old_empty_unfinished_or_missing_backups_are_not_fresh(tmp_path):
    assert not watchdog.backup_is_fresh(tmp_path / "no-such-folder")
    make_file(tmp_path, "wm-old.dump", hours_old=27)
    make_file(tmp_path, "wm-empty.dump", hours_old=0, content=b"")
    make_file(tmp_path, "wm-half.dump.tmp", hours_old=0)
    assert not watchdog.backup_is_fresh(tmp_path)