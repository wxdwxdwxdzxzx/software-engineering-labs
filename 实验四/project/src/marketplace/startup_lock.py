"""Serialize cooperating processes before the first schema/version read."""
import os
import time
from contextlib import contextmanager


@contextmanager
def initialization_lock(path):
    # The stable sidecar inode is deliberately retained after unlocking.
    with open(str(path) + ".init.lock", "a+b") as stream:
        # Windows byte-range locks may cover a byte beyond EOF.
        # Avoid writing that byte before acquiring the lock: another process
        # may already hold it while this opener still sees an empty file.
        if os.name == "nt":
            import msvcrt
            deadline = time.monotonic() + 30
            while True:
                try:
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Database initialization lock timed out")
                    time.sleep(0.02)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
