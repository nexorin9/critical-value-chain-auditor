"""
审计引擎
危急值响应链审计系统（Critical-Value-Chain-Auditor）

实现审计功能：检测超时节点、检测未闭环链、计算各环节平均响应时间、生成审计结论
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from .config import STATE_CRITICAL_THRESHOLDS, STATE_DESCRIPTIONS, STATE_THRESHOLDS, State
from .logger import get_logger
from .state_machine import CriticalValueChain, CriticalValueStateMachine, TransitionEvent

# 获取模块logger
logger = get_logger(__name__)


@dataclass
class TimeoutInfo:
    """超时信息"""
    chain_id: str
    patient_name: str
    source_state: str
    target_state: str
    duration_minutes: float
    threshold_minutes: float
    critical_threshold_minutes: float
    overtime_minutes: float
    is_timeout: bool
    is_critical: bool


@dataclass
class AuditConclusion:
    """审计结论"""
    chain_id: str
    patient_name: str
    is_closed: bool
    is_timeout: bool
    is_critical_timeout: bool
    timeout_count: int
    critical_timeout_count: int
    total_duration_minutes: Optional[float]
    conclusion: str
    details: Dict[str, Any]


@dataclass
class AuditResult:
    """审计结果"""
    total_chains: int
    closed_chains: int
    unclosed_chains: int
    timeout_chains: int
    critical_timeout_chains: int
    timeout_details: List[TimeoutInfo]
    unclosed_chain_ids: List[str]
    conclusions: List[AuditConclusion]


class Auditor:
    """危急值响应链审计引擎"""

    def __init__(self):
        """初始化审计引擎"""
        logger.debug("初始化审计引擎")
        self.state_machine = CriticalValueStateMachine()

    def check_timeouts(self, chain: CriticalValueChain) -> List[TimeoutInfo]:
        """
        检测状态链中的超时节点

        Args:
            chain: 状态链

        Returns:
            List[TimeoutInfo]: 超时信息列表
        """
        timeout_infos = []

        # 检查每个状态转换是否超时
        # 每个事件本身代表一个转换: source_state -> target_state
        for event in chain.events:
            src_state = event.source_state
            dst_state = event.target_state

            # 计算转换时长
            duration = self.state_machine.get_chain_duration_minutes(chain, src_state, dst_state)
            if duration is None:
                continue

            # 获取阈值
            threshold = STATE_THRESHOLDS.get((src_state, dst_state), float('inf'))
            critical_threshold = STATE_CRITICAL_THRESHOLDS.get((src_state, dst_state), float('inf'))

            is_timeout = duration > threshold
            is_critical = duration > critical_threshold
            overtime_minutes = max(0, duration - threshold) if is_timeout else 0

            if is_timeout or is_critical:
                timeout_info = TimeoutInfo(
                    chain_id=chain.chain_id,
                    patient_name=chain.patient_name,
                    source_state=src_state.value,
                    target_state=dst_state.value,
                    duration_minutes=round(duration, 2),
                    threshold_minutes=threshold,
                    critical_threshold_minutes=critical_threshold,
                    overtime_minutes=round(overtime_minutes, 2),
                    is_timeout=is_timeout,
                    is_critical=is_critical,
                )
                timeout_infos.append(timeout_info)

        return timeout_infos

    def find_unclosed_chains(self, chains: List[CriticalValueChain]) -> List[str]:
        """
        找出未闭环的链

        Args:
            chains: 状态链列表

        Returns:
            List[str]: 未闭环链的ID列表
        """
        return [chain.chain_id for chain in chains if chain.is_unclosed()]

    def calculate_avg_response_times(self, chains: List[CriticalValueChain]) -> Dict[str, float]:
        """
        计算各环节平均响应时间

        Args:
            chains: 状态链列表

        Returns:
            Dict[str, float]: 各环节平均响应时间（分钟）
        """
        # 定义需要统计的转换环节
        transitions = [
            (State.LIS_SENT, State.NURSE_CONFIRMED, "lis_to_nurse"),
            (State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED, "nurse_to_doctor_notify"),
            (State.NURSE_CONFIRMED, State.DOCTOR_HANDLED, "nurse_to_doctor_handle"),
            (State.DOCTOR_NOTIFIED, State.DOCTOR_HANDLED, "doctor_notify_to_handle"),
            (State.DOCTOR_HANDLED, State.CLOSED, "handle_to_close"),
        ]

        # 收集每个环节的时长
        transition_durations: Dict[str, List[float]] = {t[2]: [] for t in transitions}

        for chain in chains:
            for src_state, dst_state, key in transitions:
                duration = self.state_machine.get_chain_duration_minutes(chain, src_state, dst_state)
                if duration is not None:
                    transition_durations[key].append(duration)

        # 计算平均值
        avg_times = {}
        for key, durations in transition_durations.items():
            if durations:
                avg_times[key] = round(sum(durations) / len(durations), 2)
            else:
                avg_times[key] = 0.0

        return avg_times

    def generate_audit_conclusion(self, chain: CriticalValueChain) -> AuditConclusion:
        """
        生成单条链的审计结论

        Args:
            chain: 状态链

        Returns:
            AuditConclusion: 审计结论
        """
        timeout_infos = self.check_timeouts(chain)

        is_timeout = any(t.is_timeout for t in timeout_infos)
        is_critical = any(t.is_critical for t in timeout_infos)
        timeout_count = sum(1 for t in timeout_infos if t.is_timeout)
        critical_count = sum(1 for t in timeout_infos if t.is_critical)

        total_duration = chain.elapsed_minutes

        # 生成结论文本
        conclusion_parts = []

        if chain.is_closed:
            conclusion_parts.append("已闭环")
        else:
            conclusion_parts.append("未闭环")
            conclusion_parts.append(f"当前状态: {STATE_DESCRIPTIONS.get(chain.current_state, chain.current_state.value)}")

        if critical_count > 0:
            conclusion_parts.append(f"严重超时{critical_count}次")
        elif timeout_count > 0:
            conclusion_parts.append(f"超时{timeout_count}次")

        if chain.is_closed and critical_count == 0 and timeout_count == 0:
            conclusion_parts.append("响应及时")

        conclusion_text = "，".join(conclusion_parts)

        # 详情信息
        details = {
            "chain_id": chain.chain_id,
            "patient_id": chain.patient_id,
            "patient_name": chain.patient_name,
            "current_state": chain.current_state.value,
            "state_description": STATE_DESCRIPTIONS.get(chain.current_state, ""),
            "is_closed": chain.is_closed,
            "close_reason": chain.close_reason,
            "event_count": chain.get_event_count(),
            "created_at": chain.created_at.strftime("%Y-%m-%d %H:%M:%S") if chain.created_at else None,
            "start_time": chain.start_time.strftime("%Y-%m-%d %H:%M:%S") if chain.start_time else None,
            "latest_event_time": chain.latest_event_time.strftime("%Y-%m-%d %H:%M:%S") if chain.latest_event_time else None,
            "closed_at": chain.closed_at.strftime("%Y-%m-%d %H:%M:%S") if chain.closed_at else None,
            "total_duration_minutes": round(total_duration, 2) if total_duration else None,
            "timeout_count": timeout_count,
            "critical_timeout_count": critical_count,
            "timeout_details": [
                {
                    "source_state": t.source_state,
                    "target_state": t.target_state,
                    "duration_minutes": t.duration_minutes,
                    "threshold_minutes": t.threshold_minutes,
                    "overtime_minutes": t.overtime_minutes,
                    "is_critical": t.is_critical,
                }
                for t in timeout_infos
            ],
        }

        return AuditConclusion(
            chain_id=chain.chain_id,
            patient_name=chain.patient_name,
            is_closed=chain.is_closed,
            is_timeout=is_timeout,
            is_critical_timeout=is_critical,
            timeout_count=timeout_count,
            critical_timeout_count=critical_count,
            total_duration_minutes=round(total_duration, 2) if total_duration else None,
            conclusion=conclusion_text,
            details=details,
        )

    def find_delayed_confirmations(self, chains: List[CriticalValueChain]) -> List[Dict[str, Any]]:
        """
        找出延迟确认事件（LIS推送到护士确认超时）

        Args:
            chains: 状态链列表

        Returns:
            List[Dict[str, Any]]: 延迟确认事件详情
        """
        delayed = []

        for chain in chains:
            duration = self.state_machine.get_chain_duration_minutes(
                chain, State.LIS_SENT, State.NURSE_CONFIRMED
            )
            if duration is None:
                continue

            threshold = STATE_THRESHOLDS.get((State.LIS_SENT, State.NURSE_CONFIRMED), float('inf'))
            critical_threshold = STATE_CRITICAL_THRESHOLDS.get((State.LIS_SENT, State.NURSE_CONFIRMED), float('inf'))

            if duration > threshold:
                delayed.append({
                    "chain_id": chain.chain_id,
                    "patient_name": chain.patient_name,
                    "patient_id": chain.patient_id,
                    "transition": "LIS推送 -> 护士确认",
                    "duration_minutes": round(duration, 2),
                    "threshold_minutes": threshold,
                    "critical_threshold_minutes": critical_threshold,
                    "overtime_minutes": round(duration - threshold, 2),
                    "is_critical": duration > critical_threshold,
                })

        return delayed

    def find_delayed_handlings(self, chains: List[CriticalValueChain]) -> List[Dict[str, Any]]:
        """
        找出延迟处理事件（护士确认到医生处理超时）

        Args:
            chains: 状态链列表

        Returns:
            List[Dict[str, Any]]: 延迟处理事件详情
        """
        delayed = []

        for chain in chains:
            # 检查护士确认到医生处理的转换
            duration = self.state_machine.get_chain_duration_minutes(
                chain, State.NURSE_CONFIRMED, State.DOCTOR_HANDLED
            )
            if duration is None:
                continue

            threshold = STATE_THRESHOLDS.get((State.NURSE_CONFIRMED, State.DOCTOR_HANDLED), float('inf'))
            critical_threshold = STATE_CRITICAL_THRESHOLDS.get((State.NURSE_CONFIRMED, State.DOCTOR_HANDLED), float('inf'))

            if duration > threshold:
                delayed.append({
                    "chain_id": chain.chain_id,
                    "patient_name": chain.patient_name,
                    "patient_id": chain.patient_id,
                    "transition": "护士确认 -> 医生处理",
                    "duration_minutes": round(duration, 2),
                    "threshold_minutes": threshold,
                    "critical_threshold_minutes": critical_threshold,
                    "overtime_minutes": round(duration - threshold, 2),
                    "is_critical": duration > critical_threshold,
                })

        return delayed

    def stats_by_department(self, chains: List[CriticalValueChain]) -> Dict[str, Any]:
        """
        按推送科室统计危急值响应情况

        Args:
            chains: 状态链列表

        Returns:
            Dict[str, Any]: 科室统计数据
        """
        dept_stats: Dict[str, Dict[str, Any]] = {}

        for chain in chains:
            # 获取推送科室
            cve = chain.critical_value_event
            if cve is None:
                continue

            department = cve.push_department if hasattr(cve, 'push_department') else "未知科室"

            if department not in dept_stats:
                dept_stats[department] = {
                    "department": department,
                    "total_count": 0,
                    "closed_count": 0,
                    "unclosed_count": 0,
                    "timeout_count": 0,
                    "critical_timeout_count": 0,
                    "total_duration_sum": 0.0,
                    "total_duration_count": 0,
                }

            stats = dept_stats[department]
            stats["total_count"] += 1

            if chain.is_closed:
                stats["closed_count"] += 1
            else:
                stats["unclosed_count"] += 1

            # 检查超时
            timeouts = self.check_timeouts(chain)
            timeout_count = sum(1 for t in timeouts if t.is_timeout)
            critical_count = sum(1 for t in timeouts if t.is_critical)

            if timeout_count > 0:
                stats["timeout_count"] += 1
            if critical_count > 0:
                stats["critical_timeout_count"] += 1

            # 累加时长
            if chain.elapsed_minutes is not None:
                stats["total_duration_sum"] += chain.elapsed_minutes
                stats["total_duration_count"] += 1

        # 计算比率
        for dept, stats in dept_stats.items():
            total = stats["total_count"]
            if total > 0:
                stats["closure_rate"] = round(stats["closed_count"] / total * 100, 2)
                stats["timeout_rate"] = round(stats["timeout_count"] / total * 100, 2)
                stats["critical_timeout_rate"] = round(stats["critical_timeout_count"] / total * 100, 2)
            else:
                stats["closure_rate"] = 0.0
                stats["timeout_rate"] = 0.0
                stats["critical_timeout_rate"] = 0.0

            if stats["total_duration_count"] > 0:
                stats["avg_duration_minutes"] = round(
                    stats["total_duration_sum"] / stats["total_duration_count"], 2
                )
            else:
                stats["avg_duration_minutes"] = 0.0

        return {
            "total_departments": len(dept_stats),
            "departments": list(dept_stats.values()),
        }

    def stats_by_time_period(self, chains: List[CriticalValueChain]) -> Dict[str, Any]:
        """
        按时段（白班/夜班/周末）统计超时分布

        Args:
            chains: 状态链列表

        Returns:
            Dict[str, Any]: 时段统计数据
        """
        def get_time_period(dt: datetime) -> str:
            """判断时段：白班(8-18点)、夜班(18-次日8点)、周末"""
            hour = dt.hour
            is_weekend = dt.weekday() >= 5  # 周六、周日

            if is_weekend:
                return "周末"
            elif 8 <= hour < 18:
                return "白班(8-18)"
            else:
                return "夜班(18-8)"

        period_stats: Dict[str, Dict[str, Any]] = {
            "白班(8-18)": {
                "period": "白班(8-18)",
                "total_count": 0,
                "timeout_count": 0,
                "critical_timeout_count": 0,
                "lis_to_nurse_durations": [],
                "nurse_to_doctor_durations": [],
            },
            "夜班(18-8)": {
                "period": "夜班(18-8)",
                "total_count": 0,
                "timeout_count": 0,
                "critical_timeout_count": 0,
                "lis_to_nurse_durations": [],
                "nurse_to_doctor_durations": [],
            },
            "周末": {
                "period": "周末",
                "total_count": 0,
                "timeout_count": 0,
                "critical_timeout_count": 0,
                "lis_to_nurse_durations": [],
                "nurse_to_doctor_durations": [],
            },
        }

        for chain in chains:
            # 获取起始时间确定时段
            start_time = chain.start_time
            if start_time is None:
                continue

            period = get_time_period(start_time)
            stats = period_stats[period]

            stats["total_count"] += 1

            # 检查超时
            timeouts = self.check_timeouts(chain)
            timeout_count = sum(1 for t in timeouts if t.is_timeout)
            critical_count = sum(1 for t in timeouts if t.is_critical)

            if timeout_count > 0:
                stats["timeout_count"] += 1
            if critical_count > 0:
                stats["critical_timeout_count"] += 1

            # 收集各环节时长
            lis_to_nurse = self.state_machine.get_chain_duration_minutes(
                chain, State.LIS_SENT, State.NURSE_CONFIRMED
            )
            if lis_to_nurse is not None:
                stats["lis_to_nurse_durations"].append(lis_to_nurse)

            nurse_to_doctor = self.state_machine.get_chain_duration_minutes(
                chain, State.NURSE_CONFIRMED, State.DOCTOR_HANDLED
            )
            if nurse_to_doctor is not None:
                stats["nurse_to_doctor_durations"].append(nurse_to_doctor)

        # 计算统计数据
        for period, stats in period_stats.items():
            total = stats["total_count"]
            if total > 0:
                stats["timeout_rate"] = round(stats["timeout_count"] / total * 100, 2)
                stats["critical_timeout_rate"] = round(stats["critical_timeout_count"] / total * 100, 2)
            else:
                stats["timeout_rate"] = 0.0
                stats["critical_timeout_rate"] = 0.0

            # LIS到护士平均时长
            durations = stats["lis_to_nurse_durations"]
            if durations:
                stats["avg_lis_to_nurse_minutes"] = round(sum(durations) / len(durations), 2)
                stats["max_lis_to_nurse_minutes"] = round(max(durations), 2)
                stats["min_lis_to_nurse_minutes"] = round(min(durations), 2)
            else:
                stats["avg_lis_to_nurse_minutes"] = 0.0
                stats["max_lis_to_nurse_minutes"] = 0.0
                stats["min_lis_to_nurse_minutes"] = 0.0

            # 护士到医生平均时长
            durations = stats["nurse_to_doctor_durations"]
            if durations:
                stats["avg_nurse_to_doctor_minutes"] = round(sum(durations) / len(durations), 2)
                stats["max_nurse_to_doctor_minutes"] = round(max(durations), 2)
                stats["min_nurse_to_doctor_minutes"] = round(min(durations), 2)
            else:
                stats["avg_nurse_to_doctor_minutes"] = 0.0
                stats["max_nurse_to_doctor_minutes"] = 0.0
                stats["min_nurse_to_doctor_minutes"] = 0.0

            # 移除原始时长列表以减小输出
            del stats["lis_to_nurse_durations"]
            del stats["nurse_to_doctor_durations"]

        return {
            "periods": list(period_stats.values()),
        }

    def stats_by_test_type(self, chains: List[CriticalValueChain]) -> Dict[str, Any]:
        """
        按检验项目类型统计危急值数量和处理情况

        Args:
            chains: 状态链列表

        Returns:
            Dict[str, Any]: 检验项目类型统计数据
        """
        test_type_stats: Dict[str, Dict[str, Any]] = {}

        for chain in chains:
            # 获取检验项目
            cve = chain.critical_value_event
            if cve is None:
                continue

            test_item = cve.test_item if hasattr(cve, 'test_item') else "未知项目"

            if test_item not in test_type_stats:
                test_type_stats[test_item] = {
                    "test_item": test_item,
                    "total_count": 0,
                    "closed_count": 0,
                    "unclosed_count": 0,
                    "timeout_count": 0,
                    "critical_timeout_count": 0,
                    "avg_duration_sum": 0.0,
                    "avg_duration_count": 0,
                }

            stats = test_type_stats[test_item]
            stats["total_count"] += 1

            if chain.is_closed:
                stats["closed_count"] += 1
            else:
                stats["unclosed_count"] += 1

            # 检查超时
            timeouts = self.check_timeouts(chain)
            timeout_count = sum(1 for t in timeouts if t.is_timeout)
            critical_count = sum(1 for t in timeouts if t.is_critical)

            if timeout_count > 0:
                stats["timeout_count"] += 1
            if critical_count > 0:
                stats["critical_timeout_count"] += 1

            # 累加时长
            if chain.elapsed_minutes is not None:
                stats["avg_duration_sum"] += chain.elapsed_minutes
                stats["avg_duration_count"] += 1

        # 计算比率和平均值
        for item, stats in test_type_stats.items():
            total = stats["total_count"]
            if total > 0:
                stats["closure_rate"] = round(stats["closed_count"] / total * 100, 2)
                stats["timeout_rate"] = round(stats["timeout_count"] / total * 100, 2)
                stats["critical_timeout_rate"] = round(stats["critical_timeout_count"] / total * 100, 2)
            else:
                stats["closure_rate"] = 0.0
                stats["timeout_rate"] = 0.0
                stats["critical_timeout_rate"] = 0.0

            if stats["avg_duration_count"] > 0:
                stats["avg_duration_minutes"] = round(
                    stats["avg_duration_sum"] / stats["avg_duration_count"], 2
                )
            else:
                stats["avg_duration_minutes"] = 0.0

        # 按总数排序
        sorted_stats = sorted(
            test_type_stats.values(),
            key=lambda x: x["total_count"],
            reverse=True
        )

        return {
            "total_test_types": len(test_type_stats),
            "test_types": sorted_stats,
        }

    def stats_by_doctor(self, chains: List[CriticalValueChain]) -> Dict[str, Any]:
        """
        按处理医生统计处理时长分布

        Args:
            chains: 状态链列表

        Returns:
            Dict[str, Any]: 处理医生统计数据
        """
        doctor_stats: Dict[str, Dict[str, Any]] = {}

        for chain in chains:
            # 从最后一个医生处理事件获取处理医生信息
            handler_id = None
            handler_name = None
            handling_duration = None

            for event in chain.events:
                if event.event_type == TransitionEvent.DOCTOR_HANDLE:
                    if event.extra_data:
                        handler_id = event.extra_data.get("handler_id")
                        handler_name = event.extra_data.get("handler_name")

            # 计算处理时长（从护士确认到医生处理）
            handling_duration = self.state_machine.get_chain_duration_minutes(
                chain, State.NURSE_CONFIRMED, State.DOCTOR_HANDLED
            )

            if handler_id is None:
                handler_id = "未知医生"
            if handler_name is None:
                handler_name = "未知医生"

            doctor_key = f"{handler_id}_{handler_name}"

            if doctor_key not in doctor_stats:
                doctor_stats[doctor_key] = {
                    "doctor_id": handler_id,
                    "doctor_name": handler_name,
                    "total_handled": 0,
                    "timeout_count": 0,
                    "critical_timeout_count": 0,
                    "durations": [],
                }

            stats = doctor_stats[doctor_key]
            stats["total_handled"] += 1

            # 检查是否超时
            timeouts = self.check_timeouts(chain)
            for t in timeouts:
                if t.source_state == State.NURSE_CONFIRMED.value and t.target_state == State.DOCTOR_HANDLED.value:
                    if t.is_timeout:
                        stats["timeout_count"] += 1
                    if t.is_critical:
                        stats["critical_timeout_count"] += 1

            if handling_duration is not None:
                stats["durations"].append(handling_duration)

        # 计算统计数据
        for key, stats in doctor_stats.items():
            total = stats["total_handled"]
            if total > 0:
                stats["timeout_rate"] = round(stats["timeout_count"] / total * 100, 2)
                stats["critical_timeout_rate"] = round(stats["critical_timeout_count"] / total * 100, 2)
            else:
                stats["timeout_rate"] = 0.0
                stats["critical_timeout_rate"] = 0.0

            durations = stats["durations"]
            if durations:
                stats["avg_duration_minutes"] = round(sum(durations) / len(durations), 2)
                stats["max_duration_minutes"] = round(max(durations), 2)
                stats["min_duration_minutes"] = round(min(durations), 2)
                stats["median_duration_minutes"] = round(sorted(durations)[len(durations) // 2], 2)
            else:
                stats["avg_duration_minutes"] = 0.0
                stats["max_duration_minutes"] = 0.0
                stats["min_duration_minutes"] = 0.0
                stats["median_duration_minutes"] = 0.0

            del stats["durations"]

        # 按处理数量排序
        sorted_stats = sorted(
            doctor_stats.values(),
            key=lambda x: x["total_handled"],
            reverse=True
        )

        return {
            "total_doctors": len(doctor_stats),
            "doctors": sorted_stats,
        }

    def stats_summary(self, chains: List[CriticalValueChain]) -> Dict[str, Any]:
        """
        生成整体统计摘要

        Args:
            chains: 状态链列表

        Returns:
            Dict[str, Any]: 整体统计摘要
        """
        if not chains:
            return {
                "total_chains": 0,
                "closed_chains": 0,
                "unclosed_chains": 0,
                "closure_rate": 0.0,
                "timeout_chains": 0,
                "timeout_rate": 0.0,
                "critical_timeout_chains": 0,
                "critical_timeout_rate": 0.0,
                "avg_total_duration_minutes": 0.0,
                "avg_response_times": {},
            }

        total = len(chains)
        closed = sum(1 for c in chains if c.is_closed)
        unclosed = total - closed

        # 计算超时链
        timeout_chain_ids = set()
        critical_chain_ids = set()

        for chain in chains:
            timeouts = self.check_timeouts(chain)
            for t in timeouts:
                if t.is_timeout:
                    timeout_chain_ids.add(t.chain_id)
                if t.is_critical:
                    critical_chain_ids.add(t.chain_id)

        timeout_chains = len(timeout_chain_ids)
        critical_chains = len(critical_chain_ids)

        # 计算平均总时长
        total_durations = [c.elapsed_minutes for c in chains if c.elapsed_minutes is not None]
        avg_total_duration = sum(total_durations) / len(total_durations) if total_durations else 0.0

        # 计算各环节平均响应时间
        avg_response_times = self.calculate_avg_response_times(chains)

        return {
            "total_chains": total,
            "closed_chains": closed,
            "unclosed_chains": unclosed,
            "closure_rate": round(closed / total * 100, 2) if total > 0 else 0.0,
            "timeout_chains": timeout_chains,
            "timeout_rate": round(timeout_chains / total * 100, 2) if total > 0 else 0.0,
            "critical_timeout_chains": critical_chains,
            "critical_timeout_rate": round(critical_chains / total * 100, 2) if total > 0 else 0.0,
            "avg_total_duration_minutes": round(avg_total_duration, 2),
            "avg_response_times": avg_response_times,
        }

    def audit_chains(self, chains: List[CriticalValueChain]) -> AuditResult:
        """
        对所有状态链进行完整审计

        Args:
            chains: 状态链列表

        Returns:
            AuditResult: 审计结果
        """
        logger.info("开始审计 %d 条状态链", len(chains))

        all_timeouts: List[TimeoutInfo] = []
        all_conclusions: List[AuditConclusion] = []
        unclosed_ids: List[str] = []

        timeout_chain_ids = set()
        critical_chain_ids = set()

        for chain in chains:
            # 检查超时
            timeouts = self.check_timeouts(chain)
            all_timeouts.extend(timeouts)

            for t in timeouts:
                if t.is_timeout:
                    timeout_chain_ids.add(t.chain_id)
                if t.is_critical:
                    critical_chain_ids.add(t.chain_id)

            # 生成审计结论
            conclusion = self.generate_audit_conclusion(chain)
            all_conclusions.append(conclusion)

            # 记录未闭环链
            if chain.is_unclosed():
                unclosed_ids.append(chain.chain_id)

        result = AuditResult(
            total_chains=len(chains),
            closed_chains=sum(1 for c in chains if c.is_closed),
            unclosed_chains=len(unclosed_ids),
            timeout_chains=len(timeout_chain_ids),
            critical_timeout_chains=len(critical_chain_ids),
            timeout_details=all_timeouts,
            unclosed_chain_ids=unclosed_ids,
            conclusions=all_conclusions,
        )

        logger.info(
            "审计完成：总链数=%d, 闭环=%d, 未闭环=%d, 超时=%d, 严重超时=%d",
            result.total_chains,
            result.closed_chains,
            result.unclosed_chains,
            result.timeout_chains,
            result.critical_timeout_chains,
        )

        return result
