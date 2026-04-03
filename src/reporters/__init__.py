"""
报告生成器模块
危急值响应链审计系统（Critical-Value-Chain-Auditor）

导出统一的报告生成接口
"""

from .cli_reporter import CLIReporter, print_audit_report
from .excel_reporter import ExcelExporter, export_audit_to_excel
from .html_reporter import HTMLReportGenerator
from .json_reporter import (
    JSONExporter,
    export_chains_to_json,
    export_full_report_to_json,
    export_stats_to_json,
    load_json_report,
)

__all__ = [
    "CLIReporter",
    "print_audit_report",
    "HTMLReportGenerator",
    "JSONExporter",
    "export_chains_to_json",
    "export_stats_to_json",
    "export_full_report_to_json",
    "load_json_report",
    "ExcelExporter",
    "export_audit_to_excel",
]
