"""
测试危急值响应链状态机
Critical-Value-Chain-Auditor
"""

from datetime import datetime
from pathlib import Path

import pytest

# 设置项目根目录以便导入
project_root = Path(__file__).parent.parent
import sys  # noqa: E402

sys.path.insert(0, str(project_root))  # noqa: E402

from src.config import State  # noqa: E402
from src.models import DoctorHandling, NurseConfirmation  # noqa: E402
from src.state_machine import (  # noqa: E402
    CriticalValueChain,
    CriticalValueStateMachine,
    Event,
    TransitionEvent,
)


def create_chain(patient_id="P001", patient_name="测试患者"):
    """创建测试用状态链"""
    return CriticalValueChain(
        chain_id="C001",
        patient_id=patient_id,
        patient_name=patient_name,
        critical_value_event=None,
    )


def create_nurse_confirmation(
    record_id="NC001",
    confirm_time=None,
    confirmer_id="N001",
    confirmer_name="护士甲",
    linked_patient_id="P001",
    linked_lis_id="LIS001",
):
    """创建测试用护士确认记录"""
    if confirm_time is None:
        confirm_time = datetime.now()
    return NurseConfirmation(
        id=record_id,
        confirm_time=confirm_time,
        confirmer_id=confirmer_id,
        confirmer_name=confirmer_name,
        linked_patient_id=linked_patient_id,
        linked_lis_id=linked_lis_id,
        confirm_method="电话",
    )


def create_doctor_handling(
    record_id="DH001",
    handling_time=None,
    handler_id="D001",
    handler_name="医生甲",
    linked_patient_id="P001",
):
    """创建测试用医生处理记录"""
    if handling_time is None:
        handling_time = datetime.now()
    return DoctorHandling(
        id=record_id,
        handling_time=handling_time,
        handler_id=handler_id,
        handler_name=handler_name,
        linked_patient_id=linked_patient_id,
        consultation_summary="会诊摘要",
        handling_result="已处理",
    )


class TestStateMachineInit:
    """状态机初始化测试"""

    def test_state_machine_creation(self):
        """测试状态机创建"""
        sm = CriticalValueStateMachine()
        assert sm is not None

    def test_valid_transitions_defined(self):
        """测试有效转换映射已定义"""
        sm = CriticalValueStateMachine()
        assert State.NEW in sm.VALID_TRANSITIONS
        assert State.LIS_SENT in sm.VALID_TRANSITIONS
        assert State.NURSE_CONFIRMED in sm.VALID_TRANSITIONS
        assert State.DOCTOR_NOTIFIED in sm.VALID_TRANSITIONS
        assert State.DOCTOR_HANDLED in sm.VALID_TRANSITIONS
        assert State.CLOSED in sm.VALID_TRANSITIONS

    def test_closed_state_has_no_transitions(self):
        """测试终态CLOSED没有允许的转换"""
        sm = CriticalValueStateMachine()
        assert sm.VALID_TRANSITIONS[State.CLOSED] == []


class TestNormalStateTransitions:
    """正常状态转换测试"""

    def test_normal_chain_transition_new_to_lis_sent(self):
        """测试 NEW -> LIS_SENT 正常转换"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 初始状态应为 NEW
        assert chain.current_state == State.NEW
        assert chain.is_closed is False

        # 创建 LIS_PUSH 事件
        event = Event(
            event_type=TransitionEvent.LIS_PUSH,
            source_state=State.NEW,
            target_state=State.LIS_SENT,
            timestamp=datetime.now(),
            record_id="lis_001",
        )

        # 推进状态
        result = sm.advance(chain, event, datetime.now())
        assert result is True
        assert chain.current_state == State.LIS_SENT
        assert len(chain.events) == 1

    def test_normal_chain_transition_lis_sent_to_nurse_confirmed(self):
        """测试 LIS_SENT -> NURSE_CONFIRMED 正常转换"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 推进到 LIS_SENT
        event1 = Event(
            event_type=TransitionEvent.LIS_PUSH,
            source_state=State.NEW,
            target_state=State.LIS_SENT,
            timestamp=datetime.now(),
            record_id="lis_001",
        )
        sm.advance(chain, event1, datetime.now())

        # 护士确认
        nurse_confirm = create_nurse_confirmation()
        success, msg = sm.process_nurse_confirmation(chain, nurse_confirm)

        assert success is True
        assert chain.current_state == State.NURSE_CONFIRMED
        assert len(chain.events) == 2

    def test_normal_chain_full_transition_to_closed(self):
        """测试完整正常转换链 NEW -> LIS_SENT -> NURSE_CONFIRMED -> DOCTOR_HANDLED -> CLOSED"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # NEW -> LIS_SENT
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "lis_001")
        sm.advance(chain, event1, t1)
        assert chain.current_state == State.LIS_SENT

        # LIS_SENT -> NURSE_CONFIRMED
        t2 = datetime(2026, 4, 3, 8, 5, 0)
        nurse_confirm = create_nurse_confirmation(confirm_time=t2)
        sm.process_nurse_confirmation(chain, nurse_confirm)
        assert chain.current_state == State.NURSE_CONFIRMED

        # NURSE_CONFIRMED -> DOCTOR_HANDLED (直接处理，跳过 DOCTOR_NOTIFIED)
        t3 = datetime(2026, 4, 3, 8, 20, 0)
        doctor_handle = create_doctor_handling(handling_time=t3)
        sm.process_doctor_handled(chain, doctor_handle)
        assert chain.current_state == State.DOCTOR_HANDLED

        # DOCTOR_HANDLED -> CLOSED
        t4 = datetime(2026, 4, 3, 8, 30, 0)
        success, msg = sm.close_chain(chain, "正常闭环", t4)
        assert success is True
        assert chain.current_state == State.CLOSED
        assert chain.is_closed is True
        assert chain.close_reason == "正常闭环"

    def test_chain_through_doctor_notified_state(self):
        """测试经过 DOCTOR_NOTIFIED 状态的完整转换"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # NEW -> LIS_SENT
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "lis_001")
        sm.advance(chain, event1, t1)

        # LIS_SENT -> NURSE_CONFIRMED
        t2 = datetime(2026, 4, 3, 8, 5, 0)
        nurse_confirm = create_nurse_confirmation(confirm_time=t2)
        sm.process_nurse_confirmation(chain, nurse_confirm)

        # NURSE_CONFIRMED -> DOCTOR_NOTIFIED
        t3 = datetime(2026, 4, 3, 8, 10, 0)
        success, msg = sm.process_doctor_notified(chain, t3)
        assert success is True
        assert chain.current_state == State.DOCTOR_NOTIFIED

        # DOCTOR_NOTIFIED -> DOCTOR_HANDLED
        t4 = datetime(2026, 4, 3, 8, 25, 0)
        doctor_handle = create_doctor_handling(handling_time=t4)
        sm.process_doctor_handled(chain, doctor_handle)
        assert chain.current_state == State.DOCTOR_HANDLED


class TestInvalidTransitionRejection:
    """非法转换拒绝测试"""

    def test_cannot_transition_from_new_to_nurse_confirmed(self):
        """测试不能从 NEW 直接跳转到 NURSE_CONFIRMED"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 尝试非法转换
        can_trans = sm.can_transition(State.NEW, State.NURSE_CONFIRMED)
        assert can_trans is False

        # 实际尝试应该失败
        event = Event(
            event_type=TransitionEvent.NURSE_CONFIRM,
            source_state=State.NEW,
            target_state=State.NURSE_CONFIRMED,
            timestamp=datetime.now(),
            record_id="nc_001",
        )
        result = sm.advance(chain, event, datetime.now())
        assert result is False
        assert chain.current_state == State.NEW

    def test_cannot_transition_backward(self):
        """测试不能进行状态回退（向前转换）"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 推进到 LIS_SENT
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "lis_001")
        sm.advance(chain, event1, t1)
        assert chain.current_state == State.LIS_SENT

        # 尝试回退到 NEW - 应该失败（不是有效转换）
        can_trans = sm.can_transition(State.LIS_SENT, State.NEW)
        assert can_trans is False

    def test_cannot_transition_from_closed_state(self):
        """测试不能从 CLOSED 状态转换"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 先闭环
        chain.current_state = State.CLOSED
        chain.is_closed = True

        # 尝试任何转换都应该失败
        can_trans = sm.can_transition(State.CLOSED, State.NEW)
        assert can_trans is False

    def test_reject_invalid_state_sequence(self):
        """测试拒绝无效状态序列"""
        sm = CriticalValueStateMachine()

        # 正常流程应该成功
        events = [
            Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, datetime.now(), "e1"),
            Event(TransitionEvent.NURSE_CONFIRM, State.LIS_SENT, State.NURSE_CONFIRMED, datetime.now(), "e2"),
        ]
        is_valid = sm.validate_event_sequence(events)
        assert is_valid is True

        # 无效序列：NEW -> LIS_SENT -> DOCTOR_HANDLED (跳过 NURSE_CONFIRMED 和 DOCTOR_NOTIFIED)
        invalid_events = [
            Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, datetime.now(), "e1"),
            Event(TransitionEvent.DOCTOR_HANDLE, State.LIS_SENT, State.DOCTOR_HANDLED, datetime.now(), "e2"),
        ]
        is_valid = sm.validate_event_sequence(invalid_events)
        assert is_valid is False

    def test_reject_timestamp_reversal(self):
        """测试拒绝时间戳倒流"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 第一个事件
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "lis_001")
        sm.advance(chain, event1, t1)

        # 第二个事件时间早于第一个 - 应该失败
        t2 = datetime(2026, 4, 3, 7, 59, 0)  # 早于 t1
        nurse_confirm = create_nurse_confirmation(confirm_time=t2)
        success, msg = sm.process_nurse_confirmation(chain, nurse_confirm)

        assert success is False
        assert "早于" in msg or "时间" in msg


class TestRollback:
    """状态回退测试"""

    def test_rollback_removes_last_event(self):
        """测试回退移除最后一个事件"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # NEW -> LIS_SENT
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "lis_001")
        sm.advance(chain, event1, t1)
        assert chain.current_state == State.LIS_SENT
        assert len(chain.events) == 1

        # 回退：回退事件的目标状态是 LIS_SENT 之前的状态，即 NEW
        success = sm.rollback(chain, "测试回退", t1)
        assert success is True
        # 回退后 current_state 变为被回退事件的 source_state，即 NEW
        assert chain.current_state == State.NEW
        # 原事件 + 回退事件
        assert len(chain.events) == 2

    def test_cannot_rollback_closed_chain(self):
        """测试不能回退已闭环的链"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 先闭环
        chain.current_state = State.CLOSED
        chain.is_closed = True

        # 尝试回退应该失败
        success = sm.rollback(chain, "尝试回退")
        assert success is False

    def test_cannot_rollback_chain_with_no_events(self):
        """测试不能回退没有事件的链"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        assert len(chain.events) == 0
        success = sm.rollback(chain, "尝试回退")
        assert success is False


class TestUnclosedChain:
    """未闭环链测试"""

    def test_unclosed_chain_detection(self):
        """测试未闭环链识别"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 推进到 NURSE_CONFIRMED 但不闭环
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "lis_001")
        sm.advance(chain, event1, t1)

        t2 = datetime(2026, 4, 3, 8, 5, 0)
        nurse_confirm = create_nurse_confirmation(confirm_time=t2)
        sm.process_nurse_confirmation(chain, nurse_confirm)

        assert chain.current_state == State.NURSE_CONFIRMED
        assert chain.is_unclosed() is True
        assert chain.is_closed is False

    def test_chain_stops_at_doctor_handled_without_close(self):
        """测试链停在 DOCTOR_HANDLED 但未闭环"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # NEW -> LIS_SENT -> NURSE_CONFIRMED -> DOCTOR_HANDLED
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 8, 5, 0)
        sm.process_nurse_confirmation(chain, create_nurse_confirmation(confirm_time=t2))

        t3 = datetime(2026, 4, 3, 8, 20, 0)
        sm.process_doctor_handled(chain, create_doctor_handling(handling_time=t3))

        assert chain.current_state == State.DOCTOR_HANDLED
        assert chain.is_unclosed() is True
        assert chain.is_closed is False
        assert chain.close_reason is None

    def test_multiple_chains_mixed_status(self):
        """测试多条链混合状态（部分闭环，部分未闭环）"""
        sm = CriticalValueStateMachine()

        # 链1: 正常闭环
        chain1 = create_chain("P001", "患者一")
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain1, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 8, 5, 0)
        sm.process_nurse_confirmation(chain1, create_nurse_confirmation(confirm_time=t2))

        t3 = datetime(2026, 4, 3, 8, 20, 0)
        sm.process_doctor_handled(chain1, create_doctor_handling(handling_time=t3))

        t4 = datetime(2026, 4, 3, 8, 25, 0)
        sm.close_chain(chain1, "正常闭环", t4)

        # 链2: 未闭环
        chain2 = create_chain("P002", "患者二")
        t1 = datetime(2026, 4, 3, 9, 0, 0)
        sm.advance(chain2, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 9, 5, 0)
        sm.process_nurse_confirmation(chain2, create_nurse_confirmation(confirm_time=t2, linked_patient_id="P002"))

        # 链2 没有医生处理，停在 NURSE_CONFIRMED

        chains = [chain1, chain2]
        unclosed = [c for c in chains if c.is_unclosed()]
        closed = [c for c in chains if c.is_closed]

        assert len(unclosed) == 1
        assert len(closed) == 1
        assert unclosed[0].patient_id == "P002"
        assert closed[0].patient_id == "P001"


class TestTimeoutDetection:
    """超时检测测试"""

    def test_detect_normal_duration_within_threshold(self):
        """测试正常耗时在阈值内不超时"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # NEW -> LIS_SENT (耗时 3 分钟，阈值 5 分钟)
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1")
        sm.advance(chain, event1, t1)

        t2 = datetime(2026, 4, 3, 8, 3, 0)  # 3 分钟后
        nurse_confirm = create_nurse_confirmation(confirm_time=t2)
        sm.process_nurse_confirmation(chain, nurse_confirm)

        # 检查是否超时
        is_timeout = sm.is_transition_timeout(chain, State.LIS_SENT, State.NURSE_CONFIRMED)
        assert is_timeout is False

    def test_detect_timeout_when_exceeds_threshold(self):
        """测试超过阈值时检测到超时"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # NEW -> LIS_SENT
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        # LIS_SENT -> NURSE_CONFIRMED (耗时 20 分钟，超过 15 分钟阈值)
        t2 = datetime(2026, 4, 3, 8, 20, 0)  # 20 分钟后
        nurse_confirm = create_nurse_confirmation(confirm_time=t2)
        sm.process_nurse_confirmation(chain, nurse_confirm)

        is_timeout = sm.is_transition_timeout(chain, State.LIS_SENT, State.NURSE_CONFIRMED)
        assert is_timeout is True

    def test_get_chain_duration_info(self):
        """测试获取转换时长信息"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 8, 10, 0)  # 10 分钟后
        nurse_confirm = create_nurse_confirmation(confirm_time=t2)
        sm.process_nurse_confirmation(chain, nurse_confirm)

        info = sm.get_transition_duration_info(chain, State.LIS_SENT, State.NURSE_CONFIRMED)

        assert info["source_state"] == "lis_sent"
        assert info["target_state"] == "nurse_confirmed"
        assert info["duration_minutes"] == 10.0
        assert info["threshold_minutes"] == 15.0
        assert info["is_timeout"] is False
        assert info["is_critical_timeout"] is False

    def test_get_duration_returns_none_for_missing_transition(self):
        """测试不存在的转换返回 None"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 链还没有 LIS_SENT -> NURSE_CONFIRMED 转换
        duration = sm.get_chain_duration_minutes(chain, State.LIS_SENT, State.NURSE_CONFIRMED)
        assert duration is None

    def test_timeout_with_multiple_events(self):
        """测试多事件场景下的超时检测"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # NEW -> LIS_SENT
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        # LIS_SENT -> NURSE_CONFIRMED (正常，5分钟)
        t2 = datetime(2026, 4, 3, 8, 5, 0)
        sm.process_nurse_confirmation(chain, create_nurse_confirmation(confirm_time=t2))

        # NURSE_CONFIRMED -> DOCTOR_NOTIFIED (超时，15分钟，超过10分钟阈值)
        t3 = datetime(2026, 4, 3, 8, 20, 0)
        sm.process_doctor_notified(chain, t3)

        # 检查 NURSE_CONFIRMED -> DOCTOR_NOTIFIED 是否超时
        is_timeout = sm.is_transition_timeout(chain, State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED)
        assert is_timeout is True


class TestCriticalValueChainProperties:
    """CriticalValueChain 属性测试"""

    def test_chain_id_and_patient_info(self):
        """测试链 ID 和患者信息"""
        chain = create_chain("P001", "张三")
        assert chain.chain_id == "C001"
        assert chain.patient_id == "P001"
        assert chain.patient_name == "张三"

    def test_start_time_property(self):
        """测试起始时间属性"""
        chain = create_chain()
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        event1 = Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1")

        sm = CriticalValueStateMachine()
        sm.advance(chain, event1, t1)

        assert chain.start_time == t1

    def test_latest_event_time_property(self):
        """测试最近事件时间属性"""
        chain = create_chain()
        sm = CriticalValueStateMachine()

        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 8, 5, 0)
        sm.process_nurse_confirmation(chain, create_nurse_confirmation(confirm_time=t2))

        assert chain.latest_event_time == t2

    def test_elapsed_minutes_property(self):
        """测试已用时间属性"""
        chain = create_chain()
        sm = CriticalValueStateMachine()

        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 8, 10, 0)
        sm.process_nurse_confirmation(chain, create_nurse_confirmation(confirm_time=t2))

        # elapsed_minutes 基于 closed_at 或当前时间计算
        assert chain.elapsed_minutes is not None

    def test_event_count(self):
        """测试事件计数"""
        chain = create_chain()
        sm = CriticalValueStateMachine()

        assert chain.get_event_count() == 0

        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        assert chain.get_event_count() == 1

        t2 = datetime(2026, 4, 3, 8, 5, 0)
        sm.process_nurse_confirmation(chain, create_nurse_confirmation(confirm_time=t2))

        assert chain.get_event_count() == 2


class TestTransitionRule:
    """转换规则测试"""

    def test_get_transition_rule(self):
        """测试获取转换规则"""
        sm = CriticalValueStateMachine()

        rule = sm.get_transition_rule(State.LIS_SENT, State.NURSE_CONFIRMED)
        assert rule is not None
        assert rule.max_duration_minutes == 15.0

    def test_transition_rule_is_timeout(self):
        """测试转换规则的 is_timeout 方法"""
        sm = CriticalValueStateMachine()

        rule = sm.get_transition_rule(State.LIS_SENT, State.NURSE_CONFIRMED)
        assert rule.is_timeout(10.0) is False
        assert rule.is_timeout(15.0) is False  # 等于阈值不算超时
        assert rule.is_timeout(15.1) is True

    def test_transition_rule_is_critical_timeout(self):
        """测试转换规则的严重超时判断"""
        sm = CriticalValueStateMachine()

        rule = sm.get_transition_rule(State.LIS_SENT, State.NURSE_CONFIRMED)
        # 严重超时阈值是 30 分钟
        assert rule.is_critical_timeout(20.0, 30.0) is False
        assert rule.is_critical_timeout(30.0, 30.0) is False
        assert rule.is_critical_timeout(30.1, 30.0) is True


class TestEventValidation:
    """事件验证测试"""

    def test_validate_event_sequence_empty(self):
        """测试空事件序列验证"""
        sm = CriticalValueStateMachine()
        assert sm.validate_event_sequence([]) is True

    def test_validate_event_sequence_valid(self):
        """测试有效事件序列验证"""
        sm = CriticalValueStateMachine()

        t1 = datetime(2026, 4, 3, 8, 0, 0)
        t2 = datetime(2026, 4, 3, 8, 5, 0)
        t3 = datetime(2026, 4, 3, 8, 10, 0)

        events = [
            Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"),
            Event(TransitionEvent.NURSE_CONFIRM, State.LIS_SENT, State.NURSE_CONFIRMED, t2, "e2"),
            Event(TransitionEvent.DOCTOR_NOTIFY, State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED, t3, "e3"),
        ]

        assert sm.validate_event_sequence(events) is True

    def test_validate_event_sequence_invalid_first_event(self):
        """测试无效首事件验证"""
        sm = CriticalValueStateMachine()

        events = [
            Event(TransitionEvent.NURSE_CONFIRM, State.LIS_SENT, State.NURSE_CONFIRMED, datetime.now(), "e1"),
        ]

        assert sm.validate_event_sequence(events) is False


class TestChainSummary:
    """链摘要测试"""

    def test_get_chain_summary(self):
        """测试获取链摘要"""
        sm = CriticalValueStateMachine()
        chain = create_chain("P001", "张三")

        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        summary = sm.get_chain_summary(chain)

        assert summary["chain_id"] == "C001"
        assert summary["patient_id"] == "P001"
        assert summary["patient_name"] == "张三"
        assert summary["current_state"] == "lis_sent"
        assert summary["is_closed"] is False
        assert summary["event_count"] == 1


class TestProcessDoctorNotified:
    """医生通知处理测试"""

    def test_process_doctor_notified_success(self):
        """测试医生通知成功"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 推进到 NURSE_CONFIRMED
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 8, 5, 0)
        sm.process_nurse_confirmation(chain, create_nurse_confirmation(confirm_time=t2))

        # 医生通知
        t3 = datetime(2026, 4, 3, 8, 10, 0)
        success, msg = sm.process_doctor_notified(chain, t3, notifier_id="D001", notifier_name="医生甲")

        assert success is True
        assert chain.current_state == State.DOCTOR_NOTIFIED

    def test_process_doctor_notified_wrong_state(self):
        """测试错误状态下的医生通知失败"""
        sm = CriticalValueStateMachine()
        chain = create_chain()

        # 还未到 NURSE_CONFIRMED 状态就尝试通知
        t1 = datetime(2026, 4, 3, 8, 0, 0)
        sm.advance(chain, Event(TransitionEvent.LIS_PUSH, State.NEW, State.LIS_SENT, t1, "e1"), t1)

        t2 = datetime(2026, 4, 3, 8, 5, 0)
        success, msg = sm.process_doctor_notified(chain, t2)

        assert success is False
        assert "不允许" in msg


class TestTimestampValidation:
    """时间戳验证测试"""

    def test_validate_timestamp_order_on_closed_chain(self):
        """测试闭环链的时间戳验证"""
        sm = CriticalValueStateMachine()
        chain = create_chain()
        chain.is_closed = True

        is_valid, msg = sm.validate_timestamp_order(chain, datetime.now())
        assert is_valid is False
        assert "闭环" in msg


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
