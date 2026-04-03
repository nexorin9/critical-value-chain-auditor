"""
配置和字段映射定义
危急值响应链审计系统（Critical-Value-Chain-Auditor）
"""

from enum import Enum
from typing import Dict


class State(Enum):
    """危急值响应链状态枚举"""
    NEW = "new"                    # 新建（危急值产生）
    LIS_SENT = "lis_sent"          # LIS已推送
    NURSE_CONFIRMED = "nurse_confirmed"  # 护士已确认
    DOCTOR_NOTIFIED = "doctor_notified"  # 医生已通知
    DOCTOR_HANDLED = "doctor_handled"   # 医生已处理
    CLOSED = "closed"              # 已闭环


# 状态转换描述
STATE_DESCRIPTIONS: Dict[State, str] = {
    State.NEW: "新建",
    State.LIS_SENT: "LIS已推送",
    State.NURSE_CONFIRMED: "护士已确认",
    State.DOCTOR_NOTIFIED: "医生已通知",
    State.DOCTOR_HANDLED: "医生已处理",
    State.CLOSED: "已闭环",
}


# LIS危急值字段映射：源系统字段名 → 标准字段名
LIS_CRITICAL_VALUE_MAPPING: Dict[str, str] = {
    # LIS系统常见字段名映射
    "record_id": "lis_id",
    "lis_record_id": "lis_id",
    "patient_id": "patient_id",
    "patient_no": "patient_id",
    "patient_name": "patient_name",
    "name": "patient_name",
    "test_item": "test_item",
    "item_name": "test_item",
    "critical_value": "critical_value",
    "critical_val": "critical_value",
    "result_value": "result_value",
    "result": "result_value",
    "unit": "unit",
    "unit_name": "unit",
    "report_time": "report_time",
    "report_datetime": "report_time",
    "report_date": "report_time",
    "created_at": "report_time",
    "push_department": "push_department",
    "dept": "push_department",
    "department": "push_department",
    "push_doctor": "push_doctor",
    "doctor_id": "push_doctor",
    "doctor_no": "push_doctor",
    "doctor_code": "push_doctor",
}


# 护理确认系统字段映射
NURSE_CONFIRMATION_MAPPING: Dict[str, str] = {
    "confirmation_id": "id",
    "confirm_id": "id",
    "record_id": "id",
    "confirm_time": "confirm_time",
    "confirmation_time": "confirm_time",
    "confirmed_at": "confirm_time",
    "confirmer_id": "confirmer_id",
    "nurse_id": "confirmer_id",
    "nurse_no": "confirmer_id",
    "confirmer_name": "confirmer_name",
    "nurse_name": "confirmer_name",
    "name": "confirmer_name",
    "linked_patient_id": "linked_patient_id",
    "patient_id": "linked_patient_id",
    "patient_no": "linked_patient_id",
    "linked_lis_id": "linked_lis_id",
    "lis_id": "linked_lis_id",
    "lis_record_id": "linked_lis_id",
    "confirm_method": "confirm_method",
    "method": "confirm_method",
    "confirm_type": "confirm_method",
}


# EMR医生处理系统字段映射
DOCTOR_HANDLING_MAPPING: Dict[str, str] = {
    "handling_id": "id",
    "record_id": "id",
    "doctor_handling_id": "id",
    "handling_time": "handling_time",
    "handled_at": "handling_time",
    "handling_datetime": "handling_time",
    "handler_id": "handler_id",
    "doctor_id": "handler_id",
    "doctor_no": "handler_id",
    "doctor_code": "handler_id",
    "handler_name": "handler_name",
    "doctor_name": "handler_name",
    "linked_patient_id": "linked_patient_id",
    "patient_id": "linked_patient_id",
    "patient_no": "linked_patient_id",
    "consultation_summary": "consultation_summary",
    "summary": "consultation_summary",
    "consultation": "consultation_summary",
    "handling_result": "handling_result",
    "result": "handling_result",
    "outcome": "handling_result",
}


# 患者ID关联字段映射
PATIENT_LINK_MAPPING: Dict[str, str] = {
    "outpatient_id": "outpatient_id",
    "clinic_id": "outpatient_id",
    "op_id": "outpatient_id",
    "inpatient_id": "inpatient_id",
    "ip_id": "inpatient_id",
    "hospital_id": "inpatient_id",
    "patient_name": "patient_name",
    "name": "patient_name",
    "link_confidence": "link_confidence",
    "confidence": "link_confidence",
}


# 状态转换最大允许时间（分钟）
# key: (源状态, 目标状态)
STATE_THRESHOLDS: Dict[tuple, float] = {
    (State.NEW, State.LIS_SENT): 5.0,           # 危急值产生到LIS推送 ≤5min
    (State.LIS_SENT, State.NURSE_CONFIRMED): 15.0,  # LIS推送到护士确认 ≤15min
    (State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED): 10.0,  # 护士确认到医生通知 ≤10min
    (State.DOCTOR_NOTIFIED, State.DOCTOR_HANDLED): 30.0,  # 医生通知到处理 ≤30min
    (State.DOCTOR_HANDLED, State.CLOSED): 60.0,  # 医生处理到闭环 ≤60min
}


# 超时告警阈值（分钟），超过此值标记为严重超时
STATE_CRITICAL_THRESHOLDS: Dict[tuple, float] = {
    (State.NEW, State.LIS_SENT): 10.0,
    (State.LIS_SENT, State.NURSE_CONFIRMED): 30.0,
    (State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED): 20.0,
    (State.DOCTOR_NOTIFIED, State.DOCTOR_HANDLED): 60.0,
    (State.DOCTOR_HANDLED, State.CLOSED): 120.0,
}


# 确认方式枚举
CONFIRM_METHODS = [
    "电话",
    "短信",
    "系统确认",
    "现场确认",
    "呼叫器",
    "其他",
]


# 处理结果枚举
HANDLING_RESULTS = [
    "已处理",
    "会诊中",
    "转科",
    "死亡",
    "出院",
    "自动闭环",
    "其他",
]


def validate_config() -> bool:
    """
    验证配置完整性

    Returns:
        bool: 配置是否有效
    """
    errors = []

    # 验证状态阈值
    required_transitions = [
        (State.LIS_SENT, State.NURSE_CONFIRMED),
        (State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED),
        (State.DOCTOR_NOTIFIED, State.DOCTOR_HANDLED),
        (State.DOCTOR_HANDLED, State.CLOSED),
    ]

    for transition in required_transitions:
        if transition not in STATE_THRESHOLDS:
            errors.append(f"缺少状态转换阈值: {transition[0].value} -> {transition[1].value}")

    # 验证阈值合理性（后继状态转换时间应大于等于前驱）
    for (src, dst), threshold in STATE_THRESHOLDS.items():
        if threshold <= 0:
            errors.append(f"状态转换阈值必须为正数: {src.value} -> {dst.value}")

    # 验证字段映射完整性
    required_mappings = [
        ("LIS_CRITICAL_VALUE_MAPPING", LIS_CRITICAL_VALUE_MAPPING),
        ("NURSE_CONFIRMATION_MAPPING", NURSE_CONFIRMATION_MAPPING),
        ("DOCTOR_HANDLING_MAPPING", DOCTOR_HANDLING_MAPPING),
    ]

    for name, mapping in required_mappings:
        if not mapping:
            errors.append(f"字段映射为空: {name}")

    if errors:
        error_msg = "配置验证失败:\n" + "\n".join(f"  - {e}" for e in errors)
        raise ValueError(error_msg)

    return True


def get_field_mapping(data_source: str) -> Dict[str, str]:
    """
    获取指定数据源的字段映射

    Args:
        data_source: 数据源类型 ("lis", "nurse", "doctor", "patient_link")

    Returns:
        字段映射字典
    """
    mapping_dict = {
        "lis": LIS_CRITICAL_VALUE_MAPPING,
        "nurse": NURSE_CONFIRMATION_MAPPING,
        "doctor": DOCTOR_HANDLING_MAPPING,
        "patient_link": PATIENT_LINK_MAPPING,
    }

    if data_source not in mapping_dict:
        raise ValueError(f"未知的数据源: {data_source}")

    return mapping_dict[data_source]


def get_threshold(src_state: State, dst_state: State) -> float:
    """
    获取状态转换的时间阈值

    Args:
        src_state: 源状态
        dst_state: 目标状态

    Returns:
        时间阈值（分钟）
    """
    key = (src_state, dst_state)
    if key not in STATE_THRESHOLDS:
        return float('inf')  # 无限制
    return STATE_THRESHOLDS[key]


def get_critical_threshold(src_state: State, dst_state: State) -> float:
    """
    获取状态转换的严重超时阈值

    Args:
        src_state: 源状态
        dst_state: 目标状态

    Returns:
        严重超时阈值（分钟）
    """
    key = (src_state, dst_state)
    if key not in STATE_CRITICAL_THRESHOLDS:
        return float('inf')
    return STATE_CRITICAL_THRESHOLDS[key]
