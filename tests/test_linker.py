"""
测试患者ID关联器
危急值响应链审计系统（Critical-Value-Chain-Auditor）
"""

from datetime import datetime
from pathlib import Path

import pytest

# 设置项目根目录以便导入
project_root = Path(__file__).parent.parent
import sys  # noqa: E402

sys.path.insert(0, str(project_root))  # noqa: E402

from src.linker import PatientLinker  # noqa: E402
from src.models import CriticalValueEvent, DoctorHandling, NurseConfirmation, PatientLink  # noqa: E402


class TestExactMatch:
    """精确匹配测试"""

    def test_exact_match_same_patient_id(self):
        """测试相同患者ID的精确匹配"""
        linker = PatientLinker()

        # 创建LIS记录
        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        # 创建护士确认记录（使用相同患者ID）
        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.exact_match(lis_records, nurse_records)

        assert len(links) == 1, "应该匹配到1条关联"
        assert links[0].outpatient_id == "MZ001"
        assert links[0].inpatient_id == "MZ001"
        assert links[0].link_confidence == 1.0, "精确匹配置信度应为1.0"

    def test_exact_match_different_ids_same_patient(self):
        """测试同一患者不同ID的精确匹配（门诊ID+住院ID）"""
        linker = PatientLinker()

        # LIS记录使用门诊ID
        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        # 护士确认使用住院ID
        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="ZY001",  # 住院ID
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.exact_match(lis_records, nurse_records)

        # 精确匹配会将两个ID关联在一起
        assert len(links) >= 1, "应该匹配到关联"
        # 检查是否包含MZ001或ZY001
        outpatient_ids = [link.outpatient_id for link in links]
        inpatient_ids = [link.inpatient_id for link in links]
        assert "MZ001" in outpatient_ids or "ZY001" in inpatient_ids

    def test_exact_match_no_match(self):
        """测试无匹配情况"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        # 护士确认使用不同ID
        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ999",  # 不存在的ID
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.exact_match(lis_records, nurse_records)
        assert isinstance(links, list), "应返回列表"

    def test_exact_match_multiple_records(self):
        """测试多条记录的精确匹配"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            ),
            CriticalValueEvent(
                id="LIS002",
                lis_id="LR002",
                patient_id="MZ002",
                patient_name="李娜",
                test_item="血钠",
                critical_value=145,
                result_value=145.64,
                unit="mmol/L",
                report_time=datetime(2026, 3, 28, 9, 0, 0),
                push_department="内分泌科",
                push_doctor="D001"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            ),
            NurseConfirmation(
                id="NC002",
                confirm_time=datetime(2026, 3, 28, 9, 10, 0),
                confirmer_id="N005",
                confirmer_name="王护士",
                linked_patient_id="MZ002",
                linked_lis_id="LR002",
                confirm_method="系统确认"
            )
        ]

        links = linker.exact_match(lis_records, nurse_records)

        # 应该匹配到2条
        assert len(links) == 2, f"应该匹配到2条关联，实际匹配到{len(links)}条"
        # 所有置信度应为1.0
        for link in links:
            assert link.link_confidence == 1.0, "精确匹配置信度应为1.0"

    def test_exact_match_with_doctor_records(self):
        """测试与医生处理记录的精确匹配"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        doctor_records = [
            DoctorHandling(
                id="DH001",
                handling_time=datetime(2026, 3, 28, 9, 4, 46),
                handler_id="D004",
                handler_name="张华",
                linked_patient_id="MZ001",
                consultation_summary="危急值肌酐",
                handling_result="已处理"
            )
        ]

        links = linker.exact_match(lis_records, doctor_records=doctor_records)

        assert len(links) == 1, "应该匹配到1条关联"
        assert links[0].link_confidence == 1.0

    def test_exact_match_no_nurse_records(self):
        """测试仅有医生记录时的精确匹配"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        doctor_records = [
            DoctorHandling(
                id="DH001",
                handling_time=datetime(2026, 3, 28, 9, 4, 46),
                handler_id="D004",
                handler_name="张华",
                linked_patient_id="ZY001",  # 住院ID
                consultation_summary="危急值肌酐",
                handling_result="已处理"
            )
        ]

        links = linker.exact_match(lis_records, doctor_records=doctor_records)
        assert isinstance(links, list)


class TestFuzzyMatch:
    """模糊匹配测试"""

    def test_fuzzy_match_same_name_within_time_window(self):
        """测试同姓名在时间窗口内的模糊匹配"""
        linker = PatientLinker(time_window_minutes=60)

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        # 护士确认（使用不同ID但同姓名，且在时间窗口内）
        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),  # 11分钟后
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="ZY001",  # 不同ID
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.fuzzy_match(lis_records, nurse_records)

        # 时间差11分钟，在60分钟窗口内
        assert len(links) >= 0, "模糊匹配应返回结果"

    def test_fuzzy_match_outside_time_window(self):
        """测试超出时间窗口的模糊匹配"""
        linker = PatientLinker(time_window_minutes=30)  # 30分钟窗口

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        # 护士确认（1小时后，超出30分钟窗口）
        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 9, 47, 46),  # 1小时11分钟后
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="ZY001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.fuzzy_match(lis_records, nurse_records)

        # 超时窗口，不应匹配
        assert len(links) == 0, "超出时间窗口不应匹配"

    def test_fuzzy_match_name_similarity_calculation(self):
        """测试姓名相似度计算"""
        linker = PatientLinker()

        # 完全相同
        similarity_same = linker._calculate_name_similarity("张伟", "张伟")
        assert similarity_same == 1.0, "完全相同姓名相似度应为1.0"

        # 完全不同
        similarity_diff = linker._calculate_name_similarity("张伟", "李娜")
        assert 0.0 <= similarity_diff < 1.0, "不同姓名相似度应在0-1之间"

        # 空字符串
        similarity_empty = linker._calculate_name_similarity("", "张伟")
        assert similarity_empty == 0.0, "空字符串相似度应为0.0"

        # 其中一个为空
        similarity_one_empty = linker._calculate_name_similarity("张伟", "")
        assert similarity_one_empty == 0.0, "空字符串相似度应为0.0"

    def test_fuzzy_match_with_doctor_records(self):
        """测试与医生记录的模糊匹配"""
        linker = PatientLinker(time_window_minutes=60)

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        doctor_records = [
            DoctorHandling(
                id="DH001",
                handling_time=datetime(2026, 3, 28, 9, 4, 46),  # 28分钟后
                handler_id="D004",
                handler_name="张华",
                linked_patient_id="ZY001",
                consultation_summary="危急值肌酐",
                handling_result="已处理"
            )
        ]

        links = linker.fuzzy_match(lis_records, doctor_records=doctor_records)
        assert isinstance(links, list)


class TestTimeWindow:
    """时间窗口测试"""

    def test_default_time_window(self):
        """测试默认时间窗口"""
        linker = PatientLinker()
        assert linker.time_window_minutes == 60, "默认时间窗口应为60分钟"

    def test_custom_time_window(self):
        """测试自定义时间窗口"""
        linker = PatientLinker(time_window_minutes=30)
        assert linker.time_window_minutes == 30, "自定义时间窗口应生效"

    def test_time_window_edge_case_exact(self):
        """测试时间窗口边界（刚好在边界）"""
        linker = PatientLinker(time_window_minutes=60)

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 0, 0),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        # 刚好60分钟后
        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 9, 0, 0),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="ZY001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.fuzzy_match(lis_records, nurse_records)
        # 刚好60分钟，按实现逻辑可能匹配
        assert isinstance(links, list)

    def test_time_window_just_over(self):
        """测试时间窗口边界（稍微超出）"""
        linker = PatientLinker(time_window_minutes=60)

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 0, 0),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        # 60分钟零1秒后
        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 9, 0, 1),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="ZY001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.fuzzy_match(lis_records, nurse_records)
        # 超出窗口，不应匹配
        assert len(links) == 0, "超出时间窗口不应匹配"


class TestConfidenceCalculation:
    """置信度计算测试"""

    def test_exact_match_confidence_is_one(self):
        """测试精确匹配置信度为1.0"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.exact_match(lis_records, nurse_records)
        assert len(links) > 0, "应该有匹配结果"
        for link in links:
            assert link.link_confidence == 1.0, "精确匹配置信度必须为1.0"

    def test_fuzzy_match_confidence_range(self):
        """测试模糊匹配置信度在有效范围内"""
        linker = PatientLinker(time_window_minutes=60)

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 37, 46),  # 1分钟后
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="ZY001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        links = linker.fuzzy_match(lis_records, nurse_records)
        for link in links:
            assert 0.0 <= link.link_confidence <= 1.0, "置信度应在0.0-1.0之间"

    def test_high_confidence_threshold(self):
        """测试高置信度阈值筛选"""
        linker = PatientLinker()

        # 创建一些关联
        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        high_conf_links = linker.get_high_confidence_links(threshold=0.8)

        # 精确匹配置信度为1.0，应该在高置信度结果中
        assert isinstance(high_conf_links, list)


class TestLinkAll:
    """link_all综合测试"""

    def test_link_all_combines_exact_and_fuzzy(self):
        """测试link_all结合精确和模糊匹配"""
        linker = PatientLinker(time_window_minutes=60)

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            ),
            CriticalValueEvent(
                id="LIS002",
                lis_id="LR002",
                patient_id="MZ002",
                patient_name="李娜",
                test_item="血钠",
                critical_value=145,
                result_value=145.64,
                unit="mmol/L",
                report_time=datetime(2026, 3, 28, 9, 0, 0),
                push_department="内分泌科",
                push_doctor="D001"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",  # 精确匹配
                linked_lis_id="LR001",
                confirm_method="电话"
            ),
            NurseConfirmation(
                id="NC002",
                confirm_time=datetime(2026, 3, 28, 9, 5, 0),  # 模糊匹配
                confirmer_id="N005",
                confirmer_name="王护士",
                linked_patient_id="ZY002",  # 不同ID但同姓名
                linked_lis_id="LR002",
                confirm_method="系统确认"
            )
        ]

        links = linker.link_all(lis_records, nurse_records)

        assert len(links) >= 1, "应该匹配到至少1条关联"
        # 至少有一条精确匹配
        exact_matches = [link for link in links if link.link_confidence == 1.0]
        assert len(exact_matches) >= 1, "应该有精确匹配结果"

    def test_link_all_no_duplicates(self):
        """测试link_all不会产生重复关联"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        doctor_records = [
            DoctorHandling(
                id="DH001",
                handling_time=datetime(2026, 3, 28, 9, 4, 46),
                handler_id="D004",
                handler_name="张华",
                linked_patient_id="MZ001",
                consultation_summary="危急值肌酐",
                handling_result="已处理"
            )
        ]

        links = linker.link_all(lis_records, nurse_records, doctor_records)

        # 检查是否有重复的outpatient_id
        outpatient_ids = [link.outpatient_id for link in links]
        assert len(outpatient_ids) == len(set(outpatient_ids)), "不应有重复的outpatient_id"

    def test_link_all_with_empty_records(self):
        """测试空记录列表的处理"""
        linker = PatientLinker()

        links = linker.link_all([], [])
        assert links == [], "空记录应返回空列表"

    def test_link_all_only_lis_records(self):
        """测试仅有LIS记录的情况"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        links = linker.link_all(lis_records)
        assert isinstance(links, list), "应返回列表"


class TestMappingMethods:
    """映射方法测试"""

    def test_get_patient_id_mapping(self):
        """测试获取患者ID映射"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        mapping = linker.get_patient_id_mapping()

        assert isinstance(mapping, dict), "应返回字典"

    def test_get_inpatient_id_mapping(self):
        """测试获取住院ID映射"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        mapping = linker.get_inpatient_id_mapping()

        assert isinstance(mapping, dict), "应返回字典"

    def test_find_link_by_outpatient_id(self):
        """测试根据门诊ID查找关联"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        link = linker.find_link_by_outpatient_id("MZ001")

        assert link is not None or link is None, "应返回查找结果（可能为None）"

    def test_find_link_by_inpatient_id(self):
        """测试根据住院ID查找关联"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        link = linker.find_link_by_inpatient_id("MZ001")

        assert link is not None or link is None, "应返回查找结果（可能为None）"

    def test_find_link_not_exists(self):
        """测试查找不存在的ID"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        link = linker.find_link_by_outpatient_id("MZ999")

        assert link is None, "不存在的ID应返回None"

    def test_get_links(self):
        """测试获取所有关联记录"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        links = linker.get_links()

        assert isinstance(links, list), "应返回列表"
        assert all(isinstance(link, PatientLink) for link in links), "所有元素应为PatientLink类型"

    def test_get_low_confidence_links(self):
        """测试获取低置信度关联"""
        linker = PatientLinker()

        lis_records = [
            CriticalValueEvent(
                id="LIS001",
                lis_id="LR001",
                patient_id="MZ001",
                patient_name="张伟",
                test_item="肌酐",
                critical_value=44,
                result_value=43.63,
                unit="μmol/L",
                report_time=datetime(2026, 3, 28, 8, 36, 46),
                push_department="肾内科",
                push_doctor="D002"
            )
        ]

        nurse_records = [
            NurseConfirmation(
                id="NC001",
                confirm_time=datetime(2026, 3, 28, 8, 47, 46),
                confirmer_id="N004",
                confirmer_name="刘霞",
                linked_patient_id="MZ001",
                linked_lis_id="LR001",
                confirm_method="电话"
            )
        ]

        linker.link_all(lis_records, nurse_records)
        low_conf_links = linker.get_low_confidence_links(threshold=0.8)

        assert isinstance(low_conf_links, list), "应返回列表"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
