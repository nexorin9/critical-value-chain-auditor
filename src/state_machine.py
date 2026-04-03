"""
危急值响应链状态机
Critical-Value-Chain-Auditor
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .config import STATE_CRITICAL_THRESHOLDS, STATE_DESCRIPTIONS, STATE_THRESHOLDS, State
from .logger import get_logger
from .models import DoctorHandling, NurseConfirmation

# 获取模块logger
logger = get_logger(__name__)


class TransitionEvent(Enum):
    """状态转换事件类型"""
    LIS_PUSH = "lis_push"                      # LIS系统推送危急值
    NURSE_CONFIRM = "nurse_confirm"           # 护士确认
    DOCTOR_NOTIFY = "doctor_notify"           # 医生通知
    DOCTOR_HANDLE = "doctor_handle"           # 医生处理
    AUTO_CLOSE = "auto_close"                 # 自动闭环
    MANUAL_CLOSE = "manual_close"             # 手动闭环
    ROLLBACK = "rollback"                     # 状态回退


@dataclass
class Event:
    """状态转换事件"""
    event_type: TransitionEvent          # 事件类型
    source_state: State                   # 源状态
    target_state: State                   # 目标状态
    timestamp: datetime                   # 触发时间戳
    record_id: str                         # 关联记录ID
    extra_data: Optional[Dict[str, Any]] = None  # 附加数据

    def __repr__(self) -> str:
        return (
            f"Event(type={self.event_type.value}, "
            f"{self.source_state.value}->{self.target_state.value}, "
            f"at={self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}, "
            f"record={self.record_id})"
        )


@dataclass
class Transition:
    """状态转换规则"""
    source_state: State
    target_state: State
    max_duration_minutes: float           # 允许最大时间（分钟）
    event_type: TransitionEvent

    def is_timeout(self, elapsed_minutes: float) -> bool:
        """判断是否超时"""
        return elapsed_minutes > self.max_duration_minutes

    def is_critical_timeout(self, elapsed_minutes: float, critical_threshold: float) -> bool:
        """判断是否严重超时"""
        return elapsed_minutes > critical_threshold


@dataclass
class CriticalValueChain:
    """
    危急值响应链状态链
    串联危急值从产生到闭环的全过程
    """
    chain_id: str                         # 链唯一ID
    patient_id: str                        # 关联患者ID
    patient_name: str                      # 患者姓名
    critical_value_event: Any              # 原始危急值事件
    events: List[Event] = field(default_factory=list)   # 事件序列
    current_state: State = State.NEW       # 当前状态
    created_at: datetime = field(default_factory=datetime.now)  # 创建时间
    is_closed: bool = False                # 是否已闭环
    close_reason: Optional[str] = None     # 闭环原因
    closed_at: Optional[datetime] = None   # 闭环时间

    @property
    def start_time(self) -> Optional[datetime]:
        """获取链起始时间（第一个事件时间）"""
        if self.events:
            return self.events[0].timestamp
        return None

    @property
    def latest_event_time(self) -> Optional[datetime]:
        """获取最近事件时间"""
        if self.events:
            return self.events[-1].timestamp
        return None

    @property
    def elapsed_minutes(self) -> Optional[float]:
        """获取从起始到当前的时间间隔（分钟）"""
        if self.start_time is None:
            return None
        now = self.closed_at if self.closed_at else datetime.now()
        delta = now - self.start_time
        return delta.total_seconds() / 60.0

    def get_event_count(self) -> int:
        """获取事件数量"""
        return len(self.events)

    def is_unclosed(self) -> bool:
        """判断是否未闭环"""
        return not self.is_closed

    def __repr__(self) -> str:
        status = f"{self.current_state.value} (closed={self.is_closed})"
        return f"Chain({self.chain_id}, {self.patient_name}, {status}, events={len(self.events)})"


class CriticalValueStateMachine:
    """
    危急值响应链状态机
    管理状态转换、验证、推进和回退
    """

    # 有效状态转换映射：当前状态 -> 允许的目标状态
    VALID_TRANSITIONS: Dict[State, List[State]] = {
        State.NEW: [State.LIS_SENT],
        State.LIS_SENT: [State.NURSE_CONFIRMED],
        State.NURSE_CONFIRMED: [State.DOCTOR_NOTIFIED, State.DOCTOR_HANDLED],
        State.DOCTOR_NOTIFIED: [State.DOCTOR_HANDLED],
        State.DOCTOR_HANDLED: [State.CLOSED],
        State.CLOSED: [],  # 终态，不可转换
    }

    def __init__(self):
        """初始化状态机"""
        logger.debug("初始化危急值响应链状态机")
        self._build_transition_rules()
        logger.debug("状态转换规则已构建，共 %d 条规则", len(self._transition_rules))

    def _build_transition_rules(self) -> None:
        """构建状态转换规则表"""
        self._transition_rules: Dict[tuple, Transition] = {}

        for (src, dst), duration in STATE_THRESHOLDS.items():
            # 查找对应的事件类型
            event_type = self._infer_event_type(src, dst)
            rule = Transition(
                source_state=src,
                target_state=dst,
                max_duration_minutes=duration,
                event_type=event_type,
            )
            self._transition_rules[(src, dst)] = rule

    def _infer_event_type(self, src: State, dst: State) -> TransitionEvent:
        """根据状态转换推断事件类型"""
        if src == State.NEW and dst == State.LIS_SENT:
            return TransitionEvent.LIS_PUSH
        elif src == State.LIS_SENT and dst == State.NURSE_CONFIRMED:
            return TransitionEvent.NURSE_CONFIRM
        elif src == State.NURSE_CONFIRMED and dst == State.DOCTOR_NOTIFIED:
            return TransitionEvent.DOCTOR_NOTIFY
        elif src == State.NURSE_CONFIRMED and dst == State.DOCTOR_HANDLED:
            return TransitionEvent.DOCTOR_HANDLE
        elif src == State.DOCTOR_NOTIFIED and dst == State.DOCTOR_HANDLED:
            return TransitionEvent.DOCTOR_HANDLE
        elif src == State.DOCTOR_HANDLED and dst == State.CLOSED:
            return TransitionEvent.AUTO_CLOSE
        return TransitionEvent.ROLLBACK

    def can_transition(self, current_state: State, target_state: State) -> bool:
        """
        判断是否可以从当前状态转换到目标状态

        Args:
            current_state: 当前状态
            target_state: 目标状态

        Returns:
            bool: 是否可以转换
        """
        valid_targets = self.VALID_TRANSITIONS.get(current_state, [])
        return target_state in valid_targets

    def get_transition_rule(self, src: State, dst: State) -> Optional[Transition]:
        """
        获取状态转换规则

        Args:
            src: 源状态
            dst: 目标状态

        Returns:
            Transition 或 None
        """
        return self._transition_rules.get((src, dst))

    def validate_event_sequence(self, events: List[Event]) -> bool:
        """
        验证事件序列的合法性

        Args:
            events: 事件列表

        Returns:
            bool: 序列是否合法
        """
        if not events:
            return True

        # 检查第一个事件是否为起始事件
        if events[0].source_state != State.NEW:
            return False

        # 检查每个转换是否有效
        for i in range(len(events) - 1):
            current = events[i]
            next_event = events[i + 1]

            # 源状态应与前一事件的目标状态一致
            if current.target_state != next_event.source_state:
                return False

            # 检查转换是否有效
            if not self.can_transition(current.target_state, next_event.target_state):
                return False

        return True

    def advance(self, chain: CriticalValueChain, event: Event, timestamp: datetime) -> bool:
        """
        推进状态链到下一个状态

        Args:
            chain: 状态链
            event: 触发事件
            timestamp: 事件时间戳

        Returns:
            bool: 是否成功推进
        """
        # 验证当前状态可以转换到目标状态
        if not self.can_transition(chain.current_state, event.target_state):
            return False

        # 验证时间戳顺序（不允许时间倒流）
        if chain.latest_event_time and timestamp < chain.latest_event_time:
            return False

        # 更新链状态
        chain.events.append(event)
        chain.current_state = event.target_state

        # 如果到达终态，设置闭环标记
        if event.target_state == State.CLOSED:
            chain.is_closed = True
            chain.closed_at = timestamp
            chain.close_reason = event.extra_data.get("reason", "自动闭环") if event.extra_data else "自动闭环"

        return True

    def rollback(self, chain: CriticalValueChain, reason: str, timestamp: Optional[datetime] = None) -> bool:
        """
        回退状态链到上一个有效状态
        用于处理数据错误或撤销操作

        Args:
            chain: 状态链
            reason: 回退原因
            timestamp: 回退时间（可选）

        Returns:
            bool: 是否成功回退
        """
        if chain.is_closed:
            # 已闭环的链不允许回退
            return False

        if not chain.events:
            # 没有事件，无法回退
            return False

        # 记录回退事件
        last_event = chain.events[-1]
        rollback_event = Event(
            event_type=TransitionEvent.ROLLBACK,
            source_state=chain.current_state,
            target_state=last_event.source_state,
            timestamp=timestamp or datetime.now(),
            record_id=f"rollback_{last_event.record_id}",
            extra_data={"reason": reason, "rolled_back_event": last_event.record_id},
        )

        chain.events.append(rollback_event)
        chain.current_state = last_event.source_state

        return True

    def get_chain_duration_minutes(self, chain: CriticalValueChain, src: State, dst: State) -> Optional[float]:
        """
        计算两个状态之间的时间间隔

        Args:
            chain: 状态链
            src: 源状态
            dst: 目标状态

        Returns:
            时间间隔（分钟）或 None
        """
        src_time = None
        dst_time = None

        for event in chain.events:
            if event.source_state == src or event.target_state == src:
                if src_time is None:
                    src_time = event.timestamp
            if event.source_state == dst or event.target_state == dst:
                if dst_time is None:
                    dst_time = event.timestamp

        if src_time is None or dst_time is None:
            return None

        delta = dst_time - src_time
        return delta.total_seconds() / 60.0

    def is_transition_timeout(self, chain: CriticalValueChain, src: State, dst: State) -> bool:
        """
        判断状态转换是否超时

        Args:
            chain: 状态链
            src: 源状态
            dst: 目标状态

        Returns:
            bool: 是否超时
        """
        duration = self.get_chain_duration_minutes(chain, src, dst)
        if duration is None:
            return False

        rule = self.get_transition_rule(src, dst)
        if rule is None:
            return False

        return rule.is_timeout(duration)

    def get_chain_summary(self, chain: CriticalValueChain) -> Dict[str, Any]:
        """
        获取状态链摘要信息

        Args:
            chain: 状态链

        Returns:
            摘要信息字典
        """
        summary = {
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
            "elapsed_minutes": round(chain.elapsed_minutes, 2) if chain.elapsed_minutes else None,
        }
        return summary

    def validate_timestamp_order(self, chain: CriticalValueChain, new_timestamp: datetime) -> Tuple[bool, str]:
        """
        验证事件时间戳顺序是否合法

        Args:
            chain: 状态链
            new_timestamp: 新事件时间戳

        Returns:
            (是否合法, 错误消息)
        """
        if chain.is_closed:
            return False, "链已闭环，不允许添加新事件"

        if chain.latest_event_time is None:
            # 第一个事件，检查是否早于链创建时间
            if new_timestamp < chain.created_at:
                return False, f"事件时间 {new_timestamp} 早于链创建时间 {chain.created_at}"
        else:
            # 检查时间戳顺序
            if new_timestamp < chain.latest_event_time:
                return False, f"事件时间 {new_timestamp} 早于最近事件时间 {chain.latest_event_time}"

        return True, ""

    def process_nurse_confirmation(
        self,
        chain: CriticalValueChain,
        confirmation: NurseConfirmation,
        timestamp: Optional[datetime] = None
    ) -> Tuple[bool, str]:
        """
        处理护士确认事件

        Args:
            chain: 状态链
            confirmation: 护士确认记录
            timestamp: 事件时间戳（如果为None则使用confirmation中的时间）

        Returns:
            (是否成功, 错误消息)
        """
        # 使用确认记录中的时间或指定时间
        event_time = timestamp or confirmation.confirm_time

        # 验证时间戳顺序
        is_valid, error_msg = self.validate_timestamp_order(chain, event_time)
        if not is_valid:
            return False, error_msg

        # 验证当前状态是否允许护士确认
        if chain.current_state != State.LIS_SENT:
            return False, f"当前状态 {chain.current_state.value} 不允许护士确认（需要状态: {State.LIS_SENT.value}）"

        # 创建护士确认事件
        event = Event(
            event_type=TransitionEvent.NURSE_CONFIRM,
            source_state=State.LIS_SENT,
            target_state=State.NURSE_CONFIRMED,
            timestamp=event_time,
            record_id=confirmation.id,
            extra_data={
                "confirmer_id": confirmation.confirmer_id,
                "confirmer_name": confirmation.confirmer_name,
                "confirm_method": confirmation.confirm_method,
                "linked_lis_id": confirmation.linked_lis_id,
            }
        )

        # 推进状态
        if self.advance(chain, event, event_time):
            self._log_event(chain, event, "护士确认事件处理成功")
            return True, ""
        else:
            return False, "状态推进失败"

    def process_doctor_notified(
        self,
        chain: CriticalValueChain,
        notification_time: datetime,
        notifier_id: Optional[str] = None,
        notifier_name: Optional[str] = None,
        notification_id: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        处理医生通知事件

        Args:
            chain: 状态链
            notification_time: 通知时间
            notifier_id: 通知人ID（可选）
            notifier_name: 通知人姓名（可选）
            notification_id: 通知记录ID（可选）

        Returns:
            (是否成功, 错误消息)
        """
        # 验证时间戳顺序
        is_valid, error_msg = self.validate_timestamp_order(chain, notification_time)
        if not is_valid:
            return False, error_msg

        # 验证当前状态是否允许医生通知
        if chain.current_state != State.NURSE_CONFIRMED:
            return False, f"当前状态 {chain.current_state.value} 不允许医生通知（需要状态: {State.NURSE_CONFIRMED.value}）"

        # 创建医生通知事件
        event = Event(
            event_type=TransitionEvent.DOCTOR_NOTIFY,
            source_state=State.NURSE_CONFIRMED,
            target_state=State.DOCTOR_NOTIFIED,
            timestamp=notification_time,
            record_id=notification_id or f"notify_{notification_time.strftime('%Y%m%d%H%M%S')}",
            extra_data={
                "notifier_id": notifier_id,
                "notifier_name": notifier_name,
            }
        )

        # 推进状态
        if self.advance(chain, event, notification_time):
            self._log_event(chain, event, "医生通知事件处理成功")
            return True, ""
        else:
            return False, "状态推进失败"

    def process_doctor_handled(
        self,
        chain: CriticalValueChain,
        handling: DoctorHandling,
        timestamp: Optional[datetime] = None
    ) -> Tuple[bool, str]:
        """
        处理医生处理事件

        Args:
            chain: 状态链
            handling: 医生处理记录
            timestamp: 事件时间戳（如果为None则使用handling中的时间）

        Returns:
            (是否成功, 错误消息)
        """
        # 使用处理记录中的时间或指定时间
        event_time = timestamp or handling.handling_time

        # 验证时间戳顺序
        is_valid, error_msg = self.validate_timestamp_order(chain, event_time)
        if not is_valid:
            return False, error_msg

        # 验证当前状态是否允许医生处理
        # 医生处理可以从 NURSE_CONFIRMED 或 DOCTOR_NOTIFIED 状态直接跳转
        if chain.current_state not in [State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED]:
            return False, f"当前状态 {chain.current_state.value} 不允许医生处理（需要状态: {State.NURSE_CONFIRMED.value} 或 {State.DOCTOR_NOTIFIED.value}）"

        # 确定目标状态
        if chain.current_state == State.NURSE_CONFIRMED:
            target_state = State.DOCTOR_HANDLED
            source_state = State.NURSE_CONFIRMED
        else:  # DOCTOR_NOTIFIED
            target_state = State.DOCTOR_HANDLED
            source_state = State.DOCTOR_NOTIFIED

        # 创建医生处理事件
        event = Event(
            event_type=TransitionEvent.DOCTOR_HANDLE,
            source_state=source_state,
            target_state=target_state,
            timestamp=event_time,
            record_id=handling.id,
            extra_data={
                "handler_id": handling.handler_id,
                "handler_name": handling.handler_name,
                "consultation_summary": handling.consultation_summary,
                "handling_result": handling.handling_result,
            }
        )

        # 推进状态
        if self.advance(chain, event, event_time):
            self._log_event(chain, event, "医生处理事件处理成功")
            return True, ""
        else:
            return False, "状态推进失败"

    def close_chain(
        self,
        chain: CriticalValueChain,
        close_reason: str,
        timestamp: Optional[datetime] = None
    ) -> Tuple[bool, str]:
        """
        闭环状态链

        Args:
            chain: 状态链
            close_reason: 闭环原因
            timestamp: 闭环时间（如果为None则使用当前时间）

        Returns:
            (是否成功, 错误消息)
        """
        event_time = timestamp or datetime.now()

        # 验证时间戳顺序
        is_valid, error_msg = self.validate_timestamp_order(chain, event_time)
        if not is_valid:
            return False, error_msg

        # 验证当前状态是否允许闭环
        if chain.current_state != State.DOCTOR_HANDLED:
            return False, f"当前状态 {chain.current_state.value} 不允许闭环（需要状态: {State.DOCTOR_HANDLED.value}）"

        # 创建闭环事件
        event = Event(
            event_type=TransitionEvent.MANUAL_CLOSE,
            source_state=State.DOCTOR_HANDLED,
            target_state=State.CLOSED,
            timestamp=event_time,
            record_id=f"close_{event_time.strftime('%Y%m%d%H%M%S')}",
            extra_data={"reason": close_reason}
        )

        # 推进状态
        if self.advance(chain, event, event_time):
            chain.close_reason = close_reason
            chain.is_closed = True
            chain.closed_at = event_time
            self._log_event(chain, event, f"链闭环成功: {close_reason}")
            return True, ""
        else:
            return False, "状态推进失败"

    def _log_event(self, chain: CriticalValueChain, event: Event, message: str) -> None:
        """
        记录事件日志（内部方法）

        Args:
            chain: 状态链
            event: 事件
            message: 日志消息
        """
        logger.info(
            "Chain(%s, %s) %s: %s -> %s - %s",
            chain.chain_id,
            chain.patient_name,
            event.event_type.value,
            event.source_state.value,
            event.target_state.value,
            message,
        )

    def get_transition_duration_info(self, chain: CriticalValueChain, src: State, dst: State) -> Dict[str, Any]:
        """
        获取状态转换的时长信息

        Args:
            chain: 状态链
            src: 源状态
            dst: 目标状态

        Returns:
            时长信息字典
        """
        duration_minutes = self.get_chain_duration_minutes(chain, src, dst)
        threshold = STATE_THRESHOLDS.get((src, dst), float('inf'))
        critical_threshold = STATE_CRITICAL_THRESHOLDS.get((src, dst), float('inf'))

        info = {
            "source_state": src.value,
            "target_state": dst.value,
            "duration_minutes": round(duration_minutes, 2) if duration_minutes else None,
            "threshold_minutes": threshold,
            "critical_threshold_minutes": critical_threshold,
            "is_timeout": False,
            "is_critical_timeout": False,
        }

        if duration_minutes is not None:
            info["is_timeout"] = duration_minutes > threshold
            info["is_critical_timeout"] = duration_minutes > critical_threshold
            info["overtime_minutes"] = round(duration_minutes - threshold, 2) if duration_minutes > threshold else 0

        return info


# 全局状态机实例
_state_machine_instance: Optional[CriticalValueStateMachine] = None


def get_state_machine() -> CriticalValueStateMachine:
    """获取全局状态机实例"""
    global _state_machine_instance
    if _state_machine_instance is None:
        _state_machine_instance = CriticalValueStateMachine()
    return _state_machine_instance
