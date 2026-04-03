"""
数据加载器模块
危急值响应链审计系统（Critical-Value-Chain-Auditor）
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..logger import get_logger
from ..models import CriticalValueEvent, DoctorHandling, NurseConfirmation
from .doctor_loader import DoctorLoader
from .lis_loader import LISLoader
from .nurse_loader import NurseLoader

# 获取模块logger
logger = get_logger(__name__)


@dataclass
class LoadStats:
    """加载统计信息"""
    source: str
    total_rows: int = 0
    valid_records: int = 0
    invalid_records: int = 0
    duplicates_removed: int = 0
    error_message: Optional[str] = None


@dataclass
class MultiSourceLoadResult:
    """多数据源统一加载结果"""
    lis_records: List[CriticalValueEvent] = field(default_factory=list)
    nurse_records: List[NurseConfirmation] = field(default_factory=list)
    doctor_records: List[DoctorHandling] = field(default_factory=list)
    lis_stats: LoadStats = field(default_factory=lambda: LoadStats(source="LIS"))
    nurse_stats: LoadStats = field(default_factory=lambda: LoadStats(source="NURSE"))
    doctor_stats: LoadStats = field(default_factory=lambda: LoadStats(source="DOCTOR"))

    @property
    def total_records(self) -> int:
        """获取总记录数（所有数据源有效记录之和）"""
        return len(self.lis_records) + len(self.nurse_records) + len(self.doctor_records)

    @property
    def has_errors(self) -> bool:
        """是否有任何加载错误"""
        return any(s.error_message for s in [self.lis_stats, self.nurse_stats, self.doctor_stats])

    def get_summary(self) -> Dict[str, Any]:
        """获取加载汇总信息"""
        return {
            "lis_records": len(self.lis_records),
            "nurse_records": len(self.nurse_records),
            "doctor_records": len(self.doctor_records),
            "total_records": self.total_records,
            "lis_stats": {
                "total": self.lis_stats.total_rows,
                "valid": self.lis_stats.valid_records,
                "invalid": self.lis_stats.invalid_records,
                "duplicates": self.lis_stats.duplicates_removed,
            },
            "nurse_stats": {
                "total": self.nurse_stats.total_rows,
                "valid": self.nurse_stats.valid_records,
                "invalid": self.nurse_stats.invalid_records,
                "duplicates": self.nurse_stats.duplicates_removed,
            },
            "doctor_stats": {
                "total": self.doctor_stats.total_rows,
                "valid": self.doctor_stats.valid_records,
                "invalid": self.doctor_stats.invalid_records,
                "duplicates": self.doctor_stats.duplicates_removed,
            },
            "errors": [
                {"source": s.source, "error": s.error_message}
                for s in [self.lis_stats, self.nurse_stats, self.doctor_stats]
                if s.error_message
            ],
        }


class MultiSourceLoader:
    """
    统一多数据源加载器

    支持并发或顺序加载 LIS危急值、护理确认、医生处理 三源数据，
    返回统一格式的加载结果和统计信息。
    """

    def __init__(self, concurrent: bool = False, max_workers: int = 3):
        """
        初始化多数据源加载器

        Args:
            concurrent: 是否使用并发加载（默认顺序加载）
            max_workers: 并发加载时的最大线程数
        """
        logger.debug("初始化多数据源加载器，并发=%s, 最大线程=%d", concurrent, max_workers)
        self._concurrent = concurrent
        self._max_workers = max_workers
        self._lis_loader = LISLoader()
        self._nurse_loader = NurseLoader()
        self._doctor_loader = DoctorLoader()
        self._last_result: Optional[MultiSourceLoadResult] = None

    def _detect_format(self, path: str) -> str:
        """
        根据文件扩展名检测数据格式

        Args:
            path: 文件路径

        Returns:
            格式类型: "csv", "excel", "json"
        """
        path_lower = path.lower()
        if path_lower.endswith(".csv"):
            return "csv"
        elif path_lower.endswith((".xlsx", ".xls")):
            return "excel"
        elif path_lower.endswith(".json"):
            return "json"
        else:
            return "csv"  # 默认为CSV

    def _load_lis(self, path: str) -> tuple[List[CriticalValueEvent], LoadStats]:
        """
        加载LIS数据

        Args:
            path: LIS数据文件路径

        Returns:
            (记录列表, 统计信息)
        """
        stats = LoadStats(source="LIS")
        try:
            fmt = self._detect_format(path)
            if fmt == "csv":
                records = self._lis_loader.load_csv(path)
            elif fmt == "excel":
                records = self._lis_loader.load_excel(path)
            elif fmt == "json":
                records = self._lis_loader.load_json(path)
            else:
                raise ValueError(f"不支持的数据格式: {fmt}")

            loader_stats = self._lis_loader.get_load_stats()
            stats.total_rows = loader_stats["total_rows"]
            stats.valid_records = loader_stats["valid_records"]
            stats.invalid_records = loader_stats["invalid_records"]
            stats.duplicates_removed = loader_stats["duplicates_removed"]
            return records, stats
        except Exception as e:
            stats.error_message = str(e)
            return [], stats

    def _load_nurse(self, path: str) -> tuple[List[NurseConfirmation], LoadStats]:
        """
        加载护理确认数据

        Args:
            path: 护理确认数据文件路径

        Returns:
            (记录列表, 统计信息)
        """
        stats = LoadStats(source="NURSE")
        try:
            fmt = self._detect_format(path)
            if fmt == "csv":
                records = self._nurse_loader.load_csv(path)
            elif fmt == "excel":
                records = self._nurse_loader.load_excel(path)
            else:
                raise ValueError(f"不支持的数据格式: {fmt}")

            loader_stats = self._nurse_loader.get_load_stats()
            stats.total_rows = loader_stats["total_rows"]
            stats.valid_records = loader_stats["valid_records"]
            stats.invalid_records = loader_stats["invalid_records"]
            stats.duplicates_removed = loader_stats["duplicates_removed"]
            return records, stats
        except Exception as e:
            stats.error_message = str(e)
            return [], stats

    def _load_doctor(self, path: str) -> tuple[List[DoctorHandling], LoadStats]:
        """
        加载医生处理数据

        Args:
            path: 医生处理数据文件路径

        Returns:
            (记录列表, 统计信息)
        """
        stats = LoadStats(source="DOCTOR")
        try:
            fmt = self._detect_format(path)
            if fmt == "csv":
                records = self._doctor_loader.load_csv(path)
            elif fmt == "excel":
                records = self._doctor_loader.load_excel(path)
            else:
                raise ValueError(f"不支持的数据格式: {fmt}")

            loader_stats = self._doctor_loader.get_load_stats()
            stats.total_rows = loader_stats["total_rows"]
            stats.valid_records = loader_stats["valid_records"]
            stats.invalid_records = loader_stats["invalid_records"]
            stats.duplicates_removed = loader_stats["duplicates_removed"]
            return records, stats
        except Exception as e:
            stats.error_message = str(e)
            return [], stats

    def load_all(
        self,
        lis_path: Optional[str] = None,
        nurse_path: Optional[str] = None,
        doctor_path: Optional[str] = None,
    ) -> MultiSourceLoadResult:
        """
        加载所有数据源

        Args:
            lis_path: LIS危急值数据文件路径
            nurse_path: 护理确认数据文件路径
            doctor_path: 医生处理数据文件路径

        Returns:
            MultiSourceLoadResult: 包含所有数据源记录和统计信息的统一结果
        """
        logger.info("开始多数据源加载：LIS=%s, 护理=%s, 医生=%s",
                    lis_path or "未指定",
                    nurse_path or "未指定",
                    doctor_path or "未指定")

        result = MultiSourceLoadResult()

        if not self._concurrent:
            # 顺序加载
            if lis_path:
                result.lis_records, result.lis_stats = self._load_lis(lis_path)
            if nurse_path:
                result.nurse_records, result.nurse_stats = self._load_nurse(nurse_path)
            if doctor_path:
                result.doctor_records, result.doctor_stats = self._load_doctor(doctor_path)
        else:
            # 并发加载
            futures = {}
            with ThreadPoolExecutor(max_workers=self._max_workers) as executor:
                if lis_path:
                    future = executor.submit(self._load_lis, lis_path)
                    futures[future] = "lis"
                if nurse_path:
                    future = executor.submit(self._load_nurse, nurse_path)
                    futures[future] = "nurse"
                if doctor_path:
                    future = executor.submit(self._load_doctor, doctor_path)
                    futures[future] = "doctor"

                for future in as_completed(futures):
                    source = futures[future]
                    records, stats = future.result()
                    if source == "lis":
                        result.lis_records = records
                        result.lis_stats = stats
                    elif source == "nurse":
                        result.nurse_records = records
                        result.nurse_stats = stats
                    elif source == "doctor":
                        result.doctor_records = records
                        result.doctor_stats = stats

        self._last_result = result

        logger.info(
            "多数据源加载完成：LIS记录=%d, 护理记录=%d, 医生记录=%d, 总记录=%d",
            len(result.lis_records),
            len(result.nurse_records),
            len(result.doctor_records),
            result.total_records,
        )

        return result

    def load_lis_only(self, path: str) -> List[CriticalValueEvent]:
        """
        仅加载LIS数据

        Args:
            path: LIS数据文件路径

        Returns:
            List[CriticalValueEvent]: LIS记录列表
        """
        records, _ = self._load_lis(path)
        return records

    def load_nurse_only(self, path: str) -> List[NurseConfirmation]:
        """
        仅加载护理确认数据

        Args:
            path: 护理确认数据文件路径

        Returns:
            List[NurseConfirmation]: 护理确认记录列表
        """
        records, _ = self._load_nurse(path)
        return records

    def load_doctor_only(self, path: str) -> List[DoctorHandling]:
        """
        仅加载医生处理数据

        Args:
            path: 医生处理数据文件路径

        Returns:
            List[DoctorHandling]: 医生处理记录列表
        """
        records, _ = self._load_doctor(path)
        return records

    def get_last_result(self) -> Optional[MultiSourceLoadResult]:
        """
        获取最后一次加载操作的结果

        Returns:
            最后一次加载的MultiSourceLoadResult，如果没有则返回None
        """
        return self._last_result

    def get_last_stats(self) -> Optional[Dict[str, Any]]:
        """
        获取最后一次加载操作的统计信息摘要

        Returns:
            统计信息字典，如果没有则返回None
        """
        if self._last_result is None:
            return None
        return self._last_result.get_summary()


__all__ = [
    "LISLoader",
    "NurseLoader",
    "DoctorLoader",
    "MultiSourceLoader",
    "MultiSourceLoadResult",
    "LoadStats",
]
