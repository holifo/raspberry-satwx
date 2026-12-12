#!/usr/bin/env python3
"""Of two overlapping Meteor passes, keep the higher one.

    select_best_overlapping_passes.py DB

M2 3 and M2 4 share one dongle, so two passes that overlap can't both be recorded: the one with
the lower maximum elevation is dropped (its at job and its predict_passes row). Each pass is
compared with the last pass that was kept, not just its neighbour.
"""
import os
import sqlite3
import sys
from datetime import datetime

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: {} <database_path>".format(sys.argv[0]))
        sys.exit(1)

    conn = sqlite3.connect(os.path.expanduser(sys.argv[1]))
    cursor = conn.cursor()
    cursor.execute("SELECT sat_name, pass_start, pass_end, max_elev, is_active, pass_start_azimuth, direction, "
                   "azimuth_at_max, at_job_id FROM predict_passes WHERE sat_name LIKE 'METEOR%' ORDER BY pass_start")
    passes = cursor.fetchall()

    def drop_pass(p):
        """Remove a pass's at job (by its id) and its row."""
        print("Overlapping pass at:", datetime.fromtimestamp(p[1]).strftime("%Y-%m-%d %H:%M:%S"), p[0])
        if p[8]:
            os.system("atrm {} 2>/dev/null".format(int(p[8])))
        cursor.execute("DELETE FROM predict_passes WHERE pass_start = ? AND sat_name = ?", (p[1], p[0]))
        conn.commit()

    kept = None
    for p in passes:
        if kept is not None and kept[1] < p[1] < kept[2]:
            drop = p if kept[3] > p[3] else kept
            if drop[8] != 0:
                drop_pass(drop)
                if drop is kept:
                    kept = p
                continue
        kept = p

    conn.close()
    print("Finished comparing and deleting rows based on max_elev")
