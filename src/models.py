"""
核心数据模型定义
危急值响应链审计系统（Critical-Value-Chain-Auditor）
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class CriticalValueEvent:
    """LIS危急值事件"""
    id: str  # 内部唯一ID
    lis_id: str  # LIS系统中的记录ID
    patient_id: str  # 患者ID
    patient_name: str  # 患者姓名
    test_item: str  # 检验项目
    critical_value: float  # 危急值
    result_value: float  # 结果值
    unit: str  # 单位
    report_time: datetime  # 报告时间
    push_department: str  # 推送科室
    push_doctor: str  # 推送医生（工号）


@dataclass
class NurseConfirmation:
    """护士确认记录"""
    id: str  # 内部唯一ID
    confirm_time: datetime  # 确认时间
    confirmer_id: str  # 确认人工号
    confirmer_name: str  # 确认人姓名
    linked_patient_id: str  # 关联患者ID
    linked_lis_id: str  # 关联LIS记录ID
    confirm_method: str  # 确认方式（如：电话、短信、系统确认）


@dataclass
class DoctorHandling:
    """医生处理记录"""
    id: str  # 内部唯一ID
    handling_time: datetime  # 处理时间
    handler_id: str  # 处理医生工号
    handler_name: str  # 处理医生姓名
    linked_patient_id: str  # 关联患者ID
    consultation_summary: str  # 会诊记录摘要
    handling_result: str  # 处理结果（如：已处理、会诊中、转科、死亡）


@dataclass
class PatientLink:
    """患者ID关联记录"""
    outpatient_id: str  # 门诊患者ID
    inpatient_id: str  # 住院患者ID
    patient_name: str  # 患者姓名
    link_confidence: float  # 关联置信度 (0.0-1.0)
