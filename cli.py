#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
危急值响应链审计系统 - CLI入口
Critical-Value-Chain-Auditor

命令行接口，支持审计、报告生成、服务启动等功能
"""

import argparse
import sys
import os
import http.server
import socketserver
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any

try:
    from rich.console import Console
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
    from rich.table import Table
    from rich.panel import Panel
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.loaders import MultiSourceLoader
from src.linker import PatientLinker
from src.state_machine import CriticalValueChain, CriticalValueStateMachine, Event, TransitionEvent, State
from src.auditor import Auditor, AuditResult
from src.reporters import CLIReporter, HTMLReportGenerator, JSONExporter, export_full_report_to_json, ExcelExporter, export_audit_to_excel
from src.models import CriticalValueEvent, NurseConfirmation, DoctorHandling


__version__ = "1.0.0"
__author__ = "Critical-Value-Chain-Auditor Team"


def build_chains(
    lis_records: List[CriticalValueEvent],
    nurse_records: List[NurseConfirmation],
    doctor_records: List[DoctorHandling],
    patient_links: List = None
) -> List[CriticalValueChain]:
    """
    根据加载的数据构建状态链

    Args:
        lis_records: LIS危急值记录列表
        nurse_records: 护士确认记录列表
        doctor_records: 医生处理记录列表
        patient_links: 患者ID关联记录列表（可选）

    Returns:
        List[CriticalValueChain]: 构建完成的状态链列表
    """
    chains: List[CriticalValueChain] = []
    state_machine = CriticalValueStateMachine()

    # 创建患者ID映射（门诊ID -> 住院ID）
    patient_id_mapping: Dict[str, str] = {}
    if patient_links:
        for link in patient_links:
            patient_id_mapping[link.outpatient_id] = link.inpatient_id

    # 为每条LIS记录创建一个状态链
    for lis_record in lis_records:
        chain_id = f"chain_{lis_record.id}"

        # 创建状态链
        chain = CriticalValueChain(
            chain_id=chain_id,
            patient_id=lis_record.patient_id,
            patient_name=lis_record.patient_name,
            critical_value_event=lis_record,
            events=[],
            current_state=State.NEW,
            created_at=lis_record.report_time,
            is_closed=False,
        )

        # 添加LIS推送事件（NEW -> LIS_SENT）
        lis_event = Event(
            event_type=TransitionEvent.LIS_PUSH,
            source_state=State.NEW,
            target_state=State.LIS_SENT,
            timestamp=lis_record.report_time,
            record_id=lis_record.id,
            extra_data={
                "lis_id": lis_record.lis_id,
                "test_item": lis_record.test_item,
                "critical_value": lis_record.critical_value,
                "result_value": lis_record.result_value,
                "unit": lis_record.unit,
                "push_department": lis_record.push_department,
                "push_doctor": lis_record.push_doctor,
            }
        )
        chain.events.append(lis_event)
        chain.current_state = State.LIS_SENT

        chains.append(chain)

    # 匹配护士确认记录到对应的链
    for nurse_record in nurse_records:
        # 找到对应的LIS记录
        target_lis_id = nurse_record.linked_lis_id
        target_chain: Optional[CriticalValueChain] = None

        for chain in chains:
            if chain.critical_value_event and chain.critical_value_event.id == target_lis_id:
                target_chain = chain
                break

        if target_chain and target_chain.current_state == State.LIS_SENT:
            # 处理护士确认事件
            state_machine.process_nurse_confirmation(target_chain, nurse_record)

    # 匹配医生处理记录到对应的链
    for doctor_record in doctor_records:
        # 通过患者ID和时间窗口匹配
        target_chain: Optional[CriticalValueChain] = None
        lis_record = None

        for chain in chains:
            cve = chain.critical_value_event
            if cve and cve.patient_id == doctor_record.linked_patient_id:
                # 检查时间顺序：LIS记录时间 <= 医生处理时间
                if cve.report_time <= doctor_record.handling_time:
                    # 取最早的那条
                    if lis_record is None or cve.report_time < lis_record.report_time:
                        lis_record = cve
                        target_chain = chain

        if target_chain and target_chain.current_state in [State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED]:
            # 处理医生处理事件
            state_machine.process_doctor_handled(target_chain, doctor_record)

            # 自动闭环（DOCTOR_HANDLED -> CLOSED）
            state_machine.close_chain(target_chain, "医生处理完成，自动闭环")

    return chains


def run_audit(
    lis_path: str,
    nurse_path: Optional[str] = None,
    doctor_path: Optional[str] = None,
    output_format: str = "cli",
    output_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    执行审计流程

    Args:
        lis_path: LIS危急值数据文件路径
        nurse_path: 护士确认数据文件路径（可选）
        doctor_path: 医生处理数据文件路径（可选）
        output_format: 输出格式（cli/html/json）
        output_path: 输出文件路径（可选）

    Returns:
        Dict containing audit results and chains
    """
    print(f"[INFO] 开始加载数据...")
    print(f"  LIS数据: {lis_path}")
    if nurse_path:
        print(f"  护理确认数据: {nurse_path}")
    if doctor_path:
        print(f"  医生处理数据: {doctor_path}")

    # 加载数据
    loader = MultiSourceLoader()
    load_result = loader.load_all(
        lis_path=lis_path,
        nurse_path=nurse_path,
        doctor_path=doctor_path
    )

    # 打印加载统计
    stats = load_result.get_summary()
    print(f"\n[INFO] 数据加载完成:")
    print(f"  LIS记录: {stats['lis_records']} 条 (有效: {stats['lis_stats']['valid']})")
    print(f"  护理确认: {stats['nurse_records']} 条 (有效: {stats['nurse_stats']['valid']})")
    print(f"  医生处理: {stats['doctor_records']} 条 (有效: {stats['doctor_stats']['valid']})")

    if load_result.has_errors:
        print("\n[WARN] 部分数据加载有错误:")
        for err in stats.get('errors', []):
            print(f"  - {err['source']}: {err['error']}")

    # 构建状态链
    print(f"\n[INFO] 构建状态链...")
    chains = build_chains(
        load_result.lis_records,
        load_result.nurse_records,
        load_result.doctor_records
    )
    print(f"  构建完成，共 {len(chains)} 条链")

    # 执行审计
    print(f"\n[INFO] 执行审计...")
    auditor = Auditor()
    audit_result = auditor.audit_chains(chains)

    # 生成统计数据
    dept_stats = auditor.stats_by_department(chains)
    time_period_stats = auditor.stats_by_time_period(chains)
    test_type_stats = auditor.stats_by_test_type(chains)
    doctor_stats = auditor.stats_by_doctor(chains)
    summary_stats = auditor.stats_summary(chains)

    print(f"\n[INFO] 审计结果:")
    print(f"  总链数: {audit_result.total_chains}")
    print(f"  已闭环: {audit_result.closed_chains}")
    print(f"  未闭环: {audit_result.unclosed_chains}")
    print(f"  超时链: {audit_result.timeout_chains}")
    print(f"  严重超时链: {audit_result.critical_timeout_chains}")

    # 输出报告
    result = {
        "chains": chains,
        "audit_result": audit_result,
        "stats": {
            "summary": summary_stats,
            "department": dept_stats,
            "time_period": time_period_stats,
            "test_type": test_type_stats,
            "doctor": doctor_stats,
        }
    }

    if output_format == "cli":
        if output_path:
            print(f"\n[INFO] CLI格式不支持文件输出，结果将打印到控制台")
        cli_reporter = CLIReporter(use_color=True)
        print("\n" + "=" * 80)
        print("危急值响应链审计报告")
        print("=" * 80)
        print(cli_reporter.format_summary(summary_stats))

        if audit_result.timeout_details:
            print(cli_reporter.format_timeout_details(audit_result.timeout_details))

        if dept_stats.get("departments"):
            print(cli_reporter.format_department_stats(dept_stats))

    elif output_format == "html":
        output_dir = output_path or "report_output"
        os.makedirs(output_dir, exist_ok=True)

        html_generator = HTMLReportGenerator(output_dir=output_dir)
        output_files = html_generator.generate_full_report(
            chains=chains,
            audit_result=audit_result
        )
        print(f"\n[INFO] HTML报告已生成:")
        for name, path in output_files.items():
            print(f"  - {name}: {path}")

    elif output_format == "json":
        json_exporter = JSONExporter()
        if output_path:
            json_exporter.export_full_report(
                chains=chains,
                audit_result=audit_result,
                department_stats=dept_stats,
                time_period_stats=time_period_stats,
                test_type_stats=test_type_stats,
                doctor_stats=doctor_stats,
                filepath=output_path
            )
            print(f"\n[INFO] JSON报告已导出: {output_path}")
        else:
            # 输出到标准输出
            json_exporter.export_full_report(
                chains=chains,
                audit_result=audit_result,
                department_stats=dept_stats,
                time_period_stats=time_period_stats,
                test_type_stats=test_type_stats,
                doctor_stats=doctor_stats,
                filepath="audit_report.json"
            )
            print(f"\n[INFO] JSON报告已导出: audit_report.json")

    return result


def load_previous_report(report_path: str) -> Optional[Dict[str, Any]]:
    """
    加载历史报告

    Args:
        report_path: 报告文件路径

    Returns:
        报告字典，失败返回None
    """
    json_exporter = JSONExporter()
    return json_exporter.load_previous_report(report_path)


def generate_report_from_previous(
    report_path: str,
    output_format: str = "cli",
    output_path: Optional[str] = None
) -> bool:
    """
    从历史报告生成新报告

    Args:
        report_path: 历史报告文件路径
        output_format: 输出格式（cli/html/json）
        output_path: 输出文件路径（可选）

    Returns:
        是否成功
    """
    report = load_previous_report(report_path)
    if not report:
        print(f"[ERROR] 无法加载报告: {report_path}")
        return False

    if output_format == "cli":
        cli_reporter = CLIReporter(use_color=True)

        # 提取摘要信息
        summary = report.get("summary", {})
        print("\n" + "=" * 80)
        print("危急值响应链审计报告 (历史数据)")
        print("=" * 80)

        summary_data = {
            "total_chains": summary.get("total_chains", 0),
            "closed_chains": summary.get("closed_chains", 0),
            "unclosed_chains": summary.get("unclosed_chains", 0),
            "timeout_chains": summary.get("timeout_chains", 0),
            "critical_timeout_chains": summary.get("critical_timeout_chains", 0),
        }
        total = summary_data["total_chains"]
        if total > 0:
            summary_data["closure_rate"] = summary_data["closed_chains"] / total * 100
            summary_data["timeout_rate"] = summary_data["timeout_chains"] / total * 100
            summary_data["critical_timeout_rate"] = summary_data["critical_timeout_chains"] / total * 100
        else:
            summary_data["closure_rate"] = 0.0
            summary_data["timeout_rate"] = 0.0
            summary_data["critical_timeout_rate"] = 0.0
        summary_data["avg_total_duration_minutes"] = 0.0
        summary_data["avg_response_times"] = {}

        print(cli_reporter.format_summary(summary_data))

        # 超时详情
        timeout_details = report.get("timeout_details", [])
        if timeout_details:
            # 转换为 TimeoutInfo 对象... 简化处理，直接打印
            print(f"\n超时详情 (共 {len(timeout_details)} 条):")
            for t in timeout_details[:10]:  # 只显示前10条
                print(f"  - 链ID: {t.get('chain_id')}, "
                      f"转换: {t.get('source_state')} -> {t.get('target_state')}, "
                      f"时长: {t.get('duration_minutes')}分钟, "
                      f"超时: +{t.get('overtime_minutes')}分钟")
            if len(timeout_details) > 10:
                print(f"  ... 还有 {len(timeout_details) - 10} 条超时记录")

        # 科室统计
        dept_stats = report.get("department_stats", {})
        if dept_stats:
            print(cli_reporter.format_department_stats(dept_stats))

    elif output_format == "html":
        print(f"[ERROR] HTML格式需要原始数据，请使用 audit 命令重新生成")
        return False

    elif output_format == "json":
        if output_path:
            # 复制报告到新位置
            import shutil
            shutil.copy(report_path, output_path)
            print(f"[INFO] 报告已复制: {output_path}")
        else:
            print(f"[ERROR] JSON格式需要指定输出路径: --output <path>")
            return False

    return True


def serve_reports(port: int = 8080, directory: str = "report_output") -> None:
    """
    启动简易HTTP服务器用于查看HTML报告

    Args:
        port: 端口号
        directory: 报告目录
    """
    if not os.path.isdir(directory):
        print(f"[ERROR] 目录不存在: {directory}")
        print(f"[INFO] 请先运行 'python cli.py audit --format html' 生成报告")
        return

    os.chdir(directory)

    Handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("", port), Handler) as httpd:
        print(f"[INFO] 启动HTTP服务器...")
        print(f"[INFO] 访问 http://localhost:{port} 查看报告")
        print(f"[INFO] 按 Ctrl+C 停止服务器")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[INFO] 服务器已停止")
            sys.exit(0)


def run_batch_query(
    lis_path: Optional[str] = None,
    nurse_path: Optional[str] = None,
    doctor_path: Optional[str] = None,
    department: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    test_type: Optional[str] = None,
    output_path: Optional[str] = None,
    input_json: Optional[str] = None,
) -> bool:
    """
    执行批量查询，支持多维度筛选

    Args:
        lis_path: LIS危急值数据文件路径
        nurse_path: 护士确认数据文件路径
        doctor_path: 医生处理数据文件路径
        department: 科室名称筛选
        start_date: 开始日期 (YYYY-MM-DD)
        end_date: 结束日期 (YYYY-MM-DD)
        test_type: 检验项目类型筛选
        output_path: 输出文件路径
        input_json: 从已有JSON报告查询

    Returns:
        是否成功
    """
    console = Console() if RICH_AVAILABLE else None

    # 解析日期
    start_dt = None
    end_dt = None
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            print(f"[ERROR] 无效的开始日期格式: {start_date}，请使用 YYYY-MM-DD")
            return False
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1) - timedelta(seconds=1)
        except ValueError:
            print(f"[ERROR] 无效的结束日期格式: {end_date}，请使用 YYYY-MM-DD")
            return False

    # 加载数据
    if input_json:
        if console:
            console.print(f"[INFO] 从报告加载数据: {input_json}")
        report = load_previous_report(input_json)
        if not report:
            print(f"[ERROR] 无法加载报告: {input_json}")
            return False
        chains_data = report.get("chains", [])
        # 从JSON重建链对象（简化处理，仅保留关键字段）
        chains = _reconstruct_chains_from_json(chains_data)
    else:
        if not lis_path:
            print(f"[ERROR] 必须提供 --lis 参数或 --input 参数")
            return False

        if console:
            console.print(f"[INFO] 开始加载数据...")

        loader = MultiSourceLoader()
        load_result = loader.load_all(
            lis_path=lis_path,
            nurse_path=nurse_path,
            doctor_path=doctor_path
        )

        if console:
            stats = load_result.get_summary()
            console.print(f"[INFO] 数据加载完成:")
            console.print(f"  LIS记录: {stats['lis_records']} 条")

        # 构建状态链
        if console:
            console.print(f"[INFO] 构建状态链...")
        chains = build_chains(
            load_result.lis_records,
            load_result.nurse_records,
            load_result.doctor_records
        )

    if console:
        console.print(f"[INFO] 共 {len(chains)} 条链，开始筛选...")

    # 筛选链
    filtered_chains = []
    for chain in chains:
        cve = chain.critical_value_event

        # 科室筛选
        if department:
            if cve is None or not hasattr(cve, 'push_department'):
                continue
            if department.lower() not in cve.push_department.lower():
                continue

        # 时间范围筛选
        if start_dt or end_dt:
            if cve is None or not hasattr(cve, 'report_time'):
                continue
            chain_time = cve.report_time
            if start_dt and chain_time < start_dt:
                continue
            if end_dt and chain_time > end_dt:
                continue

        # 检验项目类型筛选
        if test_type:
            if cve is None or not hasattr(cve, 'test_item'):
                continue
            if test_type.lower() not in cve.test_item.lower():
                continue

        filtered_chains.append(chain)

    if console:
        console.print(f"[INFO] 筛选后: {len(filtered_chains)} 条链")

    # 执行审计
    auditor = Auditor()
    audit_result = auditor.audit_chains(filtered_chains)
    dept_stats = auditor.stats_by_department(filtered_chains)
    time_period_stats = auditor.stats_by_time_period(filtered_chains)
    test_type_stats = auditor.stats_by_test_type(filtered_chains)
    summary_stats = auditor.stats_summary(filtered_chains)

    # 输出结果
    if console:
        _display_batch_results_console(
            console,
            filtered_chains,
            audit_result,
            dept_stats,
            time_period_stats,
            test_type_stats,
            summary_stats,
            department,
            start_date,
            end_date,
            test_type
        )
    else:
        _display_batch_results_plain(
            filtered_chains,
            audit_result,
            summary_stats,
            department,
            start_date,
            end_date,
            test_type
        )

    # 导出到文件
    if output_path:
        json_exporter = JSONExporter()
        json_exporter.export_full_report(
            chains=filtered_chains,
            audit_result=audit_result,
            department_stats=dept_stats,
            time_period_stats=time_period_stats,
            test_type_stats=test_type_stats,
            doctor_stats=auditor.stats_by_doctor(filtered_chains),
            filepath=output_path
        )
        print(f"[INFO] 批量查询结果已导出: {output_path}")

    return True


def run_export(
    lis_path: Optional[str] = None,
    nurse_path: Optional[str] = None,
    doctor_path: Optional[str] = None,
    output_path: str = "audit_report.xlsx",
    input_json: Optional[str] = None,
) -> bool:
    """
    执行Excel导出流程

    Args:
        lis_path: LIS危急值数据文件路径
        nurse_path: 护士确认数据文件路径（可选）
        doctor_path: 医生处理数据文件路径（可选）
        output_path: 输出Excel文件路径
        input_json: 从已有JSON报告导出Excel（与--lis互斥）

    Returns:
        是否成功
    """
    print(f"[INFO] 开始导出Excel报告...")

    # 加载数据
    if input_json:
        print(f"[INFO] 从报告加载数据: {input_json}")
        report = load_previous_report(input_json)
        if not report:
            print(f"[ERROR] 无法加载报告: {input_json}")
            return False

        # 从JSON重建数据
        chains_data = report.get("chains", [])
        chains = _reconstruct_chains_from_json(chains_data)

        # 重建audit_result
        summary = report.get("summary", {})
        from src.auditor import AuditResult, TimeoutInfo, AuditConclusion
        audit_result = AuditResult(
            total_chains=summary.get("total_chains", 0),
            closed_chains=summary.get("closed_chains", 0),
            unclosed_chains=summary.get("unclosed_chains", 0),
            timeout_chains=summary.get("timeout_chains", 0),
            critical_timeout_chains=summary.get("critical_timeout_chains", 0),
            timeout_details=[],  # 从JSON重建较复杂，简化处理
            unclosed_chain_ids=[],
            conclusions=[],
        )
        dept_stats = report.get("department_stats", {})
        summary_stats = summary
    else:
        if not lis_path:
            print(f"[ERROR] 必须提供 --lis 参数或 --input 参数")
            return False

        print(f"[INFO] 开始加载数据...")
        print(f"  LIS数据: {lis_path}")
        if nurse_path:
            print(f"  护理确认数据: {nurse_path}")
        if doctor_path:
            print(f"  医生处理数据: {doctor_path}")

        # 加载数据
        loader = MultiSourceLoader()
        load_result = loader.load_all(
            lis_path=lis_path,
            nurse_path=nurse_path,
            doctor_path=doctor_path
        )

        # 打印加载统计
        stats = load_result.get_summary()
        print(f"\n[INFO] 数据加载完成:")
        print(f"  LIS记录: {stats['lis_records']} 条 (有效: {stats['lis_stats']['valid']})")
        print(f"  护理确认: {stats['nurse_records']} 条 (有效: {stats['nurse_stats']['valid']})")
        print(f"  医生处理: {stats['doctor_records']} 条 (有效: {stats['doctor_stats']['valid']})")

        # 构建状态链
        print(f"\n[INFO] 构建状态链...")
        chains = build_chains(
            load_result.lis_records,
            load_result.nurse_records,
            load_result.doctor_records
        )
        print(f"  构建完成，共 {len(chains)} 条链")

        # 执行审计
        print(f"\n[INFO] 执行审计...")
        auditor = Auditor()
        audit_result = auditor.audit_chains(chains)

        # 生成统计数据
        dept_stats = auditor.stats_by_department(chains)
        summary_stats = auditor.stats_summary(chains)

        print(f"\n[INFO] 审计结果:")
        print(f"  总链数: {audit_result.total_chains}")
        print(f"  已闭环: {audit_result.closed_chains}")
        print(f"  未闭环: {audit_result.unclosed_chains}")
        print(f"  超时链: {audit_result.timeout_chains}")

    # 导出Excel
    print(f"\n[INFO] 导出Excel报告: {output_path}")
    excel_exporter = ExcelExporter()
    success = excel_exporter.export_full_report(
        chains=chains,
        audit_result=audit_result,
        department_stats=dept_stats,
        summary_stats=summary_stats,
        filepath=output_path
    )

    if success:
        print(f"[INFO] Excel报告导出成功: {output_path}")
        return True
    else:
        print(f"[ERROR] Excel报告导出失败")
        return False


def _reconstruct_chains_from_json(chains_data: List[Dict]) -> List:
    """从JSON数据重建链对象（简化版本）"""
    from src.state_machine import CriticalValueChain, State, Event, TransitionEvent
    chains = []
    for chain_dict in chains_data:
        chain = CriticalValueChain(
            chain_id=chain_dict.get("chain_id", ""),
            patient_id=chain_dict.get("patient_id", ""),
            patient_name=chain_dict.get("patient_name", ""),
            critical_value_event=None,
            events=[],
            current_state=State[chain_dict.get("current_state", "NEW")] if isinstance(chain_dict.get("current_state"), str) else State.NEW,
            created_at=datetime.now(),
            is_closed=chain_dict.get("is_closed", False),
            close_reason=chain_dict.get("close_reason"),
        )
        chains.append(chain)
    return chains


def _display_batch_results_console(
    console,
    chains: List,
    audit_result,
    dept_stats: Dict,
    time_period_stats: Dict,
    test_type_stats: Dict,
    summary_stats: Dict,
    department: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
    test_type: Optional[str]
) -> None:
    """使用rich库在控制台显示批量查询结果"""
    # 筛选条件面板
    filters = []
    if department:
        filters.append(f"科室: {department}")
    if start_date:
        filters.append(f"开始日期: {start_date}")
    if end_date:
        filters.append(f"结束日期: {end_date}")
    if test_type:
        filters.append(f"检验项目: {test_type}")

    filter_text = " | ".join(filters) if filters else "无"
    console.print(Panel(f"[cyan]{filter_text}[/cyan]", title="[bold]筛选条件[/bold]"))

    # 概览统计表
    overview_table = Table(title="[bold]概览统计[/bold]")
    overview_table.add_column("指标", style="cyan")
    overview_table.add_column("数值", style="green")

    overview_table.add_row("总链数", str(audit_result.total_chains))
    overview_table.add_row("已闭环", str(audit_result.closed_chains))
    overview_table.add_row("未闭环", str(audit_result.unclosed_chains))
    overview_table.add_row("超时链", str(audit_result.timeout_chains))
    overview_table.add_row("严重超时链", str(audit_result.critical_timeout_chains))
    if summary_stats.get("closure_rate"):
        overview_table.add_row("闭环率", f"{summary_stats['closure_rate']:.2f}%")
    if summary_stats.get("timeout_rate"):
        overview_table.add_row("超时率", f"{summary_stats['timeout_rate']:.2f}%")
    console.print(overview_table)

    # 超时链详情表
    if audit_result.timeout_details:
        timeout_table = Table(title="[bold]超时详情[/bold]")
        timeout_table.add_column("链ID", style="yellow")
        timeout_table.add_column("患者", style="cyan")
        timeout_table.add_column("转换", style="magenta")
        timeout_table.add_column("时长(分钟)", style="red")
        timeout_table.add_column("超时(分钟)", style="red bold")

        for t in audit_result.timeout_details[:20]:
            timeout_table.add_row(
                t.chain_id,
                t.patient_name,
                f"{t.source_state}->{t.target_state}",
                str(t.duration_minutes),
                f"+{t.overtime_minutes}"
            )
        console.print(timeout_table)

        if len(audit_result.timeout_details) > 20:
            console.print(f"[yellow]... 还有 {len(audit_result.timeout_details) - 20} 条超时记录[/yellow]")

    # 未闭环链
    if audit_result.unclosed_chain_ids:
        unclosed_table = Table(title="[bold]未闭环链[/bold]")
        unclosed_table.add_column("链ID", style="red")
        unclosed_table.add_column("患者", style="cyan")

        for chain_id in audit_result.unclosed_chain_ids[:20]:
            for chain in chains:
                if chain.chain_id == chain_id:
                    unclosed_table.add_row(chain_id, chain.patient_name)
                    break
        console.print(unclosed_table)

        if len(audit_result.unclosed_chain_ids) > 20:
            console.print(f"[yellow]... 还有 {len(audit_result.unclosed_chain_ids) - 20} 条未闭环[/yellow]")


def _display_batch_results_plain(
    chains: List,
    audit_result,
    summary_stats: Dict,
    department: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
    test_type: Optional[str]
) -> None:
    """不使用rich库时在控制台显示批量查询结果"""
    print("\n" + "=" * 60)
    print("批量查询结果")
    print("=" * 60)

    filters = []
    if department:
        filters.append(f"科室: {department}")
    if start_date:
        filters.append(f"开始日期: {start_date}")
    if end_date:
        filters.append(f"结束日期: {end_date}")
    if test_type:
        filters.append(f"检验项目: {test_type}")

    if filters:
        print(f"筛选条件: {' | '.join(filters)}")
        print("-" * 60)

    print(f"总链数: {audit_result.total_chains}")
    print(f"已闭环: {audit_result.closed_chains}")
    print(f"未闭环: {audit_result.unclosed_chains}")
    print(f"超时链: {audit_result.timeout_chains}")
    print(f"严重超时链: {audit_result.critical_timeout_chains}")
    if summary_stats.get("closure_rate"):
        print(f"闭环率: {summary_stats['closure_rate']:.2f}%")
    if summary_stats.get("timeout_rate"):
        print(f"超时率: {summary_stats['timeout_rate']:.2f}%")

    if audit_result.timeout_details:
        print(f"\n超时详情 (共 {len(audit_result.timeout_details)} 条):")
        for t in audit_result.timeout_details[:20]:
            print(f"  - {t.chain_id} | {t.patient_name} | "
                  f"{t.source_state}->{t.target_state} | "
                  f"时长:{t.duration_minutes}min | 超时:+{t.overtime_minutes}min")

    if audit_result.unclosed_chain_ids:
        print(f"\n未闭环链 (共 {len(audit_result.unclosed_chain_ids)} 条):")
        for chain_id in audit_result.unclosed_chain_ids[:20]:
            for chain in chains:
                if chain.chain_id == chain_id:
                    print(f"  - {chain_id} | {chain.patient_name}")
                    break


def list_commands() -> None:
    """列出所有可用命令"""
    print("危急值响应链审计系统 (Critical-Value-Chain-Auditor)")
    print(f"版本: {__version__}")
    print("\n可用命令:")
    print("  audit    执行审计流程，加载数据并生成报告")
    print("  batch    批量查询指定科室/时间范围的审计结果")
    print("  export   导出审计结果为Excel格式")
    print("  report   从历史JSON报告生成新格式报告")
    print("  serve    启动HTTP服务器查看HTML报告")
    print("  list     显示所有可用命令")
    print("\n全局选项:")
    print("  --help   显示帮助信息")
    print("  --version 显示版本信息")
    print("\n使用示例:")
    print("  python cli.py audit --lis data/lis_critical_values.csv \\")
    print("                      --nurse data/nurse_confirmations.csv \\")
    print("                      --doctor data/emr_handlings.csv \\")
    print("                      --format html --output report_output")
    print("")
    print("  python cli.py export --lis data/lis.csv --nurse data/nurse.csv \\")
    print("                        --doctor data/doctor.csv --output audit_report.xlsx")
    print("")
    print("  python cli.py export --input audit_report.json --output report.xlsx")
    print("")
    print("  python cli.py report --input audit_report.json --format cli")
    print("")
    print("  python cli.py serve --port 8080")


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(
        prog="cvca",
        description="危急值响应链审计系统 (Critical-Value-Chain-Auditor)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  %(prog)s audit --lis data/lis.csv --nurse data/nurse.csv --doctor data/doctor.csv
  %(prog)s audit --lis data/lis.csv --format html --output report_output
  %(prog)s batch --lis data/lis.csv --department 心内科 --start-date 2024-01-01 --end-date 2024-01-31
  %(prog)s batch --input audit_report.json --department 急诊科 --output batch_result.json
  %(prog)s report --input audit_report.json --format cli
  %(prog)s serve --port 8080
        """
    )

    # 全局选项
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}"
    )

    # 子命令
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # audit 命令
    audit_parser = subparsers.add_parser(
        "audit",
        help="执行审计流程"
    )
    audit_parser.add_argument(
        "--lis",
        required=True,
        help="LIS危急值数据文件路径 (CSV/Excel)"
    )
    audit_parser.add_argument(
        "--nurse",
        help="护理确认数据文件路径 (CSV/Excel)"
    )
    audit_parser.add_argument(
        "--doctor",
        help="医生处理数据文件路径 (CSV/Excel)"
    )
    audit_parser.add_argument(
        "--format",
        choices=["cli", "html", "json"],
        default="cli",
        help="输出格式 (默认: cli)"
    )
    audit_parser.add_argument(
        "--output", "-o",
        help="输出文件路径或目录 (HTML格式时为目录)"
    )

    # report 命令
    report_parser = subparsers.add_parser(
        "report",
        help="从历史报告生成新报告"
    )
    report_parser.add_argument(
        "--input", "-i",
        required=True,
        help="历史报告文件路径 (JSON格式)"
    )
    report_parser.add_argument(
        "--format",
        choices=["cli", "json"],
        default="cli",
        help="输出格式 (默认: cli)"
    )
    report_parser.add_argument(
        "--output", "-o",
        help="输出文件路径"
    )

    # serve 命令
    serve_parser = subparsers.add_parser(
        "serve",
        help="启动HTTP服务器查看HTML报告"
    )
    serve_parser.add_argument(
        "--port", "-p",
        type=int,
        default=8080,
        help="端口号 (默认: 8080)"
    )
    serve_parser.add_argument(
        "--directory", "-d",
        default="report_output",
        help="报告目录 (默认: report_output)"
    )

    # list 命令
    list_parser = subparsers.add_parser(
        "list",
        help="列出所有可用命令"
    )

    # batch 命令
    batch_parser = subparsers.add_parser(
        "batch",
        help="批量查询指定科室/时间范围的危急值审计结果"
    )
    batch_parser.add_argument(
        "--lis",
        help="LIS危急值数据文件路径 (CSV/Excel)"
    )
    batch_parser.add_argument(
        "--nurse",
        help="护理确认数据文件路径 (CSV/Excel)"
    )
    batch_parser.add_argument(
        "--doctor",
        help="医生处理数据文件路径 (CSV/Excel)"
    )
    batch_parser.add_argument(
        "--input", "-i",
        help="从已有JSON审计报告查询（与--lis互斥）"
    )
    batch_parser.add_argument(
        "--department", "-d",
        help="科室名称筛选（支持模糊匹配）"
    )
    batch_parser.add_argument(
        "--start-date",
        help="开始日期 (YYYY-MM-DD)"
    )
    batch_parser.add_argument(
        "--end-date",
        help="结束日期 (YYYY-MM-DD)"
    )
    batch_parser.add_argument(
        "--test-type", "-t",
        help="检验项目类型筛选（支持模糊匹配）"
    )
    batch_parser.add_argument(
        "--output", "-o",
        help="输出文件路径 (JSON格式)"
    )

    # export 命令
    export_parser = subparsers.add_parser(
        "export",
        help="导出审计结果为Excel格式"
    )
    export_parser.add_argument(
        "--lis",
        help="LIS危急值数据文件路径 (CSV/Excel)"
    )
    export_parser.add_argument(
        "--nurse",
        help="护理确认数据文件路径 (CSV/Excel)"
    )
    export_parser.add_argument(
        "--doctor",
        help="医生处理数据文件路径 (CSV/Excel)"
    )
    export_parser.add_argument(
        "--input", "-i",
        help="从已有JSON审计报告导出Excel（与--lis互斥）"
    )
    export_parser.add_argument(
        "--output", "-o",
        default="audit_report.xlsx",
        help="输出Excel文件路径 (默认: audit_report.xlsx)"
    )

    # 解析参数
    args = parser.parse_args()

    # 默认显示帮助
    if not args.command:
        list_commands()
        sys.exit(0)

    # 执行对应命令
    if args.command == "audit":
        run_audit(
            lis_path=args.lis,
            nurse_path=args.nurse,
            doctor_path=args.doctor,
            output_format=args.format,
            output_path=args.output
        )

    elif args.command == "report":
        generate_report_from_previous(
            report_path=args.input,
            output_format=args.format,
            output_path=args.output
        )

    elif args.command == "serve":
        serve_reports(port=args.port, directory=args.directory)

    elif args.command == "list":
        list_commands()

    elif args.command == "batch":
        # 检查参数互斥
        if not args.lis and not args.input:
            print("[ERROR] 必须提供 --lis 参数或 --input 参数")
            sys.exit(1)
        if args.lis and args.input:
            print("[ERROR] --lis 和 --input 参数互斥，请只使用其中一个")
            sys.exit(1)

        run_batch_query(
            lis_path=args.lis,
            nurse_path=args.nurse,
            doctor_path=args.doctor,
            department=args.department,
            start_date=args.start_date,
            end_date=args.end_date,
            test_type=args.test_type,
            output_path=args.output,
            input_json=args.input,
        )

    elif args.command == "export":
        # 检查参数互斥
        if not args.lis and not args.input:
            print("[ERROR] 必须提供 --lis 参数或 --input 参数")
            sys.exit(1)
        if args.lis and args.input:
            print("[ERROR] --lis 和 --input 参数互斥，请只使用其中一个")
            sys.exit(1)

        run_export(
            lis_path=args.lis,
            nurse_path=args.nurse,
            doctor_path=args.doctor,
            output_path=args.output,
            input_json=args.input,
        )


if __name__ == "__main__":
    main()