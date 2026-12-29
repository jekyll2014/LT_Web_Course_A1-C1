"""The dictionary that every check reads: tutor_model/lookup.sqlite beside this folder, or the file named in LT_LOOKUP_DB."""
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOOKUP = Path(os.environ.get('LT_LOOKUP_DB') or ROOT.parent / 'tutor_model' / 'lookup.sqlite')
TUTOR = LOOKUP.parent


def used():
    """One line for a report: which dictionary it was made with."""
    s = LOOKUP.stat()
    return f'dictionary {LOOKUP.name}, {s.st_size:,} bytes, {time.strftime("%Y-%m-%d %H:%M", time.localtime(s.st_mtime))}'
