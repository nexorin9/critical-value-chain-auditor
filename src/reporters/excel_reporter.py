"""
Excel报告导出器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

支持将审计结果导出为Excel格式（含多个Sheet）
Sheet1: 概览统计
Sheet2: 超时链详情
Sheet3: 未闭环链
Sheet4: 科室统计
Sheet5: 原始数据
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from ..auditor import AuditResult
from ..state_machine import CriticalValueChain


class ExcelExporter:
    """Excel报告导出器"""

    # 样式定义
    HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    HEADER_FONT = Font(color="FFFFFF", bold=True)
    TITLE_FONT = Font(size=14, bold=True)
    BORDER_THIN = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )

    def __init__(self):
        """初始化Excel导出器"""
        self.workbook = Workbook()
        # 移除默认sheet
        self.workbook.remove(self.workbook.active)

    def _style_header(self, cell):
        """为单元格应用表头样式"""
        cell.fill = self.HEADER_FILL
        cell.font = self.HEADER_FONT
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = self.BORDER_THIN

    def _style_title(self, cell):
        """为单元格应用标题样式"""
        cell.font = self.TITLE_FONT
        cell.alignment = Alignment(horizontal='left', vertical='center')

    def _serialize_datetime(self, dt: Any) -> Optional[str]:
        """将datetime转换为字符串"""
        if isinstance(dt, datetime):
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        return dt

    def _get_critical_value_event_dict(self, chain: CriticalValueChain) -> Dict[str, Any]:
        """获取危急值事件详情"""
        cve = chain.critical_value_event
        if cve is None:
            return {}
        return {
            "id": getattr(cve, 'id', None),
            "lis_id": getattr(cve, 'lis_id', None),
            "patient_id": getattr(cve, 'patient_id', None),
            "patient_name": getattr(cve, 'patient_name', None),
            "test_item": getattr(cve, 'test_item', None),
            "critical_value": getattr(cve, 'critical_value', None),
            "result_value": getattr(cve, 'result_value', None),
            "unit": getattr(cve, 'unit', None),
            "report_time": self._serialize_datetime(getattr(cve, 'report_time', None)),
            "push_department": getattr(cve, 'push_department', None),
            "push_doctor": getattr(cve, 'push_doctor', None),
        }

    def _get_chain_dict(self, chain: CriticalValueChain) -> Dict[str, Any]:
        """将状态链转换为字典"""
        return {
            "chain_id": chain.chain_id,
            "patient_id": chain.patient_id,
            "patient_name": chain.patient_name,
            "current_state": chain.current_state.value if chain.current_state else None,
            "is_closed": chain.is_closed,
            "close_reason": chain.close_reason,
            "created_at": self._serialize_datetime(chain.created_at),
            "closed_at": self._serialize_datetime(chain.closed_at),
            "elapsed_minutes": round(chain.elapsed_minutes, 2) if chain.elapsed_minutes else None,
            "event_count": chain.get_event_count(),
            "push_department": self._get_critical_value_event_dict(chain).get("push_department"),
            "test_item": self._get_critical_value_event_dict(chain).get("test_item"),
        }

    def _create_summary_sheet(self, audit_result: AuditResult, summary_stats: Dict[str, Any]) -> None:
        """创建概览统计Sheet"""
        ws = self.workbook.create_sheet("概览统计")

        # 标题
        ws['A1'] = "危急值响应链审计报告 - 概览统计"
        self._style_title(ws['A1'])
        ws.merge_cells('A1:D1')

        # 导出时间
        ws['A2'] = f"导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ws['A3'] = ""

        # 基本统计
        row = 4
        ws[f'A{row}'] = "指标"
        ws[f'B{row}'] = "数值"
        self._style_header(ws[f'A{row}'])
        self._style_header(ws[f'B{row}'])

        stats_data = [
            ("总链数", audit_result.total_chains),
            ("已闭环", audit_result.closed_chains),
            ("未闭环", audit_result.unclosed_chains),
            ("超时链", audit_result.timeout_chains),
            ("严重超时链", audit_result.critical_timeout_chains),
            ("闭环率", f"{summary_stats.get('closure_rate', 0):.2f}%"),
            ("超时率", f"{summary_stats.get('timeout_rate', 0):.2f}%"),
            ("严重超时率", f"{summary_stats.get('critical_timeout_rate', 0):.2f}%"),
            ("平均总响应时间(分钟)", summary_stats.get('avg_total_duration_minutes', 0)),
        ]

        for i, (key, value) in enumerate(stats_data, start=row + 1):
            ws[f'A{i}'] = key
            ws[f'B{i}'] = value
            ws[f'A{i}'].border = self.BORDER_THIN
            ws[f'B{i}'].border = self.BORDER_THIN

        # 各环节平均响应时间
        avg_times = summary_stats.get('avg_response_times', {})
        if avg_times:
            row = len(stats_data) + 7
            ws[f'A{row}'] = "各环节平均响应时间(分钟)"
            self._style_title(ws[f'A{row}'])
            row += 1

            ws[f'A{row}'] = "环节"
            ws[f'B{row}'] = "平均时间(分钟)"
            self._style_header(ws[f'A{row}'])
            self._style_header(ws[f'B{row}'])

            transition_names = {
                "lis_to_nurse": "LIS推送 -> 护士确认",
                "nurse_to_doctor_notify": "护士确认 -> 医生通知",
                "nurse_to_doctor_handle": "护士确认 -> 医生处理",
                "doctor_notify_to_handle": "医生通知 -> 医生处理",
                "handle_to_close": "医生处理 -> 闭环",
            }

            for i, (key, value) in enumerate(avg_times.items(), start=row + 1):
                ws[f'A{i}'] = transition_names.get(key, key)
                ws[f'B{i}'] = value
                ws[f'A{i}'].border = self.BORDER_THIN
                ws[f'B{i}'].border = self.BORDER_THIN

        # 调整列宽
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 20

    def _create_timeout_sheet(self, audit_result: AuditResult) -> None:
        """创建超时链详情Sheet"""
        ws = self.workbook.create_sheet("超时链详情")

        # 标题
        ws['A1'] = "危急值响应链审计报告 - 超时链详情"
        self._style_title(ws['A1'])
        ws.merge_cells('A1:H1')

        # 表头
        headers = [
            "链ID", "患者姓名", "源状态", "目标状态",
            "时长(分钟)", "阈值(分钟)", "超时间(分钟)", "是否严重超时"
        ]
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col)
            cell.value = header
            self._style_header(cell)

        # 数据
        if audit_result.timeout_details:
            for row_idx, timeout in enumerate(audit_result.timeout_details, start=4):
                ws.cell(row=row_idx, column=1, value=timeout.chain_id)
                ws.cell(row=row_idx, column=2, value=timeout.patient_name)
                ws.cell(row=row_idx, column=3, value=timeout.source_state)
                ws.cell(row=row_idx, column=4, value=timeout.target_state)
                ws.cell(row=row_idx, column=5, value=timeout.duration_minutes)
                ws.cell(row=row_idx, column=6, value=timeout.threshold_minutes)
                ws.cell(row=row_idx, column=7, value=timeout.overtime_minutes)
                ws.cell(row=row_idx, column=8, value="是" if timeout.is_critical else "否")

                # 添加边框
                for col in range(1, 9):
                    ws.cell(row=row_idx, column=col).border = self.BORDER_THIN
        else:
            ws['A4'] = "无超时记录"
            ws.merge_cells('A4:H4')

        # 调整列宽
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 12
        ws.column_dimensions['C'].width = 18
        ws.column_dimensions['D'].width = 18
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 12
        ws.column_dimensions['G'].width = 12
        ws.column_dimensions['H'].width = 12

    def _create_unclosed_sheet(self, chains: List[CriticalValueChain], audit_result: AuditResult) -> None:
        """创建未闭环链Sheet"""
        ws = self.workbook.create_sheet("未闭环链")

        # 标题
        ws['A1'] = "危急值响应链审计报告 - 未闭环链"
        self._style_title(ws['A1'])
        ws.merge_cells('A1:G1')

        # 表头
        headers = [
            "链ID", "患者ID", "患者姓名", "当前状态",
            "开始时间", "持续时间(分钟)", "关联检验项目"
        ]
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col)
            cell.value = header
            self._style_header(cell)

        # 筛选未闭环链
        unclosed_chains = [c for c in chains if c.is_unclosed()]

        if unclosed_chains:
            for row_idx, chain in enumerate(unclosed_chains, start=4):
                cve_dict = self._get_critical_value_event_dict(chain)
                ws.cell(row=row_idx, column=1, value=chain.chain_id)
                ws.cell(row=row_idx, column=2, value=chain.patient_id)
                ws.cell(row=row_idx, column=3, value=chain.patient_name)
                ws.cell(row=row_idx, column=4, value=chain.current_state.value if chain.current_state else None)
                ws.cell(row=row_idx, column=5, value=self._serialize_datetime(chain.created_at))
                ws.cell(row=row_idx, column=6, value=round(chain.elapsed_minutes, 2) if chain.elapsed_minutes else None)
                ws.cell(row=row_idx, column=7, value=cve_dict.get("test_item"))

                # 添加边框
                for col in range(1, 8):
                    ws.cell(row=row_idx, column=col).border = self.BORDER_THIN
        else:
            ws['A4'] = "所有链均已闭环"
            ws.merge_cells('A4:G4')

        # 调整列宽
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 12
        ws.column_dimensions['D'].width = 20
        ws.column_dimensions['E'].width = 18
        ws.column_dimensions['F'].width = 15
        ws.column_dimensions['G'].width = 15

    def _create_department_sheet(self, dept_stats: Dict[str, Any]) -> None:
        """创建科室统计Sheet"""
        ws = self.workbook.create_sheet("科室统计")

        # 标题
        ws['A1'] = "危急值响应链审计报告 - 科室统计"
        self._style_title(ws['A1'])
        ws.merge_cells('A1:J1')

        # 表头
        headers = [
            "科室", "总数", "已闭环", "未闭环", "超时数",
            "严重超时数", "闭环率", "超时率", "严重超时率", "平均响应时间(分钟)"
        ]
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col)
            cell.value = header
            self._style_header(cell)

        # 数据
        departments = dept_stats.get("departments", [])
        if departments:
            for row_idx, dept in enumerate(departments, start=4):
                ws.cell(row=row_idx, column=1, value=dept.get("department", "未知科室"))
                ws.cell(row=row_idx, column=2, value=dept.get("total_count", 0))
                ws.cell(row=row_idx, column=3, value=dept.get("closed_count", 0))
                ws.cell(row=row_idx, column=4, value=dept.get("unclosed_count", 0))
                ws.cell(row=row_idx, column=5, value=dept.get("timeout_count", 0))
                ws.cell(row=row_idx, column=6, value=dept.get("critical_timeout_count", 0))
                ws.cell(row=row_idx, column=7, value=f"{dept.get('closure_rate', 0):.2f}%")
                ws.cell(row=row_idx, column=8, value=f"{dept.get('timeout_rate', 0):.2f}%")
                ws.cell(row=row_idx, column=9, value=f"{dept.get('critical_timeout_rate', 0):.2f}%")
                ws.cell(row=row_idx, column=10, value=dept.get("avg_duration_minutes", 0))

                # 添加边框
                for col in range(1, 11):
                    ws.cell(row=row_idx, column=col).border = self.BORDER_THIN
        else:
            ws['A4'] = "无科室统计数据"
            ws.merge_cells('A4:J4')

        # 调整列宽
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 8
        ws.column_dimensions['C'].width = 8
        ws.column_dimensions['D'].width = 8
        ws.column_dimensions['E'].width = 8
        ws.column_dimensions['F'].width = 10
        ws.column_dimensions['G'].width = 10
        ws.column_dimensions['H'].width = 10
        ws.column_dimensions['I'].width = 12
        ws.column_dimensions['J'].width = 18

    def _create_raw_data_sheet(self, chains: List[CriticalValueChain]) -> None:
        """创建原始数据Sheet"""
        ws = self.workbook.create_sheet("原始数据")

        # 标题
        ws['A1'] = "危急值响应链审计报告 - 原始数据"
        self._style_title(ws['A1'])
        ws.merge_cells('A1:M1')

        # 表头
        headers = [
            "链ID", "患者ID", "患者姓名", "当前状态", "是否闭环",
            "闭环原因", "开始时间", "结束时间", "持续时间(分钟)",
            "事件数量", "推送科室", "检验项目", "危急值"
        ]
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col)
            cell.value = header
            self._style_header(cell)

        # 数据
        if chains:
            for row_idx, chain in enumerate(chains, start=4):
                cve_dict = self._get_critical_value_event_dict(chain)
                ws.cell(row=row_idx, column=1, value=chain.chain_id)
                ws.cell(row=row_idx, column=2, value=chain.patient_id)
                ws.cell(row=row_idx, column=3, value=chain.patient_name)
                ws.cell(row=row_idx, column=4, value=chain.current_state.value if chain.current_state else None)
                ws.cell(row=row_idx, column=5, value="是" if chain.is_closed else "否")
                ws.cell(row=row_idx, column=6, value=chain.close_reason)
                ws.cell(row=row_idx, column=7, value=self._serialize_datetime(chain.created_at))
                ws.cell(row=row_idx, column=8, value=self._serialize_datetime(chain.closed_at))
                ws.cell(row=row_idx, column=9, value=round(chain.elapsed_minutes, 2) if chain.elapsed_minutes else None)
                ws.cell(row=row_idx, column=10, value=chain.get_event_count())
                ws.cell(row=row_idx, column=11, value=cve_dict.get("push_department"))
                ws.cell(row=row_idx, column=12, value=cve_dict.get("test_item"))
                ws.cell(row=row_idx, column=13, value=cve_dict.get("critical_value"))

                # 添加边框
                for col in range(1, 14):
                    ws.cell(row=row_idx, column=col).border = self.BORDER_THIN
        else:
            ws['A4'] = "无原始数据"
            ws.merge_cells('A4:M4')

        # 调整列宽
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 12
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 8
        ws.column_dimensions['F'].width = 20
        ws.column_dimensions['G'].width = 18
        ws.column_dimensions['H'].width = 18
        ws.column_dimensions['I'].width = 15
        ws.column_dimensions['J'].width = 10
        ws.column_dimensions['K'].width = 15
        ws.column_dimensions['L'].width = 15
        ws.column_dimensions['M'].width = 12

    def export_full_report(
        self,
        chains: List[CriticalValueChain],
        audit_result: AuditResult,
        department_stats: Optional[Dict[str, Any]] = None,
        summary_stats: Optional[Dict[str, Any]] = None,
        filepath: str = "audit_report.xlsx"
    ) -> bool:
        """
        导出完整报告为Excel

        Args:
            chains: 状态链列表
            audit_result: 审计结果
            department_stats: 科室统计（可选）
            summary_stats: 摘要统计（可选）
            filepath: 输出文件路径

        Returns:
            bool: 是否导出成功
        """
        try:
            # 创建各个Sheet
            self._create_summary_sheet(audit_result, summary_stats or {})
            self._create_timeout_sheet(audit_result)
            self._create_unclosed_sheet(chains, audit_result)
            if department_stats:
                self._create_department_sheet(department_stats)
            self._create_raw_data_sheet(chains)

            # 保存文件
            self.workbook.save(filepath)
            return True
        except Exception as e:
            print(f"导出Excel报告失败: {e}")
            return False


def export_audit_to_excel(
    chains: List[CriticalValueChain],
    audit_result: AuditResult,
    filepath: str = "audit_report.xlsx",
    **kwargs
) -> bool:
    """
    快捷函数：导出审计报告为Excel

    Args:
        chains: 状态链列表
        audit_result: 审计结果
        filepath: 输出文件路径
        **kwargs: 其他统计数据（department_stats, summary_stats等）

    Returns:
        bool: 是否导出成功
    """
    exporter = ExcelExporter()
    return exporter.export_full_report(
        chains=chains,
        audit_result=audit_result,
        filepath=filepath,
        **kwargs
    )
