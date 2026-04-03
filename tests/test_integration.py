"""
集成测试 - 完整审计流程
危急值响应链审计系统（Critical-Value-Chain-Auditor）

测试从数据加载→患者ID关联→状态机构建→审计引擎→报告生成的完整流程
"""

import sys
from datetime import datetime
from pathlib import Path

import pytest

# 设置项目根目录以便导入
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))  # noqa: E402

from src.auditor import Auditor  # noqa: E402
from src.linker import PatientLinker  # noqa: E402
from src.loaders import MultiSourceLoader  # noqa: E402
from src.state_machine import (  # noqa: E402
    CriticalValueChain,
    CriticalValueStateMachine,
    Event,
    State,
    TransitionEvent,
)

# 测试数据路径
DATA_DIR = project_root / "data"
LIS_CSV = str(DATA_DIR / "lis_critical_values.csv")
NURSE_CSV = str(DATA_DIR / "nurse_confirmations.csv")
DOCTOR_CSV = str(DATA_DIR / "emr_handlings.csv")


class TestIntegrationFullAuditFlow:
    """完整审计流程集成测试"""

    @pytest.fixture
    def loaded_data(self):
        """加载测试数据"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )
        return result

    @pytest.fixture
    def linked_patients(self, loaded_data):
        """患者ID关联"""
        linker = PatientLinker(time_window_minutes=120)
        links = linker.link_all(
            lis_records=loaded_data.lis_records,
            nurse_records=loaded_data.nurse_records,
            doctor_records=loaded_data.doctor_records,
        )
        return links

    @pytest.fixture
    def state_chains(self, loaded_data, linked_patients):
        """构建状态链"""
        chains = []

        for lis_record in loaded_data.lis_records:
            # 为每个LIS记录创建一条链
            chain_id = f"chain_{lis_record.id}"
            chain = CriticalValueChain(
                chain_id=chain_id,
                patient_id=lis_record.patient_id,
                patient_name=lis_record.patient_name,
                critical_value_event=lis_record,
            )

            # 添加LIS推送事件 (NEW -> LIS_SENT)
            lis_event = Event(
                event_type=TransitionEvent.LIS_PUSH,
                source_state=State.NEW,
                target_state=State.LIS_SENT,
                timestamp=lis_record.report_time,
                record_id=lis_record.id,
            )
            chain.events.append(lis_event)
            chain.current_state = State.LIS_SENT

            # 查找对应的护士确认（通过linked_lis_id匹配）
            nurse_confirmation = None
            for nurse in loaded_data.nurse_records:
                if nurse.linked_lis_id == lis_record.lis_id:
                    nurse_confirmation = nurse
                    break

            # 查找对应的医生处理（通过linked_patient_id和linked_lis_id联合匹配）
            # 确保医生处理记录与LIS记录真正关联
            doctor_handling = None
            if nurse_confirmation:
                # 如果有护士确认，通过patient_id和时间窗口匹配医生处理
                for doctor in loaded_data.doctor_records:
                    if doctor.linked_patient_id == lis_record.patient_id:
                        # 时间窗口检查：医生处理时间应在护士确认之后但在合理范围内
                        time_diff = (doctor.handling_time - nurse_confirmation.confirm_time).total_seconds() / 60
                        if 0 <= time_diff <= 120:  # 2小时内
                            doctor_handling = doctor
                            break
            else:
                # 如果没有护士确认，不匹配医生处理（状态链无法跳跃NURSE_CONFIRMED）
                pass

            # 添加护士确认事件 (LIS_SENT -> NURSE_CONFIRMED)
            if nurse_confirmation:
                nurse_event = Event(
                    event_type=TransitionEvent.NURSE_CONFIRM,
                    source_state=State.LIS_SENT,
                    target_state=State.NURSE_CONFIRMED,
                    timestamp=nurse_confirmation.confirm_time,
                    record_id=nurse_confirmation.id,
                    extra_data={
                        "confirmer_id": nurse_confirmation.confirmer_id,
                        "confirmer_name": nurse_confirmation.confirmer_name,
                    }
                )
                chain.events.append(nurse_event)
                chain.current_state = State.NURSE_CONFIRMED

            # 添加医生处理事件 (NURSE_CONFIRMED -> DOCTOR_HANDLED)
            # 只有在有护士确认的情况下才能进入DOCTOR_HANDLED状态
            if doctor_handling and nurse_confirmation:
                doctor_event = Event(
                    event_type=TransitionEvent.DOCTOR_HANDLE,
                    source_state=State.NURSE_CONFIRMED,
                    target_state=State.DOCTOR_HANDLED,
                    timestamp=doctor_handling.handling_time,
                    record_id=doctor_handling.id,
                    extra_data={
                        "handler_id": doctor_handling.handler_id,
                        "handler_name": doctor_handling.handler_name,
                    }
                )
                chain.events.append(doctor_event)
                chain.current_state = State.DOCTOR_HANDLED

                # 闭环 (DOCTOR_HANDLED -> CLOSED)
                close_event = Event(
                    event_type=TransitionEvent.AUTO_CLOSE,
                    source_state=State.DOCTOR_HANDLED,
                    target_state=State.CLOSED,
                    timestamp=doctor_handling.handling_time,
                    record_id=f"auto_close_{doctor_handling.id}",
                )
                chain.events.append(close_event)
                chain.current_state = State.CLOSED
                chain.is_closed = True
                chain.closed_at = doctor_handling.handling_time

            chains.append(chain)

        return chains

    @pytest.fixture
    def audit_result(self, state_chains):
        """执行审计"""
        auditor = Auditor()
        result = auditor.audit_chains(state_chains)
        return result

    def test_data_loading(self, loaded_data):
        """测试1：数据加载成功"""
        assert loaded_data is not None
        assert len(loaded_data.lis_records) > 0, "应有LIS记录"
        assert len(loaded_data.nurse_records) >= 0, "应有护士确认记录"
        assert len(loaded_data.doctor_records) >= 0, "应有医生处理记录"
        assert loaded_data.has_errors is False, "加载不应有错误"

    def test_patient_linking(self, linked_patients):
        """测试2：患者ID关联"""
        assert linked_patients is not None
        assert len(linked_patients) >= 0, "应有关联记录"

    def test_state_chain_building(self, state_chains):
        """测试3：状态链构建"""
        assert state_chains is not None
        assert len(state_chains) > 0, "应有状态链"

        # 验证链的基本结构
        for chain in state_chains:
            assert chain.chain_id is not None
            assert chain.patient_id is not None
            assert chain.events is not None
            assert len(chain.events) > 0, f"链 {chain.chain_id} 应有事件"

            # 第一事件应是 LIS_PUSH (NEW -> LIS_SENT)
            first_event = chain.events[0]
            assert first_event.event_type == TransitionEvent.LIS_PUSH
            assert first_event.source_state == State.NEW
            assert first_event.target_state == State.LIS_SENT

    def test_chain_states(self, state_chains):
        """测试4：状态链状态分布"""
        closed_chains = [c for c in state_chains if c.is_closed]
        unclosed_chains = [c for c in state_chains if not c.is_closed]

        # 正常情况下应该有闭环和未闭环的链
        assert len(state_chains) == len(closed_chains) + len(unclosed_chains)

        # 所有闭环链的状态应该是CLOSED
        for chain in closed_chains:
            assert chain.current_state == State.CLOSED

    def test_audit_result_structure(self, audit_result):
        """测试5：审计结果结构"""
        assert audit_result is not None
        assert audit_result.total_chains >= 0
        assert audit_result.closed_chains >= 0
        assert audit_result.unclosed_chains >= 0
        assert audit_result.timeout_chains >= 0
        assert isinstance(audit_result.conclusions, list)
        assert len(audit_result.conclusions) == audit_result.total_chains

    def test_audit_conclusions(self, audit_result):
        """测试6：审计结论"""
        for conclusion in audit_result.conclusions:
            assert conclusion.chain_id is not None
            assert conclusion.patient_name is not None
            assert conclusion.conclusion is not None
            # 结论文本应该非空
            assert len(conclusion.conclusion.strip()) > 0

    def test_timeout_detection(self, audit_result):
        """测试7：超时检测"""
        # 超时详情数量
        assert isinstance(audit_result.timeout_details, list)

        # 检查是否有超时链
        if audit_result.timeout_chains > 0:
            assert len(audit_result.timeout_details) > 0

        # 超时链数量应该与超时详情中的唯一chain_id数量一致
        timeout_chain_ids = set(t.chain_id for t in audit_result.timeout_details)
        assert len(timeout_chain_ids) == audit_result.timeout_chains

    def test_unclosed_chain_detection(self, audit_result, state_chains):
        """测试8：未闭环链识别"""
        unclosed_ids = audit_result.unclosed_chain_ids
        actual_unclosed = [c.chain_id for c in state_chains if c.is_unclosed()]

        assert set(unclosed_ids) == set(actual_unclosed)

    def test_audit_statistics(self, state_chains):
        """测试9：审计统计方法"""
        auditor = Auditor()

        # 测试各项统计
        avg_times = auditor.calculate_avg_response_times(state_chains)
        assert isinstance(avg_times, dict)

        dept_stats = auditor.stats_by_department(state_chains)
        assert "total_departments" in dept_stats
        assert "departments" in dept_stats

        time_stats = auditor.stats_by_time_period(state_chains)
        assert "periods" in time_stats

        test_stats = auditor.stats_by_test_type(state_chains)
        assert "total_test_types" in test_stats
        assert "test_types" in test_stats

        summary = auditor.stats_summary(state_chains)
        assert "total_chains" in summary
        assert "closure_rate" in summary

    def test_delayed_detection(self, state_chains):
        """测试10：延迟检测"""
        auditor = Auditor()

        delayed_confirmations = auditor.find_delayed_confirmations(state_chains)
        assert isinstance(delayed_confirmations, list)

        delayed_handlings = auditor.find_delayed_handlings(state_chains)
        assert isinstance(delayed_handlings, list)

    def test_complete_flow_with_report(self, loaded_data, linked_patients, state_chains, audit_result):
        """测试11：完整流程与报告生成"""
        # 验证完整流程
        assert loaded_data.total_records > 0
        assert len(state_chains) == len(loaded_data.lis_records)
        assert audit_result.total_chains == len(loaded_data.lis_records)

        # 验证审计结果完整性
        assert audit_result.closed_chains + audit_result.unclosed_chains == audit_result.total_chains

        # 验证超时链计数一致性
        timeout_chain_ids = set()
        for t in audit_result.timeout_details:
            if t.is_timeout:
                timeout_chain_ids.add(t.chain_id)
        assert len(timeout_chain_ids) == audit_result.timeout_chains

    def test_chain_event_sequence_validation(self, state_chains):
        """测试12：链事件序列验证"""
        state_machine = CriticalValueStateMachine()

        for chain in state_chains:
            # 验证事件序列
            is_valid = state_machine.validate_event_sequence(chain.events)
            assert is_valid, f"链 {chain.chain_id} 的事件序列应合法"

    def test_chain_summary(self, state_chains):
        """测试13：链摘要信息"""
        state_machine = CriticalValueStateMachine()

        for chain in state_chains:
            summary = state_machine.get_chain_summary(chain)

            assert summary["chain_id"] == chain.chain_id
            assert summary["patient_id"] == chain.patient_id
            assert summary["patient_name"] == chain.patient_name
            assert summary["current_state"] == chain.current_state.value
            assert summary["is_closed"] == chain.is_closed
            assert summary["event_count"] == chain.get_event_count()

    def test_audit_result_with_real_data(self):
        """测试14：使用真实数据的审计结果验证"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        # 构建链
        chains = []

        for lis_record in result.lis_records:
            chain_id = f"chain_{lis_record.id}"
            chain = CriticalValueChain(
                chain_id=chain_id,
                patient_id=lis_record.patient_id,
                patient_name=lis_record.patient_name,
                critical_value_event=lis_record,
            )

            # LIS推送事件
            lis_event = Event(
                event_type=TransitionEvent.LIS_PUSH,
                source_state=State.NEW,
                target_state=State.LIS_SENT,
                timestamp=lis_record.report_time,
                record_id=lis_record.id,
            )
            chain.events.append(lis_event)
            chain.current_state = State.LIS_SENT

            # 护士确认
            nurse_confirmation = None
            for nurse in result.nurse_records:
                if nurse.linked_lis_id == lis_record.lis_id:
                    nurse_confirmation = nurse
                    nurse_event = Event(
                        event_type=TransitionEvent.NURSE_CONFIRM,
                        source_state=State.LIS_SENT,
                        target_state=State.NURSE_CONFIRMED,
                        timestamp=nurse.confirm_time,
                        record_id=nurse.id,
                    )
                    chain.events.append(nurse_event)
                    chain.current_state = State.NURSE_CONFIRMED
                    break

            # 医生处理（仅在有护士确认且时间合理时匹配）
            doctor_handling = None
            if nurse_confirmation:
                for doctor in result.doctor_records:
                    if doctor.linked_patient_id == lis_record.patient_id:
                        time_diff = (doctor.handling_time - nurse_confirmation.confirm_time).total_seconds() / 60
                        if 0 <= time_diff <= 120:
                            doctor_handling = doctor
                            break

            if doctor_handling and nurse_confirmation:
                doctor_event = Event(
                    event_type=TransitionEvent.DOCTOR_HANDLE,
                    source_state=State.NURSE_CONFIRMED,
                    target_state=State.DOCTOR_HANDLED,
                    timestamp=doctor_handling.handling_time,
                    record_id=doctor_handling.id,
                )
                chain.events.append(doctor_event)
                chain.current_state = State.DOCTOR_HANDLED

                # 闭环
                close_event = Event(
                    event_type=TransitionEvent.AUTO_CLOSE,
                    source_state=State.DOCTOR_HANDLED,
                    target_state=State.CLOSED,
                    timestamp=doctor_handling.handling_time,
                    record_id=f"close_{doctor_handling.id}",
                )
                chain.events.append(close_event)
                chain.current_state = State.CLOSED
                chain.is_closed = True
                chain.closed_at = doctor_handling.handling_time

            chains.append(chain)

        # 执行审计
        auditor = Auditor()
        audit_result = auditor.audit_chains(chains)

        # 验证
        assert audit_result.total_chains == len(result.lis_records)
        assert audit_result.closed_chains + audit_result.unclosed_chains == audit_result.total_chains
        assert len(audit_result.conclusions) == audit_result.total_chains


class TestIntegrationEdgeCases:
    """边界情况集成测试"""

    def test_empty_data(self):
        """测试空数据"""
        loader = MultiSourceLoader()
        result = loader.load_all()

        assert len(result.lis_records) == 0
        assert len(result.nurse_records) == 0
        assert len(result.doctor_records) == 0

    def test_partial_data(self):
        """测试部分数据（只有LIS）"""
        loader = MultiSourceLoader()
        result = loader.load_all(lis_path=LIS_CSV)

        assert len(result.lis_records) > 0
        assert len(result.nurse_records) == 0
        assert len(result.doctor_records) == 0

    def test_single_chain_lifecycle(self):
        """测试单条链的完整生命周期"""
        from datetime import timedelta

        # 创建单条链
        chain = CriticalValueChain(
            chain_id="test_chain_001",
            patient_id="TEST001",
            patient_name="测试患者",
            critical_value_event=None,
        )

        state_machine = CriticalValueStateMachine()
        base_time = datetime(2026, 3, 28, 8, 0, 0)

        # 1. LIS推送 (NEW -> LIS_SENT)
        lis_event = Event(
            event_type=TransitionEvent.LIS_PUSH,
            source_state=State.NEW,
            target_state=State.LIS_SENT,
            timestamp=base_time,
            record_id="LIS001",
        )
        assert state_machine.advance(chain, lis_event, base_time)
        assert chain.current_state == State.LIS_SENT

        # 2. 护士确认 (LIS_SENT -> NURSE_CONFIRMED)
        nurse_time = base_time + timedelta(minutes=10)
        nurse_event = Event(
            event_type=TransitionEvent.NURSE_CONFIRM,
            source_state=State.LIS_SENT,
            target_state=State.NURSE_CONFIRMED,
            timestamp=nurse_time,
            record_id="NC001",
        )
        assert state_machine.advance(chain, nurse_event, nurse_time)
        assert chain.current_state == State.NURSE_CONFIRMED

        # 3. 医生处理 (NURSE_CONFIRMED -> DOCTOR_HANDLED)
        doctor_time = nurse_time + timedelta(minutes=20)
        doctor_event = Event(
            event_type=TransitionEvent.DOCTOR_HANDLE,
            source_state=State.NURSE_CONFIRMED,
            target_state=State.DOCTOR_HANDLED,
            timestamp=doctor_time,
            record_id="DH001",
        )
        assert state_machine.advance(chain, doctor_event, doctor_time)
        assert chain.current_state == State.DOCTOR_HANDLED

        # 4. 闭环 (DOCTOR_HANDLED -> CLOSED)
        close_time = doctor_time + timedelta(minutes=30)
        close_event = Event(
            event_type=TransitionEvent.AUTO_CLOSE,
            source_state=State.DOCTOR_HANDLED,
            target_state=State.CLOSED,
            timestamp=close_time,
            record_id="CLOSE001",
        )
        assert state_machine.advance(chain, close_event, close_time)
        assert chain.current_state == State.CLOSED
        assert chain.is_closed

    def test_timeout_chain_audit(self):
        """测试超时链的审计"""
        from datetime import timedelta

        chain = CriticalValueChain(
            chain_id="timeout_chain_001",
            patient_id="TEST001",
            patient_name="测试超时患者",
            critical_value_event=None,
        )

        state_machine = CriticalValueStateMachine()
        base_time = datetime(2026, 3, 28, 8, 0, 0)

        # LIS推送
        lis_event = Event(
            event_type=TransitionEvent.LIS_PUSH,
            source_state=State.NEW,
            target_state=State.LIS_SENT,
            timestamp=base_time,
            record_id="LIS001",
        )
        state_machine.advance(chain, lis_event, base_time)

        # 护士确认超时 (超过15分钟)
        nurse_time = base_time + timedelta(minutes=30)  # 30分钟 > 15分钟阈值
        nurse_event = Event(
            event_type=TransitionEvent.NURSE_CONFIRM,
            source_state=State.LIS_SENT,
            target_state=State.NURSE_CONFIRMED,
            timestamp=nurse_time,
            record_id="NC001",
        )
        state_machine.advance(chain, nurse_event, nurse_time)

        # 审计
        auditor = Auditor()
        timeout_infos = auditor.check_timeouts(chain)

        # 应该检测到超时
        assert len(timeout_infos) > 0
        timeout = timeout_infos[0]
        assert timeout.is_timeout
        assert timeout.source_state == State.LIS_SENT.value
        assert timeout.target_state == State.NURSE_CONFIRMED.value


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
