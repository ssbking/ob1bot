import logging
import os
import stat
from logging.handlers import RotatingFileHandler
from pathlib import Path


class _PrivateRotatingFileHandler(RotatingFileHandler):
    def _open(self):
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(self.baseFilename, flags, 0o600)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise PermissionError("Log file must be a user-owned regular file")
            os.fchmod(descriptor, 0o600)
            return os.fdopen(
                descriptor,
                self.mode,
                encoding=self.encoding,
                errors=self.errors,
            )
        except Exception:
            os.close(descriptor)
            raise


def configure_rotating_logger(
    name: str = "personal_agent",
    state_home: str | Path | None = None,
) -> logging.Logger:
    if state_home is None:
        state_home = os.environ.get(
            "XDG_STATE_HOME",
            str(Path.home() / ".local" / "state"),
        )
    log_dir = Path(state_home).expanduser() / "personal-agent-os" / "logs"
    log_dir.mkdir(mode=0o700, parents=True, exist_ok=True)

    directory_info = log_dir.lstat()
    if not log_dir.is_dir() or log_dir.is_symlink():
        raise OSError("Log directory must be a real directory")
    if directory_info.st_uid != os.getuid():
        raise PermissionError("Log directory is not owned by this user")
    os.chmod(log_dir, 0o700)

    log_path = log_dir / "pda-agentd.log"
    if log_path.is_symlink():
        raise OSError("Log file must not be a symbolic link")
    if log_path.exists():
        file_info = log_path.lstat()
        if not stat.S_ISREG(file_info.st_mode):
            raise OSError("Log path must be a regular file")
        if file_info.st_uid != os.getuid():
            raise PermissionError("Log file is not owned by this user")

    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in tuple(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    handler = _PrivateRotatingFileHandler(
        log_path,
        maxBytes=1_048_576,
        backupCount=3,
        encoding="utf-8",
    )
    os.chmod(log_path, 0o600)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    logger.addHandler(handler)
    return logger
