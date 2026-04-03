"""
模拟数据生成器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

生成完整的模拟数据：
- LIS危急值记录
- 护理确认记录
- 医生处理记录

包含三种场景：正常链、超时链、未闭环链
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"

# 测试数据时间范围（最近一周）
BASE_DATE = datetime(2026, 3, 28, 8, 0, 0)  # 2026年3月28日

# ============================================================
# 患者基础数据（约15个患者）
# ============================================================
SAMPLE_PATIENTS = [
    {"outpatient_id": "MZ001", "inpatient_id": "ZY001", "name": "张伟"},
    {"outpatient_id": "MZ002", "inpatient_id": "ZY002", "name": "李娜"},
    {"outpatient_id": "MZ003", "inpatient_id": "ZY003", "name": "王芳"},
    {"outpatient_id": "MZ004", "inpatient_id": "ZY004", "name": "刘洋"},
    {"outpatient_id": "MZ005", "inpatient_id": "ZY005", "name": "陈明"},
    {"outpatient_id": "MZ006", "inpatient_id": "", "name": "赵敏"},  # 仅门诊
    {"outpatient_id": "MZ007", "inpatient_id": "ZY007", "name": "孙杰"},
    {"outpatient_id": "MZ008", "inpatient_id": "ZY008", "name": "周静"},
    {"outpatient_id": "MZ009", "inpatient_id": "", "name": "吴强"},  # 仅门诊
    {"outpatient_id": "MZ010", "inpatient_id": "ZY010", "name": "郑涛"},
    {"outpatient_id": "MZ011", "inpatient_id": "ZY011", "name": "王丽"},
    {"outpatient_id": "MZ012", "inpatient_id": "ZY012", "name": "李晓峰"},
    {"outpatient_id": "MZ013", "inpatient_id": "ZY013", "name": "张秀英"},
    {"outpatient_id": "MZ014", "inpatient_id": "", "name": "杨帆"},  # 仅门诊
    {"outpatient_id": "MZ015", "inpatient_id": "ZY015", "name": "杨帆"},  # 同名门诊和住院
]

# 检验项目类型
TEST_ITEMS = [
    ("血钾", "K", 3.5, 5.5, "mmol/L"),
    ("血钠", "Na", 135, 145, "mmol/L"),
    ("血糖", "GLU", 3.9, 6.1, "mmol/L"),
    ("白细胞", "WBC", 4.0, 10.0, "10^9/L"),
    ("血红蛋白", "HGB", 110, 160, "g/L"),
    ("血小板", "PLT", 100, 300, "10^9/L"),
    ("肌酐", "Cr", 44, 133, "μmol/L"),
    ("尿素氮", "BUN", 2.6, 7.5, "mmol/L"),
    ("凝血酶原时间", "PT", 11, 14, "秒"),
]

# 科室
DEPARTMENTS = ["心内科", "呼吸内科", "消化内科", "肾内科", "血液科", "内分泌科", "神经内科", "急诊科"]

# 医生
DOCTORS = [
    ("D001", "刘海"),
    ("D002", "王磊"),
    ("D003", "李婷"),
    ("D004", "张华"),
    ("D005", "赵军"),
]

# 护士
NURSES = [
    ("N001", "王芳"),
    ("N002", "李娟"),
    ("N003", "张敏"),
    ("N004", "刘霞"),
    ("N005", "陈静"),
]

# 确认方式
CONFIRM_METHODS = ["电话", "短信", "系统确认", "现场确认", "呼叫器"]

# 处理结果
HANDLING_RESULTS = ["已处理", "会诊中", "转科", "出院"]


def random_datetime(base: datetime, hour_range: tuple = (0, 23), minute_range: tuple = (0, 59)) -> datetime:
    """生成随机时间"""
    days_offset = random.randint(0, 6)  # 0-6天内
    hour = random.randint(*hour_range)
    minute = random.randint(*minute_range)
    second = random.randint(0, 59)
    return base + timedelta(days=days_offset, hours=hour, minutes=minute, seconds=second)


def generate_lis_records(patients: list) -> list:
    """
    生成LIS危急值记录

    返回的记录包含三种场景：
    - 正常链（10条）：LIS推送后护士在15分钟内确认，医生在30分钟内处理
    - 超时链（6条）：护士确认或医生处理超时
    - 未闭环链（4条）：只有LIS记录，无后续确认/处理
    """
    records = []
    record_counter = 1

    # ---- 正常链（10条）----
    for i in range(10):
        patient = patients[i % len(patients)]
        test_item, test_code, normal_low, normal_high, unit = random.choice(TEST_ITEMS)

        # 生成危急值（超出正常范围）
        if random.random() > 0.5:
            # 高危急值
            result_value = round(normal_high + random.uniform(0.5, 3.0), 2)
            critical_value = normal_high
        else:
            # 低危急值
            result_value = round(normal_low - random.uniform(0.1, 1.0), 2)
            critical_value = normal_low

        # LIS推送时间
        lis_time = random_datetime(BASE_DATE)

        record = {
            "id": f"LIS{record_counter:03d}",
            "lis_id": f"LR{record_counter:04d}",
            "patient_id": patient["outpatient_id"],
            "patient_name": patient["name"],
            "test_item": test_item,
            "test_code": test_code,
            "critical_value": critical_value,
            "result_value": result_value,
            "unit": unit,
            "report_time": lis_time.strftime("%Y-%m-%d %H:%M:%S"),
            "push_department": random.choice(DEPARTMENTS),
            "push_doctor": random.choice(DOCTORS)[0],
            "scenario": "normal",
        }
        records.append(record)
        record_counter += 1

    # ---- 超时链（6条）----
    for i in range(6):
        patient = patients[(i + 10) % len(patients)]
        test_item, test_code, normal_low, normal_high, unit = random.choice(TEST_ITEMS)

        # 高危急值
        result_value = round(normal_high + random.uniform(0.5, 3.0), 2)
        critical_value = normal_high

        # LIS推送时间
        lis_time = random_datetime(BASE_DATE)

        # 超时类型：0=护士确认超时，1=医生处理超时，2=两者都超时
        timeout_type = i % 3

        if timeout_type == 0:
            # 护士确认超时（>15分钟，有时甚至>30分钟）
            nurse_delay = random.randint(20, 50)
        else:
            # 护士确认正常或稍慢
            nurse_delay = random.randint(5, 18)

        if timeout_type == 1:
            # 医生处理超时（>30分钟，有时甚至>60分钟）
            doctor_delay = random.randint(40, 90)
        elif timeout_type == 2:
            # 两者都稍慢
            nurse_delay = random.randint(16, 25)
            doctor_delay = random.randint(35, 55)
        else:
            doctor_delay = random.randint(10, 28)

        record = {
            "id": f"LIS{record_counter:03d}",
            "lis_id": f"LR{record_counter:04d}",
            "patient_id": patient["outpatient_id"],
            "patient_name": patient["name"],
            "test_item": test_item,
            "test_code": test_code,
            "critical_value": critical_value,
            "result_value": result_value,
            "unit": unit,
            "report_time": lis_time.strftime("%Y-%m-%d %H:%M:%S"),
            "push_department": random.choice(DEPARTMENTS),
            "push_doctor": random.choice(DOCTORS)[0],
            "scenario": "timeout",
            "nurse_delay_minutes": nurse_delay,
            "doctor_delay_minutes": doctor_delay,
        }
        records.append(record)
        record_counter += 1

    # ---- 未闭环链（4条）----
    for i in range(4):
        patient = patients[(i + 6) % len(patients)]
        test_item, test_code, normal_low, normal_high, unit = random.choice(TEST_ITEMS)

        # 高危急值
        result_value = round(normal_high + random.uniform(0.5, 3.0), 2)
        critical_value = normal_high

        # LIS推送时间
        lis_time = random_datetime(BASE_DATE)

        # 未闭环类型：0=无护士确认，1=有护士确认但无医生处理
        unclosed_type = i % 2

        record = {
            "id": f"LIS{record_counter:03d}",
            "lis_id": f"LR{record_counter:04d}",
            "patient_id": patient["outpatient_id"],
            "patient_name": patient["name"],
            "test_item": test_item,
            "test_code": test_code,
            "critical_value": critical_value,
            "result_value": result_value,
            "unit": unit,
            "report_time": lis_time.strftime("%Y-%m-%d %H:%M:%S"),
            "push_department": random.choice(DEPARTMENTS),
            "push_doctor": random.choice(DOCTORS)[0],
            "scenario": "unclosed",
            "unclosed_type": unclosed_type,  # 0=无护士确认，1=无医生处理
        }
        records.append(record)
        record_counter += 1

    return records


def generate_nurse_confirmations(lis_records: list, patients: list) -> list:
    """
    根据LIS记录生成护理确认记录

    只为正常链和超时链生成护士确认记录（未闭环链的scenario=unclosed_type=0不生成）
    """
    confirmations = []
    confirm_counter = 1

    for record in lis_records:
        scenario = record.get("scenario", "normal")

        if scenario == "unclosed" and record.get("unclosed_type") == 0:
            # 无护士确认的未闭环场景，跳过
            continue

        # 计算护士确认时间
        report_time = datetime.strptime(record["report_time"], "%Y-%m-%d %H:%M:%S")

        if scenario == "timeout":
            # 超时场景：使用预设的延迟时间
            delay_minutes = record.get("nurse_delay_minutes", 20)
        else:
            # 正常场景：5-12分钟内确认
            delay_minutes = random.randint(5, 12)

        confirm_time = report_time + timedelta(minutes=delay_minutes)

        nurse = random.choice(NURSES)

        confirmation = {
            "id": f"NC{confirm_counter:03d}",
            "confirm_time": confirm_time.strftime("%Y-%m-%d %H:%M:%S"),
            "confirmer_id": nurse[0],
            "confirmer_name": nurse[1],
            "linked_patient_id": record["patient_id"],
            "linked_lis_id": record["lis_id"],
            "confirm_method": random.choice(CONFIRM_METHODS),
        }
        confirmations.append(confirmation)
        confirm_counter += 1

    return confirmations


def generate_doctor_handlings(lis_records: list, patients: list) -> list:
    """
    根据LIS记录生成医生处理记录

    只为有护士确认且不是"无医生处理"类型的记录生成医生处理
    """
    handlings = []
    handle_counter = 1

    for record in lis_records:
        scenario = record.get("scenario", "normal")

        if scenario == "unclosed" and record.get("unclosed_type") == 1:
            # 有护士确认但无医生处理的未闭环场景，跳过
            continue

        # 查找对应的护士确认时间
        if scenario == "timeout":
            report_time = datetime.strptime(record["report_time"], "%Y-%m-%d %H:%M:%S")
            nurse_delay = record.get("nurse_delay_minutes", 20)
            doctor_delay = record.get("doctor_delay_minutes", 40)

            # 护士确认时间
            confirm_time = report_time + timedelta(minutes=nurse_delay)
            # 医生处理时间 = 护士确认 + 医生处理延迟
            handling_time = confirm_time + timedelta(minutes=doctor_delay)
        elif scenario == "normal":
            report_time = datetime.strptime(record["report_time"], "%Y-%m-%d %H:%M:%S")
            nurse_delay = random.randint(5, 12)
            confirm_time = report_time + timedelta(minutes=nurse_delay)
            # 医生处理：护士确认后10-25分钟内
            doctor_delay = random.randint(10, 25)
            handling_time = confirm_time + timedelta(minutes=doctor_delay)
        elif scenario == "unclosed" and record.get("unclosed_type") == 0:
            # 无护士确认的情况（不应该生成医生处理，但为了数据完整性...）
            # 实际上这种情况不应该生成医生处理
            continue
        else:
            continue

        doctor = random.choice(DOCTORS)

        handling = {
            "id": f"DH{handle_counter:03d}",
            "handling_time": handling_time.strftime("%Y-%m-%d %H:%M:%S"),
            "handler_id": doctor[0],
            "handler_name": doctor[1],
            "linked_patient_id": record["patient_id"],
            "consultation_summary": f"危急值{record['test_item']}（{record['result_value']}{record['unit']}），已电话通知主管医师，建议立即处理",
            "handling_result": random.choice(HANDLING_RESULTS),
        }
        handlings.append(handling)
        handle_counter += 1

    return handlings


def write_lis_csv(records: list, filepath: Path):
    """写入LIS危急值CSV文件"""
    fieldnames = [
        "id", "lis_id", "patient_id", "patient_name", "test_item", "test_code",
        "critical_value", "result_value", "unit", "report_time", "push_department", "push_doctor"
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            # 只写入非scenario字段
            row = {k: v for k, v in record.items() if k in fieldnames}
            writer.writerow(row)


def write_nurse_csv(records: list, filepath: Path):
    """写入护理确认CSV文件"""
    fieldnames = [
        "id", "confirm_time", "confirmer_id", "confirmer_name",
        "linked_patient_id", "linked_lis_id", "confirm_method"
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(record)


def write_doctor_csv(records: list, filepath: Path):
    """写入医生处理CSV文件"""
    fieldnames = [
        "id", "handling_time", "handler_id", "handler_name",
        "linked_patient_id", "consultation_summary", "handling_result"
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(record)


def main():
    """主函数：生成所有模拟数据"""
    print("=" * 60)
    print("危急值响应链审计系统 - 模拟数据生成器")
    print("=" * 60)

    # 确保data目录存在
    DATA_DIR.mkdir(exist_ok=True)

    # 生成患者数据（复用已有的sample_patient_links.csv，这里只是参考）
    print(f"\n[1] 生成患者数据...")
    print(f"    患者数量: {len(SAMPLE_PATIENTS)}")

    # 生成LIS危急值记录
    print(f"\n[2] 生成LIS危急值记录...")
    lis_records = generate_lis_records(SAMPLE_PATIENTS)
    normal_count = sum(1 for r in lis_records if r.get("scenario") == "normal")
    timeout_count = sum(1 for r in lis_records if r.get("scenario") == "timeout")
    unclosed_count = sum(1 for r in lis_records if r.get("scenario") == "unclosed")
    print(f"    总记录数: {len(lis_records)}")
    print(f"    - 正常链: {normal_count}")
    print(f"    - 超时链: {timeout_count}")
    print(f"    - 未闭环链: {unclosed_count}")

    # 生成护理确认记录
    print(f"\n[3] 生成护理确认记录...")
    nurse_records = generate_nurse_confirmations(lis_records, SAMPLE_PATIENTS)
    print(f"    确认记录数: {len(nurse_records)}")

    # 生成医生处理记录
    print(f"\n[4] 生成医生处理记录...")
    doctor_records = generate_doctor_handlings(lis_records, SAMPLE_PATIENTS)
    print(f"    处理记录数: {len(doctor_records)}")

    # 写入CSV文件
    print(f"\n[5] 写入CSV文件...")
    lis_path = DATA_DIR / "lis_critical_values.csv"
    nurse_path = DATA_DIR / "nurse_confirmations.csv"
    doctor_path = DATA_DIR / "emr_handlings.csv"

    write_lis_csv(lis_records, lis_path)
    print(f"    LIS危急值记录: {lis_path}")

    write_nurse_csv(nurse_records, nurse_path)
    print(f"    护理确认记录: {nurse_path}")

    write_doctor_csv(doctor_records, doctor_path)
    print(f"    医生处理记录: {doctor_path}")

    print("\n" + "=" * 60)
    print("模拟数据生成完成！")
    print("=" * 60)

    # 打印数据统计摘要
    print("\n【数据统计摘要】")
    print("-" * 40)

    # 按检验项目统计
    test_stats = {}
    for record in lis_records:
        item = record["test_item"]
        test_stats[item] = test_stats.get(item, 0) + 1

    print("\n按检验项目统计:")
    for item, count in sorted(test_stats.items(), key=lambda x: -x[1]):
        print(f"  {item}: {count}条")

    # 按科室统计
    dept_stats = {}
    for record in lis_records:
        dept = record["push_department"]
        dept_stats[dept] = dept_stats.get(dept, 0) + 1

    print("\n按推送科室统计:")
    for dept, count in sorted(dept_stats.items(), key=lambda x: -x[1]):
        print(f"  {dept}: {count}条")

    # 场景分布
    print(f"\n场景分布:")
    print(f"  正常链: {normal_count}条 (应全部闭环)")
    print(f"  超时链: {timeout_count}条 (部分环节超时)")
    print(f"  未闭环链: {unclosed_count}条 (无后续处理)")

    print("\n【预期审计结果】")
    print("-" * 40)
    print(f"  总链数: {len(lis_records)}")
    print(f"  预期闭环: {normal_count}条 (正常链全部闭环)")
    print(f"  预期超时: {timeout_count}条 (超时链)")
    print(f"  预期未闭环: {unclosed_count}条 (未闭环链)")
    print(f"  护士确认率: ~{len(nurse_records)/len(lis_records)*100:.1f}%")
    print(f"  医生处理率: ~{len(doctor_records)/(len(lis_records)-sum(1 for r in lis_records if r.get('scenario')=='unclosed' and r.get('unclosed_type')==0))*100:.1f}%")

    return lis_records, nurse_records, doctor_records


if __name__ == "__main__":
    lis_records, nurse_records, doctor_records = main()