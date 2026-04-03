"""
JSON报告导出器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

支持将审计结果导出为JSON格式，供其他系统集成
实现加载历史报告用于对比
"""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..auditor import AuditConclusion, AuditResult, TimeoutInfo
from ..config import State
from ..state_machine import CriticalValueChain, TransitionEvent


class JSONExporter:
    """JSON报告导出器"""

    def __init__(self, indent: int = 2, ensure_ascii: bool = False):
        """
        初始化JSON导出器

        Args:
            indent: JSON缩进空格数（默认2）
            ensure_ascii: 是否使用ASCII编码（默认False，支持中文）
        """
        self.indent = indent
        self.ensure_ascii = ensure_ascii

    def _serialize_datetime(self, obj: Any) -> Any:
        """
        序列化datetime对象为字符串

        Args:
            obj: 任意对象

        Returns:
            序列化后的对象
        """
        if isinstance(obj, datetime):
            return obj.strftime("%Y-%m-%d %H:%M:%S")
        elif isinstance(obj, State):
            return obj.value
        elif isinstance(obj, TransitionEvent):
            return obj.value
        return obj

    def _convert_chain_to_dict(self, chain: CriticalValueChain) -> Dict[str, Any]:
        """
        将状态链转换为字典

        Args:
            chain: 状态链

        Returns:
            字典表示
        """
        # 转换危急值事件
        cve = chain.critical_value_event
        cve_dict = None
        if cve is not None:
            cve_dict = {
                "id": cve.id if hasattr(cve, 'id') else None,
                "lis_id": cve.lis_id if hasattr(cve, 'lis_id') else None,
                "patient_id": cve.patient_id if hasattr(cve, 'patient_id') else None,
                "patient_name": cve.patient_name if hasattr(cve, 'patient_name') else None,
                "test_item": cve.test_item if hasattr(cve, 'test_item') else None,
                "critical_value": cve.critical_value if hasattr(cve, 'critical_value') else None,
                "result_value": cve.result_value if hasattr(cve, 'result_value') else None,
                "unit": cve.unit if hasattr(cve, 'unit') else None,
                "report_time": self._serialize_datetime(cve.report_time) if hasattr(cve, 'report_time') and cve.report_time else None,
                "push_department": cve.push_department if hasattr(cve, 'push_department') else None,
                "push_doctor": cve.push_doctor if hasattr(cve, 'push_doctor') else None,
            }

        # 转换事件序列
        events_list = []
        for event in chain.events:
            event_dict = {
                "event_type": self._serialize_datetime(event.event_type),
                "source_state": self._serialize_datetime(event.source_state),
                "target_state": self._serialize_datetime(event.target_state),
                "timestamp": self._serialize_datetime(event.timestamp),
                "record_id": event.record_id,
                "extra_data": event.extra_data,
            }
            events_list.append(event_dict)

        return {
            "chain_id": chain.chain_id,
            "patient_id": chain.patient_id,
            "patient_name": chain.patient_name,
            "critical_value_event": cve_dict,
            "events": events_list,
            "current_state": self._serialize_datetime(chain.current_state),
            "created_at": self._serialize_datetime(chain.created_at),
            "is_closed": chain.is_closed,
            "close_reason": chain.close_reason,
            "closed_at": self._serialize_datetime(chain.closed_at) if chain.closed_at else None,
            "start_time": self._serialize_datetime(chain.start_time) if chain.start_time else None,
            "latest_event_time": self._serialize_datetime(chain.latest_event_time) if chain.latest_event_time else None,
            "elapsed_minutes": round(chain.elapsed_minutes, 2) if chain.elapsed_minutes else None,
            "event_count": chain.get_event_count(),
        }

    def _convert_timeout_info_to_dict(self, timeout_info: TimeoutInfo) -> Dict[str, Any]:
        """
        将超时信息转换为字典

        Args:
            timeout_info: 超时信息

        Returns:
            字典表示
        """
        return {
            "chain_id": timeout_info.chain_id,
            "patient_name": timeout_info.patient_name,
            "source_state": timeout_info.source_state,
            "target_state": timeout_info.target_state,
            "duration_minutes": timeout_info.duration_minutes,
            "threshold_minutes": timeout_info.threshold_minutes,
            "critical_threshold_minutes": timeout_info.critical_threshold_minutes,
            "overtime_minutes": timeout_info.overtime_minutes,
            "is_timeout": timeout_info.is_timeout,
            "is_critical": timeout_info.is_critical,
        }

    def _convert_audit_conclusion_to_dict(self, conclusion: AuditConclusion) -> Dict[str, Any]:
        """
        将审计结论转换为字典

        Args:
            conclusion: 审计结论

        Returns:
            字典表示
        """
        return {
            "chain_id": conclusion.chain_id,
            "patient_name": conclusion.patient_name,
            "is_closed": conclusion.is_closed,
            "is_timeout": conclusion.is_timeout,
            "is_critical_timeout": conclusion.is_critical_timeout,
            "timeout_count": conclusion.timeout_count,
            "critical_timeout_count": conclusion.critical_timeout_count,
            "total_duration_minutes": conclusion.total_duration_minutes,
            "conclusion": conclusion.conclusion,
            "details": conclusion.details,
        }

    def export_chains(self, chains: List[CriticalValueChain], filepath: str) -> bool:
        """
        导出链详情为JSON

        Args:
            chains: 状态链列表
            filepath: 输出文件路径

        Returns:
            bool: 是否导出成功
        """
        try:
            chains_data = {
                "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total_chains": len(chains),
                "chains": [self._convert_chain_to_dict(chain) for chain in chains],
            }

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(chains_data, f, indent=self.indent, ensure_ascii=self.ensure_ascii)

            return True
        except Exception as e:
            print(f"导出链详情失败: {e}")
            return False

    def export_stats(self, stats: Dict[str, Any], filepath: str) -> bool:
        """
        导出统计为JSON

        Args:
            stats: 统计数据字典
            filepath: 输出文件路径

        Returns:
            bool: 是否导出成功
        """
        try:
            # 添加导出时间戳
            stats_data = {
                "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "stats": stats,
            }

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(stats_data, f, indent=self.indent, ensure_ascii=self.ensure_ascii)

            return True
        except Exception as e:
            print(f"导出统计数据失败: {e}")
            return False

    def export_full_report(
        self,
        chains: List[CriticalValueChain],
        audit_result: AuditResult,
        department_stats: Optional[Dict[str, Any]] = None,
        time_period_stats: Optional[Dict[str, Any]] = None,
        test_type_stats: Optional[Dict[str, Any]] = None,
        doctor_stats: Optional[Dict[str, Any]] = None,
        filepath: str = "audit_report.json"
    ) -> bool:
        """
        导出完整报告为JSON

        Args:
            chains: 状态链列表
            audit_result: 审计结果
            department_stats: 科室统计（可选）
            time_period_stats: 时段统计（可选）
            test_type_stats: 检验项目类型统计（可选）
            doctor_stats: 医生统计（可选）
            filepath: 输出文件路径

        Returns:
            bool: 是否导出成功
        """
        try:
            # 构建完整报告结构
            report = {
                "report_info": {
                    "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "report_version": "1.0",
                    "system": "危急值响应链审计系统",
                },
                "summary": {
                    "total_chains": audit_result.total_chains,
                    "closed_chains": audit_result.closed_chains,
                    "unclosed_chains": audit_result.unclosed_chains,
                    "timeout_chains": audit_result.timeout_chains,
                    "critical_timeout_chains": audit_result.critical_timeout_chains,
                },
                "chains": [self._convert_chain_to_dict(chain) for chain in chains],
                "timeout_details": [
                    self._convert_timeout_info_to_dict(t) for t in audit_result.timeout_details
                ],
                "conclusions": [
                    self._convert_audit_conclusion_to_dict(c) for c in audit_result.conclusions
                ],
            }

            # 添加可选统计数据
            if department_stats:
                report["department_stats"] = department_stats

            if time_period_stats:
                report["time_period_stats"] = time_period_stats

            if test_type_stats:
                report["test_type_stats"] = test_type_stats

            if doctor_stats:
                report["doctor_stats"] = doctor_stats

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=self.indent, ensure_ascii=self.ensure_ascii)

            return True
        except Exception as e:
            print(f"导出完整报告失败: {e}")
            return False

    def load_previous_report(self, filepath: str) -> Optional[Dict[str, Any]]:
        """
        加载历史报告用于对比

        Args:
            filepath: 报告文件路径

        Returns:
            报告字典，如果加载失败则返回None
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                report = json.load(f)
            return report
        except FileNotFoundError:
            print(f"报告文件不存在: {filepath}")
            return None
        except json.JSONDecodeError as e:
            print(f"报告文件JSON格式错误: {e}")
            return None
        except Exception as e:
            print(f"加载报告失败: {e}")
            return None

    def compare_reports(
        self,
        current_report: Dict[str, Any],
        previous_report: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        对比两份报告，生成对比报告

        Args:
            current_report: 当前报告
            previous_report: 历史报告

        Returns:
            对比结果字典
        """
        def get_summary(report: Dict[str, Any]) -> Dict[str, Any]:
            return report.get("summary", {})

        def get_department_stats(report: Dict[str, Any]) -> Dict[str, Any]:
            return {d["department"]: d for d in report.get("department_stats", {}).get("departments", [])}

        current_summary = get_summary(current_report)
        previous_summary = get_summary(previous_report)

        comparison = {
            "comparison_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "current_report_time": current_report.get("report_info", {}).get("export_time"),
            "previous_report_time": previous_report.get("report_info", {}).get("export_time"),
            "total_chains_change": current_summary.get("total_chains", 0) - previous_summary.get("total_chains", 0),
            "closed_chains_change": current_summary.get("closed_chains", 0) - previous_summary.get("closed_chains", 0),
            "unclosed_chains_change": current_summary.get("unclosed_chains", 0) - previous_summary.get("unclosed_chains", 0),
            "timeout_chains_change": current_summary.get("timeout_chains", 0) - previous_summary.get("timeout_chains", 0),
            "critical_timeout_chains_change": current_summary.get("critical_timeout_chains", 0) - previous_summary.get("critical_timeout_chains", 0),
        }

        # 计算比率变化
        current_total = current_summary.get("total_chains", 0)
        previous_total = previous_summary.get("total_chains", 0)

        if current_total > 0:
            current_closure_rate = current_summary.get("closed_chains", 0) / current_total * 100
            current_timeout_rate = current_summary.get("timeout_chains", 0) / current_total * 100
        else:
            current_closure_rate = 0
            current_timeout_rate = 0

        if previous_total > 0:
            previous_closure_rate = previous_summary.get("closed_chains", 0) / previous_total * 100
            previous_timeout_rate = previous_summary.get("timeout_chains", 0) / previous_total * 100
        else:
            previous_closure_rate = 0
            previous_timeout_rate = 0

        comparison["closure_rate_change"] = round(current_closure_rate - previous_closure_rate, 2)
        comparison["timeout_rate_change"] = round(current_timeout_rate - previous_timeout_rate, 2)

        return comparison


def export_chains_to_json(
    chains: List[CriticalValueChain],
    filepath: str = "chains.json",
    indent: int = 2
) -> bool:
    """
    快捷函数：导出链详情为JSON

    Args:
        chains: 状态链列表
        filepath: 输出文件路径
        indent: JSON缩进

    Returns:
        bool: 是否导出成功
    """
    exporter = JSONExporter(indent=indent)
    return exporter.export_chains(chains, filepath)


def export_stats_to_json(
    stats: Dict[str, Any],
    filepath: str = "stats.json",
    indent: int = 2
) -> bool:
    """
    快捷函数：导出统计为JSON

    Args:
        stats: 统计数据
        filepath: 输出文件路径
        indent: JSON缩进

    Returns:
        bool: 是否导出成功
    """
    exporter = JSONExporter(indent=indent)
    return exporter.export_stats(stats, filepath)


def export_full_report_to_json(
    chains: List[CriticalValueChain],
    audit_result: AuditResult,
    filepath: str = "full_audit_report.json",
    indent: int = 2,
    **kwargs
) -> bool:
    """
    快捷函数：导出完整报告为JSON

    Args:
        chains: 状态链列表
        audit_result: 审计结果
        filepath: 输出文件路径
        indent: JSON缩进
        **kwargs: 其他统计数据（department_stats, time_period_stats等）

    Returns:
        bool: 是否导出成功
    """
    exporter = JSONExporter(indent=indent)
    return exporter.export_full_report(chains, audit_result, filepath=filepath, **kwargs)


def load_json_report(filepath: str) -> Optional[Dict[str, Any]]:
    """
    快捷函数：加载JSON报告

    Args:
        filepath: 报告文件路径

    Returns:
        报告字典，如果加载失败则返回None
    """
    exporter = JSONExporter()
    return exporter.load_previous_report(filepath)
