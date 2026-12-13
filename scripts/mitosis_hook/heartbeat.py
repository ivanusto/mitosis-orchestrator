"""Persistent per-platform "wire heartbeat": what the hooks really saw on the wire.

One small JSON file per platform, `<dir>/heartbeat-<platform>.v2.json` (counters in per-plugin-version buckets), so a doctor can tell a
silently dead platform (unhandled tool names, unreadable stdin, hook errors) from a healthy one.

Plugin versions before 2.9.1 write `heartbeat-<platform>.json`. A session started before an update keeps
running the old hooks, and an old writer rewrites that file in its own format, so 2.9.1 never writes it:
the first write of the .v2 file imports it once (a flat file becomes the "pre-2.9" bucket).

Privacy: only counters, tool names (sanitised, capped) and exception CLASS names are stored.
Never a prompt, path, message, exception text, command or tool input.

Safety: every public function swallows all exceptions and never writes to stdout/stderr.
Lossy by design: last writer wins, no lock, and events seen while throttled in a short-lived
hook process are not counted (`events` is a lower bound).

MITOSIS_HEARTBEAT=0 disables; MITOSIS_HEARTBEAT_DIR overrides the directory.
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from .common import is_claude_code_payload, is_codex_payload
from .report import REPORT_PROBLEM_CLASSES

SCHEMA = 2
MAX_BUCKETS = 6  # newest per-version buckets kept, besides the "pre-2.9" one
LEGACY_BUCKET = "pre-2.9"
MAP_KEYS = ("unhandled_spawn_tools", "tool_failures", "report_bad_scout", "report_bad_worker", "builtin_stops", "breaker")
THROTTLE_SECONDS = 60.0
MAX_NAMES = 16
BUILTIN_STOP_NAMES = ("Explore", "Plan", "general-purpose", "other")
_NAME_RE = re.compile(r"[^A-Za-z0-9_.:/-]")
_CLASS_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Counters gathered in this process and merged into the file at the next write.
_PENDING: Dict[str, Any] = {}
_EVENTS_PENDING = [0]
_VERSION: list = []


def enabled() -> bool:
    return os.environ.get("MITOSIS_HEARTBEAT", "").strip() != "0"


def platform_of(payload: Any) -> str:
    try:
        if is_codex_payload(payload):
            return "codex"
        if is_claude_code_payload(payload):
            return "claude"
    except Exception:
        pass
    return "agy"


def heartbeat_dir() -> Path:
    override = os.environ.get("MITOSIS_HEARTBEAT_DIR")
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "mitosis-orchestrator"
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "mitosis-orchestrator"


def _clean_name(name: Any) -> str:
    return _NAME_RE.sub("?", str(name))[:64] or "?"


def _bump(bucket: Dict[str, int], key: str, n: int = 1) -> None:
    if key in bucket or len(bucket) < MAX_NAMES:
        bucket[key] = int(bucket.get(key, 0)) + n


def note(*, unhandled: Optional[str] = None, failure: Optional[str] = None,
         pin: Optional[str] = None, report: Optional[bool] = None,
         report_problem: Optional[str] = None, report_scout: bool = False,
         builtin: Optional[str] = None, breaker: Optional[str] = None) -> None:
    """Queue counters from anywhere in a hook. Cheap; flushed by record_event()."""
    try:
        if not enabled():
            return
        if unhandled:
            _bump(_PENDING.setdefault("unhandled_spawn_tools", {}), _clean_name(unhandled))
        if failure:
            _bump(_PENDING.setdefault("tool_failures", {}), _clean_name(failure))
        if pin in ("verified", "mismatch", "unknown"):
            p = _PENDING.setdefault("pin", {})
            p[pin] = p.get(pin, 0) + 1
        if report is not None:
            r = _PENDING.setdefault("report", {})
            key = "ok" if report else "bad"
            r[key] = r.get(key, 0) + 1
        # Reason class only, from an allowlist: never report content. Counted per stop, so a report
        # that was blocked and then fixed counts twice.
        if report is False and report_problem in REPORT_PROBLEM_CLASSES:
            name = "report_bad_scout" if report_scout else "report_bad_worker"
            _bump(_PENDING.setdefault(name, {}), report_problem)
        # Built-in agent stops by type: a fixed allowlist of names, counts only.
        if builtin in BUILTIN_STOP_NAMES:
            _bump(_PENDING.setdefault("builtin_stops", {}), builtin)
        if breaker in ("advised", "denied", "neutral"):
            _bump(_PENDING.setdefault("breaker", {}), breaker)
    except Exception:
        pass


def _plugin_version() -> Optional[str]:
    if not _VERSION:
        version = None
        try:
            manifest = Path(__file__).resolve().parent.parent.parent / "plugin.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            value = data.get("version") if isinstance(data, dict) else None
            version = value if isinstance(value, str) else None
        except Exception:
            version = None
        _VERSION.append(version)
    return _VERSION[0]


def heartbeat_path(platform: str) -> Path:
    return heartbeat_dir() / ("heartbeat-%s.v2.json" % platform)


def legacy_heartbeat_path(platform: str) -> Path:
    """Written by plugin versions before 2.9.1; read once, never written."""
    return heartbeat_dir() / ("heartbeat-%s.json" % platform)


def _read_existing(path: Path) -> Dict[str, Any]:
    try:
        with open(str(path), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _merge_map(old: Any, new: Dict[str, int]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    if isinstance(old, dict):
        for k, v in old.items():
            if len(out) < MAX_NAMES and isinstance(k, str):
                out[k] = _int(v)
    for k, v in new.items():
        _bump(out, k, v)
    return out


def _merge_counts(old: Any, new: Dict[str, int], keys: tuple) -> Dict[str, int]:
    base = old if isinstance(old, dict) else {}
    return {k: _int(base.get(k)) + int(new.get(k, 0)) for k in keys}


def _bucket_name(version: Optional[str]) -> str:
    return _clean_name(version)[:32] if isinstance(version, str) and version else "unknown"


def _stamp(value: Any) -> Optional[str]:
    return value[:20] if isinstance(value, str) and re.match(r"^\d{4}-\d\d-\d\dT[\d:]{8}Z$", value) else None


def _merge_bucket(old: Any, pending: Dict[str, Any], events: int, replacement_chars: int) -> Dict[str, Any]:
    base = old if isinstance(old, dict) else {}
    out: Dict[str, Any] = {
        "events": _int(base.get("events")) + events,
        "stdin_replacement_chars": _int(base.get("stdin_replacement_chars")) + replacement_chars,
        "pin": _merge_counts(base.get("pin"), pending.get("pin", {}), ("verified", "mismatch", "unknown")),
        "report": _merge_counts(base.get("report"), pending.get("report", {}), ("ok", "bad")),
    }
    for key in MAP_KEYS:
        out[key] = _merge_map(base.get(key), pending.get(key, {}))
    return out


def _load_buckets(old: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Existing buckets; an old flat (pre-2.9) file becomes the "pre-2.9" bucket with unknown dates."""
    raw = old.get("buckets")
    out: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(k, str) and isinstance(v, dict):
                b = _merge_bucket(v, {}, 0, 0)
                b["first_seen"] = _stamp(v.get("first_seen"))
                b["last_seen"] = _stamp(v.get("last_seen"))
                out[_bucket_name(k)] = b
    elif any(k in old for k in ("events", "pin", "report", "unhandled_spawn_tools")):
        b = _merge_bucket(old, {}, 0, 0)
        b["first_seen"] = None
        b["last_seen"] = None
        out[LEGACY_BUCKET] = b
    return out


def _cap_buckets(buckets: Dict[str, Dict[str, Any]], current: str) -> Dict[str, Dict[str, Any]]:
    """Keep "pre-2.9", the current bucket and the newest MAX_BUCKETS-1 others by last_seen."""
    others = [k for k in buckets if k not in (LEGACY_BUCKET, current)]
    others.sort(key=lambda k: buckets[k].get("last_seen") or "")
    drop = max(0, len(others) - (MAX_BUCKETS - 1))
    dropped = set(others[:drop])
    return {k: v for k, v in buckets.items() if k not in dropped}


def _atomic_write(path: Path, data: Dict[str, Any]) -> None:
    directory = path.parent
    directory.mkdir(parents=True, exist_ok=True)
    tmp = directory / (".%s.%d.%s.tmp" % (path.name, os.getpid(), os.urandom(4).hex()))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(json.dumps(data, sort_keys=True).encode("utf-8"))
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise


def record_event(payload: Any, mode: str, *, error_class: Optional[str] = None,
                 replacement_chars: int = 0, unhandled: Optional[str] = None) -> None:
    """Record one finished hook call. Never raises, never prints."""
    try:
        if not enabled():
            return
        if unhandled:
            note(unhandled=unhandled)
        _EVENTS_PENDING[0] += 1
        informative = bool(error_class or replacement_chars or _PENDING)
        platform = platform_of(payload)
        path = heartbeat_path(platform)
        now = time.time()
        if not informative:
            try:
                if now - os.stat(str(path)).st_mtime < THROTTLE_SECONDS:
                    return  # fast path: one stat, counters stay in _EVENTS_PENDING
            except OSError:
                pass  # no file yet: write it
        old = _read_existing(path)
        imported = old.get("legacy_imported_at") if isinstance(old.get("legacy_imported_at"), int) else None
        if not old and not os.path.exists(str(path)):
            # First write: carry the older versions' counters over once.
            old = _read_existing(legacy_heartbeat_path(platform))
            imported = int(now)
        pending = dict(_PENDING)
        events = _EVENTS_PENDING[0]
        version = _plugin_version()
        name = _bucket_name(version)
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
        buckets = _load_buckets(old)
        bucket = _merge_bucket(buckets.get(name), pending, events, int(replacement_chars))
        bucket["first_seen"] = _stamp(buckets.get(name, {}).get("first_seen")) or stamp
        bucket["last_seen"] = stamp
        buckets[name] = bucket
        data: Dict[str, Any] = {
            "schema": SCHEMA,
            "plugin_version": version,
            "version": version,
            "python": "%d.%d.%d" % tuple(sys.version_info[:3]),
            "last_event": _clean_name(mode),
            "last_event_at": int(now),
            "buckets": _cap_buckets(buckets, name),
            "last_error": old.get("last_error") if isinstance(old.get("last_error"), dict) else None,
            "legacy_imported_at": imported,
        }
        if error_class:
            cls = error_class if _CLASS_RE.match(error_class) else "Exception"
            data["last_error"] = {"class": cls[:80], "event": _clean_name(mode), "at": int(now)}
        _atomic_write(path, data)
        _PENDING.clear()
        _EVENTS_PENDING[0] = 0
    except Exception:
        pass
