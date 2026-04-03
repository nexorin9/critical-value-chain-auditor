"""
LIS危急值数据加载器
危急值响应链审计系统（Critical-Value-Chain-Auditor）
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from ..config import LIS_CRITICAL_VALUE_MAPPING
from ..logger import get_logger
from ..models import CriticalValueEvent
from ..validators import (
    validate_name_format,
    validate_numeric_range,
    validate_patient_id_format,
    validate_required_fields,
    validate_timestamp,
)

# 获取模块logger
logger = get_logger(__name__)


class LISLoader:
    """LIS危急值数据加载器，支持CSV/Excel/JSON格式"""

    # 必填字段
    REQUIRED_FIELDS = [
        "patient_id",
        "patient_name",
        "test_item",
        "critical_value",
        "result_value",
        "report_time",
    ]

    # 数值字段及其合理范围
    NUMERIC_RANGES = {
        "critical_value": (None, None),  # 危急值范围不设限制，由业务决定
        "result_value": (None, None),
    }

    def __init__(self):
        """初始化加载器"""
        logger.debug("初始化LIS危急值数据加载器")
        self._field_mapping = LIS_CRITICAL_VALUE_MAPPING.copy()
        self._records: List[CriticalValueEvent] = []
        self._load_stats = {
            "total_rows": 0,
            "valid_records": 0,
            "invalid_records": 0,
            "duplicates_removed": 0,
        }

    def load_csv(self, path: str) -> List[CriticalValueEvent]:
        """
        从CSV文件加载LIS危急值记录

        Args:
            path: CSV文件路径

        Returns:
            List[CriticalValueEvent]: 加载的危急值事件列表
        """
        logger.info("从CSV加载LIS危急值记录: %s", path)
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        df = pd.read_csv(path, dtype=str)
        df = df.fillna("")
        self._load_stats["total_rows"] = len(df)
        logger.debug("CSV原始记录数: %d", len(df))

        # 标准化字段名
        df = self._normalize_columns(df)

        # 验证数据
        df = self._validate_data(df)

        # 去重
        df = self._deduplicate(df)

        # 转换为模型对象
        self._records = self._to_model_list(df)
        self._load_stats["valid_records"] = len(self._records)

        logger.info(
            "CSV加载完成：总行数=%d, 有效记录=%d, 无效=%d, 去重=%d",
            self._load_stats["total_rows"],
            self._load_stats["valid_records"],
            self._load_stats["invalid_records"],
            self._load_stats["duplicates_removed"],
        )

        return self._records

    def load_excel(self, path: str, sheet_name: Optional[str] = None) -> List[CriticalValueEvent]:
        """
        从Excel文件加载LIS危急值记录

        Args:
            path: Excel文件路径
            sheet_name: 工作表名称，默认为第一个工作表

        Returns:
            List[CriticalValueEvent]: 加载的危急值事件列表
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        if sheet_name:
            df = pd.read_excel(path, dtype=str, sheet_name=sheet_name)
        else:
            df = pd.read_excel(path, dtype=str)

        df = df.fillna("")
        self._load_stats["total_rows"] = len(df)

        # 标准化字段名
        df = self._normalize_columns(df)

        # 验证数据
        df = self._validate_data(df)

        # 去重
        df = self._deduplicate(df)

        # 转换为模型对象
        self._records = self._to_model_list(df)
        self._load_stats["valid_records"] = len(self._records)

        return self._records

    def load_json(self, path: str) -> List[CriticalValueEvent]:
        """
        从JSON文件加载LIS危急值记录

        Args:
            path: JSON文件路径

        Returns:
            List[CriticalValueEvent]: 加载的危急值事件列表
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 支持JSON数组或包含数组的对象
        if isinstance(data, dict):
            if "records" in data:
                df = pd.DataFrame(data["records"])
            elif "data" in data:
                df = pd.DataFrame(data["data"])
            else:
                df = pd.DataFrame([data])
        elif isinstance(data, list):
            df = pd.DataFrame(data)
        else:
            raise ValueError("JSON格式不支持，应为数组或包含记录的对象")

        df = df.fillna("")
        self._load_stats["total_rows"] = len(df)

        # 标准化字段名
        df = self._normalize_columns(df)

        # 验证数据
        df = self._validate_data(df)

        # 去重
        df = self._deduplicate(df)

        # 转换为模型对象
        self._records = self._to_model_list(df)
        self._load_stats["valid_records"] = len(self._records)

        return self._records

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        将源系统字段名映射为标准字段名

        Args:
            df: 原始DataFrame

        Returns:
            字段名标准化后的DataFrame
        """
        # 反转映射：标准字段名 -> 源字段名
        # 首先找到每列对应的标准字段名
        rename_dict = {}
        for col in df.columns:
            col_lower = col.lower().strip()
            if col_lower in self._field_mapping:
                standard_name = self._field_mapping[col_lower]
                rename_dict[col] = standard_name

        # 执行重命名
        df = df.rename(columns=rename_dict)

        return df

    def _validate_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        验证数据完整性

        Args:
            df: 待验证的DataFrame

        Returns:
            验证通过后的DataFrame
        """
        initial_count = len(df)
        errors = []

        for idx, row in df.iterrows():
            row_errors = []
            record = row.to_dict()

            # 检查必填字段（使用validators）
            ok, field_errors = validate_required_fields(record, self.REQUIRED_FIELDS)
            if not ok:
                row_errors.extend(field_errors)

            # 检查患者ID格式
            if "patient_id" in row and str(row.get("patient_id", "")).strip():
                ok, err = validate_patient_id_format(row["patient_id"])
                if not ok:
                    row_errors.append(f"患者ID: {err}")

            # 检查患者姓名格式
            if "patient_name" in row and str(row.get("patient_name", "")).strip():
                ok, err = validate_name_format(row["patient_name"])
                if not ok:
                    row_errors.append(f"患者姓名: {err}")

            # 检查时间格式（使用validators）
            if "report_time" in row and str(row.get("report_time", "")).strip():
                ok, err = validate_timestamp(row["report_time"])
                if not ok:
                    row_errors.append(f"报告时间: {err}")

            # 检查数值范围（使用validators）
            for field, (min_val, max_val) in self.NUMERIC_RANGES.items():
                if field in row and str(row.get(field, "")).strip():
                    ok, err = validate_numeric_range(row[field], min_val, max_val)
                    if not ok:
                        row_errors.append(f"{field}: {err}")

            if row_errors:
                errors.append((idx, row_errors))
                logger.debug("LIS记录验证失败 [%s]: %s", idx, row_errors)

        # 移除无效行
        if errors:
            invalid_indices = [idx for idx, _ in errors]
            df = df.drop(index=invalid_indices)
            self._load_stats["invalid_records"] = initial_count - len(df)

        return df

    def _is_valid_datetime(self, value: Any) -> bool:
        """
        检查值是否为有效的时间格式

        Args:
            value: 待检查的值

        Returns:
            是否为有效时间
        """
        if pd.isna(value) or str(value).strip() == "":
            return False

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y/%m/%d %H:%M",
            "%Y-%m-%d",
            "%Y/%m/%d",
            "%Y%m%d %H:%M:%S",
            "%Y%m%d%H%M%S",
        ]

        value_str = str(value).strip()
        for fmt in formats:
            try:
                datetime.strptime(value_str, fmt)
                return True
            except ValueError:
                continue

        return False

    def _deduplicate(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        基于LIS_ID去重

        Args:
            df: 待去重的DataFrame

        Returns:
            去重后的DataFrame
        """
        initial_count = len(df)

        # 优先使用lis_id去重
        if "lis_id" in df.columns:
            df = df.drop_duplicates(subset=["lis_id"], keep="first")
        # 如果没有lis_id，使用patient_id + report_time组合
        elif "patient_id" in df.columns and "report_time" in df.columns:
            df = df.drop_duplicates(subset=["patient_id", "report_time"], keep="first")
        else:
            # 简单去重
            df = df.drop_duplicates(keep="first")

        self._load_stats["duplicates_removed"] = initial_count - len(df)

        return df

    def _to_model_list(self, df: pd.DataFrame) -> List[CriticalValueEvent]:
        """
        将DataFrame转换为CriticalValueEvent列表

        Args:
            df: 待转换的DataFrame

        Returns:
            CriticalValueEvent列表
        """
        records = []

        for idx, row in df.iterrows():
            try:
                # 解析时间
                report_time = self._parse_datetime(row.get("report_time", ""))

                # 生成内部ID
                internal_id = f"LIS_{idx + 1}"

                record = CriticalValueEvent(
                    id=internal_id,
                    lis_id=str(row.get("lis_id", internal_id)).strip(),
                    patient_id=str(row.get("patient_id", "")).strip(),
                    patient_name=str(row.get("patient_name", "")).strip(),
                    test_item=str(row.get("test_item", "")).strip(),
                    critical_value=float(row.get("critical_value", 0)),
                    result_value=float(row.get("result_value", 0)),
                    unit=str(row.get("unit", "")).strip(),
                    report_time=report_time,
                    push_department=str(row.get("push_department", "")).strip(),
                    push_doctor=str(row.get("push_doctor", "")).strip(),
                )
                records.append(record)
            except Exception:
                # 跳过转换失败的行
                continue

        return records

    def _parse_datetime(self, value: Any) -> datetime:
        """
        解析时间值

        Args:
            value: 时间值（字符串或datetime对象）

        Returns:
            datetime对象
        """
        if isinstance(value, datetime):
            return value

        if pd.isna(value) or str(value).strip() == "":
            return datetime.now()

        value_str = str(value).strip()

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y/%m/%d %H:%M",
            "%Y-%m-%d",
            "%Y/%m/%d",
            "%Y%m%d %H:%M:%S",
            "%Y%m%d%H%M%S",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(value_str, fmt)
            except ValueError:
                continue

        # 默认返回当前时间
        return datetime.now()

    def get_load_stats(self) -> Dict[str, int]:
        """
        获取加载统计信息

        Returns:
            统计信息字典
        """
        return self._load_stats.copy()

    def get_records(self) -> List[CriticalValueEvent]:
        """
        获取已加载的记录

        Returns:
            CriticalValueEvent列表
        """
        return self._records.copy()
