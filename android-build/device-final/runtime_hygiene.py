"""Bounded Kodi runtime housekeeping, NOT Android clear-data or a crash cure.

Only flat, native FileItemList disk-cache files are candidates. No profile scan,
no recursive delete, no extraction/cache/apk, no thumbnails/DB/VIP/addon data.
Kodi Omega xbmc/FileItem.cpp:GetDiscFileCache documents these exact names.
"""
import fcntl
import json
import os
import re
import stat
import time

CACHE_NAME = re.compile(r'(?:(?:r|mdb|vdb|sp|[0-9]+)-)?[0-9a-f]{8}\.fi\Z')
MAX_ENTRIES = 512
MAX_SECONDS = 0.15
MAX_AGE = 7 * 86400


def _directory_fd(path):
    """Reject symlinks in EVERY path component; retain fd for race-safe unlink."""
    if not path or not os.path.isabs(path):
        raise ValueError('unresolved special path')
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.split('/'):
            if part in ('', '.'):
                continue
            if part == '..':
                raise ValueError('parent path')
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except Exception:
        os.close(fd)
        raise


def clean_cache(temp, now=None):
    """Only empty or >=7-day-old known .fi caches; fresh warm cache retained.

    Missing/permission-denied/unsupported storage means skip, never broaden.
    Does not read cache contents or logs; startup work is bounded by count/time.
    """
    now = time.time() if now is None else now
    result = {'examined': 0, 'removed': 0, 'bytes': 0, 'bounded': False, 'skipped': False}
    start = time.monotonic()
    try:
        fd = _directory_fd(os.path.join(temp, 'archive_cache'))
        try:
            with os.scandir(fd) as entries:
                for entry in entries:
                    if result['examined'] >= MAX_ENTRIES or time.monotonic() - start >= MAX_SECONDS:
                        result['bounded'] = True
                        break
                    result['examined'] += 1
                    if not CACHE_NAME.fullmatch(entry.name):
                        continue
                    info = os.stat(entry.name, dir_fd=fd, follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                        continue
                    if now - info.st_mtime < (MAX_AGE if info.st_size else 300):
                        continue
                    # unlink cannot follow a replacement symlink; no content or directory opens.
                    os.unlink(entry.name, dir_fd=fd)
                    result['removed'] += 1
                    result['bytes'] += info.st_size
        finally:
            os.close(fd)
    except (OSError, ValueError, NotImplementedError):
        result['skipped'] = True
    result['milliseconds'] = round((time.monotonic() - start) * 1000, 2)
    return result


class Session:
    """One bootstrap owner, shutdown hook and interrupted-session diagnostic.

    A dirty marker means interrupted/unobserved shutdown, NOT confirmed crash.
    Never delete lock files: unlinking flock locks could create two owners.
    """
    def __init__(self, profile, temp, log=lambda message: None):
        self.profile, self.temp, self.log = profile, temp, log
        self.fd = None
        self.owner = False

    def _write(self, value):
        data = json.dumps(value, sort_keys=True).encode()
        # Remove only our diagnostic temp entry; never truncate a linked target.
        try:
            os.unlink('session.json.tmp', dir_fd=self.fd)
        except FileNotFoundError:
            pass
        fd = os.open('session.json.tmp', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=self.fd)
        try:
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace('session.json.tmp', 'session.json', src_dir_fd=self.fd, dst_dir_fd=self.fd)

    def start(self):
        try:
            # Validate parent before creating ONLY our own diagnostic directory.
            parent = _directory_fd(self.profile)
            try:
                try:
                    os.mkdir('smarted-runtime', 0o700, dir_fd=parent)
                except FileExistsError:
                    pass
                self.fd = os.open('smarted-runtime', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            finally:
                os.close(parent)
            self.lock = os.open('owner.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=self.fd)
            try:
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(self.lock)
                os.close(self.fd)
                self.fd = None
                self.log('runtime: bootstrap already owned; duplicate skipped')
                return False
            self.owner = True
            previous = {}
            try:
                fd = os.open('session.json', os.O_RDONLY | os.O_NOFOLLOW, dir_fd=self.fd)
                with os.fdopen(fd) as handle:
                    previous = json.loads(handle.read(65536))
                if not isinstance(previous, dict):
                    previous = {}
            except (OSError, ValueError):
                pass
            interrupted = previous.get('phase') == 'running'
            self.value = {'schema': 1, 'phase': 'running', 'pid': os.getpid(), 'started': time.time(),
                          'previous_shutdown_unobserved': interrupted,
                          'previous_phase': previous.get('phase', 'unknown'),
                          'startup_cleanup': clean_cache(self.temp)}
            self._write(self.value)
            self.log('runtime: ' + json.dumps(self.value, sort_keys=True))
        except Exception as error:
            # Cleanup must never prevent the functional app from starting.
            self.log('runtime: housekeeping unavailable: ' + type(error).__name__)
        return True

    def finish(self, controlled):
        if not self.owner:
            return
        try:
            if controlled:
                self.value.update(phase='clean', finished=time.time(), shutdown_cleanup=clean_cache(self.temp))
                self._write(self.value)
                self.log('runtime: ' + json.dumps(self.value, sort_keys=True))
            else:
                self.log('runtime: service ended without Kodi shutdown; dirty marker retained')
        except Exception as error:
            self.log('runtime: shutdown diagnostic unavailable: ' + type(error).__name__)
        finally:
            fcntl.flock(self.lock, fcntl.LOCK_UN)
            os.close(self.lock)
            os.close(self.fd)
            self.owner = False


def run(main, monitor, profile, temp, log):
    session = Session(profile, temp, log)
    if not session.start():
        return
    try:
        main(monitor)
        # Existing slow-boot branches return after spawning daemon workers.
        # Keep their interpreter/observers alive until Kodi actually shuts down.
        while not monitor.abortRequested():
            if monitor.waitForAbort(1):
                break
    finally:
        session.finish(bool(monitor.abortRequested()))
