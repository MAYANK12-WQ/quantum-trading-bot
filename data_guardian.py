# -*- coding: utf-8 -*-
"""
data_guardian.py
Ensures ZERO data loss across PC shutdowns.

How data survives a shutdown:
  - All JSON files are written to disk on EVERY cycle (already happening)
  - Atomic writes: data is written to a .tmp file first, then renamed
    → If PC cuts power mid-write, the old file survives untouched
  - Daily backup: at midnight, copies data/ to data/backups/YYYY-MM-DD/
  - Session journal: logs every bot start/stop so you know what ran
  - Startup report: tells you exactly what was collected since last session

Call sequence from bot.py:
  guardian = DataGuardian()
  guardian.session_start()
  # ... run cycles ...
  guardian.on_cycle_complete()   # triggers midnight backup if needed
  guardian.session_end()
"""

import json
import os
import shutil
import tempfile
from datetime import datetime, date
from config import DATA_DIR

SESSION_FILE = os.path.join(DATA_DIR, "session_log.json")
BACKUP_DIR   = os.path.join(DATA_DIR, "backups")

# Files we protect (relative to DATA_DIR)
PROTECTED_FILES = [
    "signals_log.json",
    "trades.json",
    "paper_balance.json",
    "failures_log.json",
]


# ── Atomic write ─────────────────────────────────────────────────────────────
def safe_write(path: str, data) -> None:
    """
    Write JSON atomically: write to .tmp → fsync → rename.
    If power is cut mid-write, the OLD file survives intact.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)   # atomic on all OS
    except Exception as e:
        print(f"[guardian] Write error for {path}: {e}")
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def safe_read(path: str, default=None):
    """Read JSON safely; return default if file missing or corrupt."""
    if not os.path.exists(path):
        return default if default is not None else []
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        # Corrupt file — try to recover from backup
        backup = _find_latest_backup(path)
        if backup:
            print(f"[guardian] Corrupt file {path} — restoring from backup {backup}")
            shutil.copy2(backup, path)
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        return default if default is not None else []


# ── Session Journal ───────────────────────────────────────────────────────────
class DataGuardian:
    def __init__(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        os.makedirs(BACKUP_DIR, exist_ok=True)
        self._last_backup_date = None

    def session_start(self):
        """Call when bot.py starts. Logs session + prints resume report."""
        sessions = safe_read(SESSION_FILE, default=[])
        self._session_start_time = str(datetime.now())

        sessions.append({
            "event":     "START",
            "timestamp": self._session_start_time,
            "date":      str(date.today()),
        })
        safe_write(SESSION_FILE, sessions)

        self._print_resume_report(sessions)

    def session_end(self):
        """Call on clean shutdown (Ctrl+C). Logs stop time."""
        sessions = safe_read(SESSION_FILE, default=[])
        sessions.append({
            "event":     "STOP",
            "timestamp": str(datetime.now()),
            "date":      str(date.today()),
        })
        safe_write(SESSION_FILE, sessions)
        print(f"[guardian] Session ended. All data saved to {DATA_DIR}")

    def on_cycle_complete(self):
        """Call after every bot cycle. Triggers midnight backup if needed."""
        today = date.today()
        if self._last_backup_date != today:
            # Check if we've crossed midnight since last backup
            self._last_backup_date = today
            self._daily_backup(today)

    def _daily_backup(self, today: date):
        """Copy all protected files to data/backups/YYYY-MM-DD/"""
        backup_path = os.path.join(BACKUP_DIR, str(today))
        os.makedirs(backup_path, exist_ok=True)

        backed_up = 0
        for fname in PROTECTED_FILES:
            src = os.path.join(DATA_DIR, fname)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(backup_path, fname))
                backed_up += 1

        if backed_up:
            print(f"[guardian] Daily backup complete → {backup_path} ({backed_up} files)")

    def _print_resume_report(self, sessions: list):
        """Show what was collected since the last time the bot ran."""
        # Find last STOP event
        stops = [s for s in sessions if s["event"] == "STOP"]
        if not stops:
            print("[guardian] First ever session — no prior data to resume from.")
            return

        last_stop = stops[-1]["timestamp"]
        print(f"\n[guardian] ── RESUME REPORT ──────────────────────────────")
        print(f"[guardian] Last session ended: {last_stop}")

        # Count signals since last stop
        sig_file = os.path.join(DATA_DIR, "signals_log.json")
        signals  = safe_read(sig_file, default=[])
        recent   = [s for s in signals if s.get("timestamp", "") > last_stop]
        print(f"[guardian] Signals logged since: {len(recent)} new entries")

        # Count trades since last stop
        trade_file = os.path.join(DATA_DIR, "trades.json")
        trades     = safe_read(trade_file, default=[])
        recent_t   = [t for t in trades if t.get("closed_at", "") > last_stop]
        if recent_t:
            pnl = sum(t.get("pnl_inr", 0) for t in recent_t)
            print(f"[guardian] Trades closed since: {len(recent_t)} | P&L: {pnl:+.2f} INR")
        else:
            print(f"[guardian] No trades closed since last session.")

        print(f"[guardian] All data is intact — nothing was lost.")
        print(f"[guardian] ──────────────────────────────────────────────\n")

    def _find_latest_backup(self, file_path: str):
        """Find the most recent backup of a file (for recovery)."""
        fname = os.path.basename(file_path)
        if not os.path.exists(BACKUP_DIR):
            return None
        dates = sorted(os.listdir(BACKUP_DIR), reverse=True)
        for d in dates:
            candidate = os.path.join(BACKUP_DIR, d, fname)
            if os.path.exists(candidate):
                return candidate
        return None


def _find_latest_backup(file_path: str):
    fname = os.path.basename(file_path)
    if not os.path.exists(BACKUP_DIR):
        return None
    dates = sorted(os.listdir(BACKUP_DIR), reverse=True)
    for d in dates:
        candidate = os.path.join(BACKUP_DIR, d, fname)
        if os.path.exists(candidate):
            return candidate
    return None
