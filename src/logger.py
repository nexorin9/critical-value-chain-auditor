"""
日志模块
危急值响应链审计系统（Critical-Value-Chain-Auditor）

提供统一的日志配置，支持控制台和文件输出
"""

import logging
import sys
from pathlib import Path
from typing import Optional

# 默认日志配置
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_DIR = "logs"
DEFAULT_LOG_FILE = "audit.log"
DEFAULT_LOG_FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


# 日志级别映射
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


class LogManager:
    """日志管理器"""

    _instance: Optional["LogManager"] = None
    _initialized: bool = False

    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化日志管理器"""
        if self._initialized:
            return

        self._log_level = DEFAULT_LOG_LEVEL
        self._log_dir = DEFAULT_LOG_DIR
        self._log_file = DEFAULT_LOG_FILE
        self._log_format = DEFAULT_LOG_FORMAT
        self._loggers: dict[str, logging.Logger] = {}
        self._file_handler: Optional[logging.FileHandler] = None
        self._console_handler: Optional[logging.StreamHandler] = None
        self._initialized = True

    def configure(
        self,
        log_level: Optional[str] = None,
        log_dir: Optional[str] = None,
        log_file: Optional[str] = None,
        log_format: Optional[str] = None,
    ) -> None:
        """
        配置日志参数

        Args:
            log_level: 日志级别 (DEBUG/INFO/WARNING/ERROR)
            log_dir: 日志目录
            log_file: 日志文件名
            log_format: 日志格式
        """
        if log_level:
            self._log_level = log_level.upper()
        if log_dir:
            self._log_dir = log_dir
        if log_file:
            self._log_file = log_file
        if log_format:
            self._log_format = log_format

        # 清除已有的处理器
        self._clear_handlers()

    def _ensure_log_dir(self) -> None:
        """确保日志目录存在"""
        log_path = Path(self._log_dir)
        if not log_path.exists():
            log_path.mkdir(parents=True, exist_ok=True)

    def _get_file_handler(self) -> logging.FileHandler:
        """
        获取文件处理器

        Returns:
            FileHandler对象
        """
        if self._file_handler is None:
            self._ensure_log_dir()
            log_path = Path(self._log_dir) / self._log_file
            self._file_handler = logging.FileHandler(
                log_path,
                mode="a",
                encoding="utf-8",
            )
            self._file_handler.setLevel(LOG_LEVELS.get(self._log_level, logging.INFO))
        return self._file_handler

    def _get_console_handler(self) -> logging.StreamHandler:
        """
        获取控制台处理器

        Returns:
            StreamHandler对象
        """
        if self._console_handler is None:
            self._console_handler = logging.StreamHandler(sys.stdout)
            self._console_handler.setLevel(LOG_LEVELS.get(self._log_level, logging.INFO))
        return self._console_handler

    def _clear_handlers(self) -> None:
        """清除所有处理器"""
        if self._file_handler:
            self._file_handler.close()
            self._file_handler = None
        if self._console_handler:
            self._console_handler.close()
            self._console_handler = None

        # 重置所有已创建的logger的处理器
        for logger in self._loggers.values():
            for handler in logger.handlers[:]:
                logger.removeHandler(handler)

    def get_logger(self, name: str) -> logging.Logger:
        """
        获取指定名称的logger

        Args:
            name: logger名称，通常使用模块名

        Returns:
            Logger对象
        """
        if name in self._loggers:
            return self._loggers[name]

        logger = logging.getLogger(name)
        logger.setLevel(LOG_LEVELS.get(self._log_level, logging.INFO))
        logger.propagate = False

        # 避免重复添加处理器
        if not logger.handlers:
            # 添加文件处理器
            file_handler = self._get_file_handler()
            file_handler.setFormatter(logging.Formatter(self._log_format, DATE_FORMAT))
            logger.addHandler(file_handler)

            # 添加控制台处理器
            console_handler = self._get_console_handler()
            console_handler.setFormatter(logging.Formatter(self._log_format, DATE_FORMAT))
            logger.addHandler(console_handler)

        self._loggers[name] = logger
        return logger

    def set_level(self, level: str) -> None:
        """
        设置全局日志级别

        Args:
            level: 日志级别 (DEBUG/INFO/WARNING/ERROR)
        """
        self._log_level = level.upper()
        level_value = LOG_LEVELS.get(self._log_level, logging.INFO)

        # 更新所有logger的级别
        for logger in self._loggers.values():
            logger.setLevel(level_value)

        # 更新处理器的级别
        if self._file_handler:
            self._file_handler.setLevel(level_value)
        if self._console_handler:
            self._console_handler.setLevel(level_value)

    def close(self) -> None:
        """关闭日志系统"""
        self._clear_handlers()
        self._loggers.clear()


# 全局日志管理器实例
_log_manager = LogManager()


def get_logger(name: str) -> logging.Logger:
    """
    获取指定名称的logger

    Args:
        name: logger名称，通常使用模块名 __name__

    Returns:
        Logger对象

    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("这是一条信息日志")
        >>> logger.error("这是一条错误日志")
    """
    return _log_manager.get_logger(name)


def configure_logging(
    log_level: Optional[str] = None,
    log_dir: Optional[str] = None,
    log_file: Optional[str] = None,
) -> None:
    """
    配置全局日志参数

    Args:
        log_level: 日志级别 (DEBUG/INFO/WARNING/ERROR)
        log_dir: 日志目录
        log_file: 日志文件名
    """
    _log_manager.configure(
        log_level=log_level,
        log_dir=log_dir,
        log_file=log_file,
    )


def set_log_level(level: str) -> None:
    """
    设置全局日志级别

    Args:
        level: 日志级别 (DEBUG/INFO/WARNING/ERROR)
    """
    _log_manager.set_level(level)


def close_logging() -> None:
    """关闭日志系统"""
    _log_manager.close()
