"""src/scripts/camera_check.py's tape measurement on a synthetic picture."""

import numpy as np

from conftest import load_script

check = load_script("camera_check")


def test_the_tape_offset_is_the_brightest_row_near_the_projection():
    grey = np.full((300, 400), 90, dtype=np.uint8)
    grey[152, :] = 240                                        # the real tape, 2 px below the projected line
    grey[160:170, 150:170] = 30                               # a dark player's head below it changes nothing
    projected = np.column_stack([np.linspace(20, 380, 50), np.full(50, 150.0)])
    offset, columns = check.tape_offset(grey, projected)
    assert offset == 2.0 and columns > 30


def test_a_hidden_tape_gives_no_offset():
    grey = np.full((300, 400), 90, dtype=np.uint8)            # nothing bright near the projection
    projected = np.column_stack([np.linspace(20, 380, 50), np.full(50, 150.0)])
    assert check.tape_offset(grey, projected) == (None, 0)
