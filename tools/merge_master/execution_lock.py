"""Single local writer for Merge Master's durable state and audit chain."""
from contextlib import contextmanager
from functools import wraps
import os
from pathlib import Path
import stat


@contextmanager
def execution_lock(outdir, audit):
    """Hold persistent lock inodes; never unlink them on release.

    This is a host/shared-filesystem lock, not a distributed lease. Every
    participant must share at least one of the same state/audit lock paths.
    """
    import fcntl  # unsupported systems fail closed before any writes

    state = Path(outdir).resolve() / ".merge-master.lock"
    audit = Path(audit).resolve()
    audit_lock = audit.with_name("." + audit.name + ".merge-master.lock")
    fds = []
    locked_inodes = set()
    try:
        for path in sorted({state, audit_lock}):
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            fds.append(fd)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise SystemExit("refused: Merge Master lock is not a regular file")
            # Two hard-linked pathnames can name the same lock inode. flock
            # on a second independent open of our own inode self-contends.
            identity = (info.st_dev, info.st_ino)
            if identity in locked_inodes:
                continue
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked_inodes.add(identity)
            except BlockingIOError as exc:
                raise SystemExit("refused: another Merge Master writer holds " + str(path)) from exc
        yield
    finally:
        # Closing also releases locks after exceptions or process death.
        for fd in reversed(fds):
            os.close(fd)


def exclusive_command(fn):
    """Guard CLI commands that write shared state, including plans."""
    @wraps(fn)
    def guarded(args):
        with execution_lock(args.outdir, args.audit):
            return fn(args)
    return guarded
