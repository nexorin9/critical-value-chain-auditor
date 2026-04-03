"""
数据验证工具模块
危急值响应链审计系统（Critical-Value-Chain-Auditor）

提供统一的输入数据验证函数，供加载器和其他模块使用。
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from .logger import get_logger

logger = get_logger(__name__)

# 支持的时间格式列表
DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y/%m/%d %H:%M",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y%m%d %H:%M:%S",
    "%Y%m%d%H%M%S",
]

# 患者ID最小/最大长度
PATIENT_ID_MIN_LEN = 1
PATIENT_ID_MAX_LEN = 50

# 姓名最小/最大长度
NAME_MIN_LEN = 1
NAME_MAX_LEN = 100


def validate_patient_id_format(patient_id: Any) -> Tuple[bool, str]:
    """
    验证患者ID格式（非空、长度合理）

    Args:
        patient_id: 待验证的患者ID

    Returns:
        (是否有效, 错误信息) 元组
    """
    if patient_id is None:
        return False, "患者ID不能为空"

    pid_str = str(patient_id).strip()

    if pid_str == "":
        return False, "患者ID不能为空字符串"

    if len(pid_str) < PATIENT_ID_MIN_LEN:
        return False, f"患者ID长度过短（最小{PATIENT_ID_MIN_LEN}字符）"

    if len(pid_str) > PATIENT_ID_MAX_LEN:
        return False, f"患者ID长度过长（最大{PATIENT_ID_MAX_LEN}字符）"

    return True, ""


def validate_timestamp(ts: Any, min_ts: Optional[datetime] = None) -> Tuple[bool, str]:
    """
    验证时间戳格式和合理性（不早于min_ts，不晚于当前时间）

    Args:
        ts: 待验证的时间戳（字符串或datetime对象）
        min_ts: 最小时间（不早于此时间，如入院时间），默认为None表示不限制

    Returns:
        (是否有效, 错误信息) 元组
    """
    if ts is None:
        return False, "时间戳不能为空"

    # 如果已是datetime对象
    if isinstance(ts, datetime):
        dt = ts
    else:
        # 尝试解析字符串时间
        ts_str = str(ts).strip()
        if ts_str == "":
            return False, "时间戳不能为空字符串"

        dt = None
        for fmt in DATETIME_FORMATS:
            try:
                dt = datetime.strptime(ts_str, fmt)
                break
            except ValueError:
                continue

        if dt is None:
            return False, f"时间戳格式无效: {ts}"

    # 检查是否不早于最小时间
    if min_ts is not None and dt < min_ts:
        return False, f"时间戳早于最小允许时间: {dt} < {min_ts}"

    # 检查是否不晚于当前时间（允许一定容差，比如1分钟）
    now = datetime.now()
    # 允许最多1分钟的容差（处理时钟略有偏差的情况）
    from datetime import timedelta

    max_allowed = now + timedelta(minutes=1)
    if dt > max_allowed:
        return False, f"时间戳晚于当前时间（不合理）: {dt} > {now}"

    return True, ""


def validate_numeric_range(
    value: Any, min_val: Optional[float] = None, max_val: Optional[float] = None
) -> Tuple[bool, str]:
    """
    验证数值是否在指定范围内

    Args:
        value: 待验证的数值
        min_val: 最小值（None表示不限制）
        max_val: 最大值（None表示不限制）

    Returns:
        (是否有效, 错误信息) 元组
    """
    if value is None:
        return False, "数值不能为空"

    try:
        val = float(value)
    except (ValueError, TypeError):
        return False, f"非有效数字: {value}"

    if min_val is not None and val < min_val:
        return False, f"数值低于最小值: {val} < {min_val}"

    if max_val is not None and val > max_val:
        return False, f"数值超过最大值: {val} > {max_val}"

    return True, ""


def validate_required_fields(
    record: Dict[str, Any], required_fields: List[str]
) -> Tuple[bool, List[str]]:
    """
    验证必填字段是否存在且非空

    Args:
        record: 记录字典
        required_fields: 必填字段列表

    Returns:
        (是否全部通过, 错误信息列表) 元组
    """
    errors = []

    for field in required_fields:
        value = record.get(field)
        if value is None:
            errors.append(f"缺少必填字段: {field}")
            continue

        val_str = str(value).strip()
        if val_str == "":
            errors.append(f"必填字段为空: {field}")

    return (len(errors) == 0, errors)


def validate_name_format(name: Any) -> Tuple[bool, str]:
    """
    验证姓名格式（长度合理、非空、不能全为数字或特殊字符）

    Args:
        name: 待验证的姓名

    Returns:
        (是否有效, 错误信息) 元组
    """
    if name is None:
        return False, "姓名不能为空"

    name_str = str(name).strip()

    if name_str == "":
        return False, "姓名不能为空字符串"

    if len(name_str) < NAME_MIN_LEN:
        return False, f"姓名长度过短（最小{NAME_MIN_LEN}字符）"

    if len(name_str) > NAME_MAX_LEN:
        return False, f"姓名长度过长（最大{NAME_MAX_LEN}字符）"

    # 检查是否只包含数字和特殊字符（中文姓名不应全为数字/特殊字符）
    # 只做宽松检查：允许中文、英文、日文等常见字符
    import re

    # 至少包含一个汉字或英文字母（避免纯数字/纯特殊字符ID）
    if not re.search(r"[\u4e00-\u9fa5a-zA-Z]", name_str):
        return False, "姓名必须包含至少一个汉字或英文字母"

    return True, ""


def validate_record_time_order(
    record_time: datetime,
    previous_time: Optional[datetime],
    field_name: str = "记录时间",
) -> Tuple[bool, str]:
    """
    验证记录时间顺序是否合理（不早于前一事件时间）

    Args:
        record_time: 当前记录时间
        previous_time: 前一事件时间（如LIS报告时间）
        field_name: 字段名称（用于错误信息）

    Returns:
        (是否有效, 错误信息) 元组
    """
    if previous_time is None:
        return True, ""

    if record_time < previous_time:
        return False, f"{field_name}早于前一事件时间: {record_time} < {previous_time}"

    return True, ""


def validate_confidence(confidence: Any) -> Tuple[bool, str]:
    """
    验证置信度是否在[0, 1]范围内

    Args:
        confidence: 待验证的置信度值

    Returns:
        (是否有效, 错误信息) 元组
    """
    if confidence is None:
        return False, "置信度不能为空"

    try:
        conf = float(confidence)
    except (ValueError, TypeError):
        return False, f"置信度非有效数字: {confidence}"

    if conf < 0.0 or conf > 1.0:
        return False, f"置信度超出[0, 1]范围: {conf}"

    return True, ""
