"""
护理确认数据加载器
危急值响应链审计系统（Critical-Value-Chain-Auditor）
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from ..config import NURSE_CONFIRMATION_MAPPING
from ..models import NurseConfirmation
from ..validators import (
    validate_patient_id_format,
    validate_required_fields,
    validate_timestamp,
)


class NurseLoader:
    """护理确认数据加载器，支持CSV/Excel格式"""

    # 必填字段
    REQUIRED_FIELDS = [
        "confirm_time",
        "linked_patient_id",
    ]

    def __init__(self):
        """初始化加载器"""
        self._field_mapping = NURSE_CONFIRMATION_MAPPING.copy()
        self._records: List[NurseConfirmation] = []
        self._load_stats = {
            "total_rows": 0,
            "valid_records": 0,
            "invalid_records": 0,
            "duplicates_removed": 0,
        }

    def load_csv(self, path: str) -> List[NurseConfirmation]:
        """
        从CSV文件加载护理确认记录

        Args:
            path: CSV文件路径

        Returns:
            List[NurseConfirmation]: 加载的护理确认记录列表
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        df = pd.read_csv(path, dtype=str)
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

    def load_excel(self, path: str, sheet_name: str = None) -> List[NurseConfirmation]:
        """
        从Excel文件加载护理确认记录

        Args:
            path: Excel文件路径
            sheet_name: 工作表名称，默认为第一个工作表

        Returns:
            List[NurseConfirmation]: 加载的护理确认记录列表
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

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        将源系统字段名映射为标准字段名

        Args:
            df: 原始DataFrame

        Returns:
            字段名标准化后的DataFrame
        """
        rename_dict = {}
        for col in df.columns:
            col_lower = col.lower().strip()
            if col_lower in self._field_mapping:
                standard_name = self._field_mapping[col_lower]
                rename_dict[col] = standard_name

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
            if "linked_patient_id" in row and str(row.get("linked_patient_id", "")).strip():
                ok, err = validate_patient_id_format(row["linked_patient_id"])
                if not ok:
                    row_errors.append(f"关联患者ID: {err}")

            # 检查时间格式（使用validators）
            if "confirm_time" in row and str(row.get("confirm_time", "")).strip():
                ok, err = validate_timestamp(row["confirm_time"])
                if not ok:
                    row_errors.append(f"确认时间: {err}")

            if row_errors:
                errors.append((idx, row_errors))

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
        基于确认时间和患者ID去重

        Args:
            df: 待去重的DataFrame

        Returns:
            去重后的DataFrame
        """
        initial_count = len(df)

        # 使用 linked_patient_id + confirm_time 组合去重
        if "linked_patient_id" in df.columns and "confirm_time" in df.columns:
            df = df.drop_duplicates(subset=["linked_patient_id", "confirm_time"], keep="first")
        elif "linked_patient_id" in df.columns:
            df = df.drop_duplicates(subset=["linked_patient_id"], keep="first")
        else:
            df = df.drop_duplicates(keep="first")

        self._load_stats["duplicates_removed"] = initial_count - len(df)
        return df

    def _to_model_list(self, df: pd.DataFrame) -> List[NurseConfirmation]:
        """
        将DataFrame转换为NurseConfirmation列表

        Args:
            df: 待转换的DataFrame

        Returns:
            NurseConfirmation列表
        """
        records = []

        for idx, row in df.iterrows():
            try:
                # 解析时间
                confirm_time = self._parse_datetime(row.get("confirm_time", ""))

                # 生成内部ID
                internal_id = f"NURSE_{idx + 1}"

                record = NurseConfirmation(
                    id=str(row.get("id", internal_id)).strip(),
                    confirm_time=confirm_time,
                    confirmer_id=str(row.get("confirmer_id", "")).strip(),
                    confirmer_name=str(row.get("confirmer_name", "")).strip(),
                    linked_patient_id=str(row.get("linked_patient_id", "")).strip(),
                    linked_lis_id=str(row.get("linked_lis_id", "")).strip(),
                    confirm_method=str(row.get("confirm_method", "")).strip(),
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

        return datetime.now()

    def get_load_stats(self) -> Dict[str, int]:
        """
        获取加载统计信息

        Returns:
            统计信息字典
        """
        return self._load_stats.copy()

    def get_records(self) -> List[NurseConfirmation]:
        """
        获取已加载的记录

        Returns:
            NurseConfirmation列表
        """
        return self._records.copy()
