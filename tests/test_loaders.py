"""
测试数据加载器
危急值响应链审计系统（Critical-Value-Chain-Auditor）
"""

import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

# 设置项目根目录以便导入
project_root = Path(__file__).parent.parent
import sys  # noqa: E402

sys.path.insert(0, str(project_root))  # noqa: E402

from src.loaders import DoctorLoader, LISLoader, MultiSourceLoader, NurseLoader  # noqa: E402
from src.models import CriticalValueEvent, DoctorHandling, NurseConfirmation  # noqa: E402

# 测试数据路径（使用项目自带的模拟数据）
DATA_DIR = project_root / "data"
LIS_CSV = str(DATA_DIR / "lis_critical_values.csv")
NURSE_CSV = str(DATA_DIR / "nurse_confirmations.csv")
DOCTOR_CSV = str(DATA_DIR / "emr_handlings.csv")


class TestLISLoader:
    """LIS危急值加载器测试"""

    def test_load_csv_success(self):
        """测试CSV加载成功"""
        loader = LISLoader()
        records = loader.load_csv(LIS_CSV)

        assert len(records) > 0, "应该加载到记录"
        assert all(isinstance(r, CriticalValueEvent) for r in records), "所有记录应为CriticalValueEvent类型"

    def test_load_csv_returns_list(self):
        """测试返回类型"""
        loader = LISLoader()
        records = loader.load_csv(LIS_CSV)

        assert isinstance(records, list), "应返回列表"
        assert len(records) > 0, "列表不应为空"

    def test_load_stats(self):
        """测试加载统计"""
        loader = LISLoader()
        loader.load_csv(LIS_CSV)
        stats = loader.get_load_stats()

        assert "total_rows" in stats
        assert "valid_records" in stats
        assert "invalid_records" in stats
        assert "duplicates_removed" in stats
        assert stats["total_rows"] > 0
        assert stats["valid_records"] > 0

    def test_field_mapping(self):
        """测试字段映射"""
        loader = LISLoader()
        records = loader.load_csv(LIS_CSV)

        # 检查关键字段是否正确映射
        first_record = records[0]
        assert first_record.patient_id != "", "patient_id应被正确映射"
        assert first_record.patient_name != "", "patient_name应被正确映射"
        assert first_record.test_item != "", "test_item应被正确映射"

    def test_load_csv_file_not_found(self):
        """测试文件不存在时的错误处理"""
        loader = LISLoader()
        with pytest.raises(FileNotFoundError):
            loader.load_csv("nonexistent_file.csv")

    def test_load_excel_method_exists(self):
        """测试Excel加载方法存在"""
        loader = LISLoader()
        assert hasattr(loader, "load_excel"), "应有load_excel方法"
        assert hasattr(loader, "load_json"), "应有load_json方法"

    def test_load_stats_reset_between_loads(self):
        """测试每次加载前统计会重置"""
        loader = LISLoader()
        loader.load_csv(LIS_CSV)
        first_stats = loader.get_load_stats()

        loader.load_csv(LIS_CSV)
        second_stats = loader.get_load_stats()

        assert first_stats["total_rows"] == second_stats["total_rows"]

    def test_records_have_valid_datetimes(self):
        """测试记录中的时间字段是有效的datetime对象"""
        loader = LISLoader()
        records = loader.load_csv(LIS_CSV)

        for record in records:
            assert isinstance(record.report_time, datetime), f"report_time应为datetime对象，实际为{type(record.report_time)}"

    def test_critical_value_and_result_are_numeric(self):
        """测试危急值和结果值是数值类型"""
        loader = LISLoader()
        records = loader.load_csv(LIS_CSV)

        for record in records:
            assert isinstance(record.critical_value, (int, float)), f"critical_value应为数值，实际为{type(record.critical_value)}"
            assert isinstance(record.result_value, (int, float)), f"result_value应为数值，实际为{type(record.result_value)}"


class TestNurseLoader:
    """护理确认数据加载器测试"""

    def test_load_csv_success(self):
        """测试CSV加载成功"""
        loader = NurseLoader()
        records = loader.load_csv(NURSE_CSV)

        assert len(records) > 0, "应该加载到记录"
        assert all(isinstance(r, NurseConfirmation) for r in records), "所有记录应为NurseConfirmation类型"

    def test_load_csv_returns_list(self):
        """测试返回类型"""
        loader = NurseLoader()
        records = loader.load_csv(NURSE_CSV)

        assert isinstance(records, list), "应返回列表"
        assert len(records) > 0, "列表不应为空"

    def test_load_stats(self):
        """测试加载统计"""
        loader = NurseLoader()
        loader.load_csv(NURSE_CSV)
        stats = loader.get_load_stats()

        assert "total_rows" in stats
        assert "valid_records" in stats
        assert "invalid_records" in stats
        assert "duplicates_removed" in stats

    def test_field_mapping(self):
        """测试字段映射"""
        loader = NurseLoader()
        records = loader.load_csv(NURSE_CSV)

        # 检查关键字段
        first_record = records[0]
        assert first_record.linked_patient_id != "", "linked_patient_id应被正确映射"
        assert first_record.confirmer_id != "", "confirmer_id应被正确映射"

    def test_load_csv_file_not_found(self):
        """测试文件不存在时的错误处理"""
        loader = NurseLoader()
        with pytest.raises(FileNotFoundError):
            loader.load_csv("nonexistent_file.csv")

    def test_load_excel_method_exists(self):
        """测试Excel加载方法存在"""
        loader = NurseLoader()
        assert hasattr(loader, "load_excel"), "应有load_excel方法"

    def test_records_have_valid_datetimes(self):
        """测试记录中的时间字段是有效的datetime对象"""
        loader = NurseLoader()
        records = loader.load_csv(NURSE_CSV)

        for record in records:
            assert isinstance(record.confirm_time, datetime), f"confirm_time应为datetime对象，实际为{type(record.confirm_time)}"

    def test_confirm_methods_are_valid(self):
        """测试确认方式字段"""
        loader = NurseLoader()
        records = loader.load_csv(NURSE_CSV)

        valid_methods = {"电话", "短信", "系统确认", "现场确认", "呼叫器", "其他", ""}
        for record in records:
            assert record.confirm_method in valid_methods, f"确认方式'{record.confirm_method}'不在允许列表中"


class TestDoctorLoader:
    """医生处理数据加载器测试"""

    def test_load_csv_success(self):
        """测试CSV加载成功"""
        loader = DoctorLoader()
        records = loader.load_csv(DOCTOR_CSV)

        assert len(records) > 0, "应该加载到记录"
        assert all(isinstance(r, DoctorHandling) for r in records), "所有记录应为DoctorHandling类型"

    def test_load_csv_returns_list(self):
        """测试返回类型"""
        loader = DoctorLoader()
        records = loader.load_csv(DOCTOR_CSV)

        assert isinstance(records, list), "应返回列表"
        assert len(records) > 0, "列表不应为空"

    def test_load_stats(self):
        """测试加载统计"""
        loader = DoctorLoader()
        loader.load_csv(DOCTOR_CSV)
        stats = loader.get_load_stats()

        assert "total_rows" in stats
        assert "valid_records" in stats
        assert "invalid_records" in stats
        assert "duplicates_removed" in stats

    def test_field_mapping(self):
        """测试字段映射"""
        loader = DoctorLoader()
        records = loader.load_csv(DOCTOR_CSV)

        # 检查关键字段
        first_record = records[0]
        assert first_record.linked_patient_id != "", "linked_patient_id应被正确映射"
        assert first_record.handler_id != "", "handler_id应被正确映射"

    def test_load_csv_file_not_found(self):
        """测试文件不存在时的错误处理"""
        loader = DoctorLoader()
        with pytest.raises(FileNotFoundError):
            loader.load_csv("nonexistent_file.csv")

    def test_load_excel_method_exists(self):
        """测试Excel加载方法存在"""
        loader = DoctorLoader()
        assert hasattr(loader, "load_excel"), "应有load_excel方法"

    def test_records_have_valid_datetimes(self):
        """测试记录中的时间字段是有效的datetime对象"""
        loader = DoctorLoader()
        records = loader.load_csv(DOCTOR_CSV)

        for record in records:
            assert isinstance(record.handling_time, datetime), f"handling_time应为datetime对象，实际为{type(record.handling_time)}"

    def test_handling_results_are_valid(self):
        """测试处理结果字段"""
        loader = DoctorLoader()
        records = loader.load_csv(DOCTOR_CSV)

        valid_results = {"已处理", "会诊中", "转科", "死亡", "出院", "自动闭环", "其他", ""}
        for record in records:
            assert record.handling_result in valid_results, f"处理结果'{record.handling_result}'不在允许列表中"


class TestMultiSourceLoader:
    """多数据源统一加载器测试"""

    def test_load_all_success(self):
        """测试加载所有数据源成功"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        assert len(result.lis_records) > 0, "LIS记录不应为空"
        assert len(result.nurse_records) > 0, "护理确认记录不应为空"
        assert len(result.doctor_records) > 0, "医生处理记录不应为空"

    def test_load_all_returns_correct_types(self):
        """测试返回类型正确"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        assert all(isinstance(r, CriticalValueEvent) for r in result.lis_records)
        assert all(isinstance(r, NurseConfirmation) for r in result.nurse_records)
        assert all(isinstance(r, DoctorHandling) for r in result.doctor_records)

    def test_load_stats_populated(self):
        """测试统计信息被正确填充"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        assert result.lis_stats.total_rows > 0
        assert result.nurse_stats.total_rows > 0
        assert result.doctor_stats.total_rows > 0

    def test_total_records_property(self):
        """测试总记录数属性"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        expected_total = len(result.lis_records) + len(result.nurse_records) + len(result.doctor_records)
        assert result.total_records == expected_total

    def test_has_errors_false_on_success(self):
        """测试成功加载时has_errors为False"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        assert result.has_errors is False

    def test_get_summary(self):
        """测试汇总信息"""
        loader = MultiSourceLoader()
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        summary = result.get_summary()
        assert "lis_records" in summary
        assert "nurse_records" in summary
        assert "doctor_records" in summary
        assert "total_records" in summary
        assert "lis_stats" in summary
        assert "errors" in summary

    def test_load_lis_only(self):
        """测试仅加载LIS数据"""
        loader = MultiSourceLoader()
        records = loader.load_lis_only(LIS_CSV)

        assert len(records) > 0
        assert all(isinstance(r, CriticalValueEvent) for r in records)

    def test_load_nurse_only(self):
        """测试仅加载护理确认数据"""
        loader = MultiSourceLoader()
        records = loader.load_nurse_only(NURSE_CSV)

        assert len(records) > 0
        assert all(isinstance(r, NurseConfirmation) for r in records)

    def test_load_doctor_only(self):
        """测试仅加载医生处理数据"""
        loader = MultiSourceLoader()
        records = loader.load_doctor_only(DOCTOR_CSV)

        assert len(records) > 0
        assert all(isinstance(r, DoctorHandling) for r in records)

    def test_load_with_missing_source(self):
        """测试部分数据源缺失时的处理"""
        loader = MultiSourceLoader()
        result = loader.load_all(lis_path=LIS_CSV)

        assert len(result.lis_records) > 0
        assert len(result.nurse_records) == 0
        assert len(result.doctor_records) == 0

    def test_concurrent_loading(self):
        """测试并发加载模式"""
        loader = MultiSourceLoader(concurrent=True)
        result = loader.load_all(
            lis_path=LIS_CSV,
            nurse_path=NURSE_CSV,
            doctor_path=DOCTOR_CSV
        )

        assert len(result.lis_records) > 0
        assert len(result.nurse_records) > 0
        assert len(result.doctor_records) > 0

    def test_get_last_result(self):
        """测试获取最后一次加载结果"""
        loader = MultiSourceLoader()
        loader.load_all(lis_path=LIS_CSV)

        last_result = loader.get_last_result()
        assert last_result is not None
        assert len(last_result.lis_records) > 0

    def test_get_last_stats(self):
        """测试获取最后一次统计信息"""
        loader = MultiSourceLoader()
        loader.load_all(lis_path=LIS_CSV)

        stats = loader.get_last_stats()
        assert stats is not None
        assert "lis_records" in stats

    def test_format_detection(self):
        """测试格式自动检测"""
        loader = MultiSourceLoader()

        # CSV格式
        assert loader._detect_format("test.csv") == "csv"
        # Excel格式
        assert loader._detect_format("test.xlsx") == "excel"
        assert loader._detect_format("test.xls") == "excel"
        # JSON格式
        assert loader._detect_format("test.json") == "json"
        # 默认CSV
        assert loader._detect_format("test.txt") == "csv"


class TestLoaderDeduplication:
    """加载器去重功能测试"""

    def test_lis_deduplication_by_lis_id(self):
        """测试LIS数据按lis_id去重"""
        # 创建临时CSV文件，包含重复lis_id
        data = """id,lis_id,patient_id,patient_name,test_item,test_code,critical_value,result_value,unit,report_time,push_department,push_doctor
LIS001,LR0001,MZ001,张伟,肌酐,Cr,44,43.63,μmol/L,2026-03-28 08:36:46,肾内科,D002
LIS002,LR0001,MZ001,张伟,肌酐,Cr,44,43.63,μmol/L,2026-03-28 08:36:46,肾内科,D002
LIS003,LR0003,MZ003,王芳,血钠,Na,145,145.64,mmol/L,2026-04-02 14:48:49,内分泌科,D001"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(data)
            temp_path = f.name

        try:
            loader = LISLoader()
            records = loader.load_csv(temp_path)
            # 重复的lis_id应该只保留一条
            assert len(records) == 2
        finally:
            os.unlink(temp_path)

    def test_nurse_deduplication_by_patient_and_time(self):
        """测试护理确认按患者ID和时间去重"""
        data = """id,confirm_time,confirmer_id,confirmer_name,linked_patient_id,linked_lis_id,confirm_method
NC001,2026-03-28 08:47:46,N004,刘霞,MZ001,LR0001,电话
NC002,2026-03-28 08:47:46,N004,刘霞,MZ001,LR0001,电话
NC003,2026-03-29 08:47:46,N004,刘霞,MZ001,LR0001,电话"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(data)
            temp_path = f.name

        try:
            loader = NurseLoader()
            records = loader.load_csv(temp_path)
            # 相同患者ID+时间只保留一条
            assert len(records) == 2
        finally:
            os.unlink(temp_path)

    def test_doctor_deduplication_by_patient_and_time(self):
        """测试医生处理按患者ID和时间去重"""
        data = """id,handling_time,handler_id,handler_name,linked_patient_id,consultation_summary,handling_result
DH001,2026-03-28 09:04:46,D004,张华,MZ001,危急值肌酐,已处理
DH002,2026-03-28 09:04:46,D004,张华,MZ001,危急值肌酐,已处理
DH003,2026-03-29 09:04:46,D004,张华,MZ001,危急值肌酐,已处理"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(data)
            temp_path = f.name

        try:
            loader = DoctorLoader()
            records = loader.load_csv(temp_path)
            # 相同患者ID+时间只保留一条
            assert len(records) == 2
        finally:
            os.unlink(temp_path)


class TestLoaderValidation:
    """加载器数据验证测试"""

    def test_lis_missing_required_fields(self):
        """测试LIS数据缺少必填字段"""
        # 缺少patient_id的数据
        data = """id,lis_id,patient_id,patient_name,test_item,test_code,critical_value,result_value,unit,report_time,push_department,push_doctor
LIS001,LR0001,,张伟,肌酐,Cr,44,43.63,μmol/L,2026-03-28 08:36:46,肾内科,D002"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(data)
            temp_path = f.name

        try:
            loader = LISLoader()
            records = loader.load_csv(temp_path)
            # 缺少必填字段的记录应被过滤
            assert len(records) == 0
        finally:
            os.unlink(temp_path)

    def test_lis_invalid_datetime(self):
        """测试LIS数据无效时间格式"""
        data = """id,lis_id,patient_id,patient_name,test_item,test_code,critical_value,result_value,unit,report_time,push_department,push_doctor
LIS001,LR0001,MZ001,张伟,肌酐,Cr,44,43.63,μmol/L,invalid-date,肾内科,D002"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(data)
            temp_path = f.name

        try:
            loader = LISLoader()
            records = loader.load_csv(temp_path)
            # 无效时间格式的记录应被过滤
            assert len(records) == 0
        finally:
            os.unlink(temp_path)

    def test_nurse_missing_required_fields(self):
        """测试护理确认缺少必填字段"""
        data = """id,confirm_time,confirmer_id,confirmer_name,linked_patient_id,linked_lis_id,confirm_method
NC001,2026-03-28 08:47:46,N004,刘霞,,LR0001,电话"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(data)
            temp_path = f.name

        try:
            loader = NurseLoader()
            records = loader.load_csv(temp_path)
            # 缺少linked_patient_id的记录应被过滤
            assert len(records) == 0
        finally:
            os.unlink(temp_path)

    def test_doctor_missing_required_fields(self):
        """测试医生处理缺少必填字段"""
        data = """id,handling_time,handler_id,handler_name,linked_patient_id,consultation_summary,handling_result
DH001,2026-03-28 09:04:46,D004,张华,,危急值肌酐,已处理"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write(data)
            temp_path = f.name

        try:
            loader = DoctorLoader()
            records = loader.load_csv(temp_path)
            # 缺少linked_patient_id的记录应被过滤
            assert len(records) == 0
        finally:
            os.unlink(temp_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
