from __future__ import annotations

import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Optional

from loguru import logger as _logger

try:
    _logger.level("PERF")
except ValueError:
    _logger.level("PERF", no=15, color="<cyan>")


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


class LogManager:

    def __init__(
        self,
        app_name: str = "app",
        log_dir: os.PathLike | str = "logs",
        level: str = "INFO",
        rotation: str | int = "10 MB",
        retention: str | int = "7 days",
        serialize_perf: bool = False,
    ) -> None:
        self.app_name = app_name
        self.log_dir = Path(log_dir)
        self.level = level
        self.rotation = rotation
        self.retention = retention
        self.serialize_perf = serialize_perf
        self._configured = False

    def configure(self) -> None:
        if self._configured:
            return

        _ensure_dir(self.log_dir)

        _logger.remove()

        fmt = (
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | "
            f"{self.app_name} | {{process.id}} | {{thread.id}} | "
            "{name}:{function}:{line} - {message}"
        )

        # Console sink
        _logger.add(
            sys.stdout,
            level=self.level,
            backtrace=True,
            diagnose=False,
            enqueue=True,
            format=fmt,
            colorize=True,
        )

        # Application file sink
        app_log_path = self.log_dir / f"{self.app_name}.log"
        _logger.add(
            app_log_path,
            level=self.level,
            rotation=self.rotation,
            retention=self.retention,
            backtrace=True,
            diagnose=False,
            enqueue=True,
            format=fmt,
        )

        # Performance file sink (use PERF level)
        perf_log_path = self.log_dir / f"{self.app_name}_perf.log"
        perf_fmt = (
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | "
            f"{self.app_name} | {{message}} | extra={{extra}}"
        )
        _logger.add(
            perf_log_path,
            level="PERF",
            rotation=self.rotation,
            retention=self.retention,
            backtrace=False,
            diagnose=False,
            enqueue=True,
            format=None if self.serialize_perf else perf_fmt,
            serialize=self.serialize_perf,
        )

        self._configured = True

    @staticmethod
    def get_logger():
        return _logger

    def timeit(self, name: Optional[str] = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:

        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            label = name or fn.__qualname__

            def wrapper(*args: Any, **kwargs: Any):
                start = time.perf_counter()
                try:
                    return fn(*args, **kwargs)
                except Exception as exc:
                    duration_ms = (time.perf_counter() - start) * 1000
                    _logger.bind(scope=label).log(
                        "PERF",
                        "status=error | name={} | duration_ms={:.3f} | exc_type={} | msg={}",
                        label,
                        duration_ms,
                        type(exc).__name__,
                        str(exc),
                    )
                    raise

            # To ensure success logging, wrap with a function that records after call
            def wrapper_with_success(*args: Any, **kwargs: Any):
                start = time.perf_counter()
                try:
                    result = fn(*args, **kwargs)
                    duration_ms = (time.perf_counter() - start) * 1000
                    _logger.bind(scope=label).log(
                        "PERF",
                        "status=ok | name={} | duration_ms={:.3f}",
                        label,
                        duration_ms,
                    )
                    return result
                except Exception:
                    raise

            wrapper_with_success.__name__ = fn.__name__
            wrapper_with_success.__qualname__ = fn.__qualname__
            wrapper_with_success.__doc__ = fn.__doc__
            return wrapper_with_success

        return decorator

    @contextmanager
    def perf_timer(self, name: str):
        start = time.perf_counter()
        try:
            yield
            duration_ms = (time.perf_counter() - start) * 1000
            _logger.bind(scope=name).log(
                "PERF", "status=ok | name={} | duration_ms={:.3f}", name, duration_ms
            )
        except Exception as exc:
            duration_ms = (time.perf_counter() - start) * 1000
            _logger.bind(scope=name).log(
                "PERF",
                "status=error | name={} | duration_ms={:.3f} | exc_type={} | msg={}",
                name,
                duration_ms,
                type(exc).__name__,
                str(exc),
            )
            raise


# Module-level convenience
_log_manager: Optional[LogManager] = None


def init_logging(
    app_name: str = "agent_email",
    log_dir: os.PathLike | str = "logs",
    level: str = "INFO",
    rotation: str | int = "10 MB",
    retention: str | int = "7 days",
    serialize_perf: bool = False,
) -> LogManager:
    global _log_manager
    if _log_manager is None:
        _log_manager = LogManager(
            app_name=app_name,
            log_dir=log_dir,
            level=level,
            rotation=rotation,
            retention=retention,
            serialize_perf=serialize_perf,
        )
        _log_manager.configure()
    return _log_manager


# common helpers for easy imports
logger = _logger

def timeit(name: Optional[str] = None):
    manager = _log_manager or LogManager()
    if not manager._configured:
        manager.configure()
    return manager.timeit(name)


def perf_timer(name: str):
    manager = _log_manager or LogManager()
    if not manager._configured:
        manager.configure()
    return manager.perf_timer(name)
