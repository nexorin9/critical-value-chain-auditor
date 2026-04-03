"""
CLI报告生成器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

实现CLI格式的审计报告：表格展示异常链、按科室/超时类型筛选
支持彩色输出（超时标红）
"""

from typing import Any, Dict, List, Optional

try:
    from rich.console import Console
    from rich.table import Table
    from rich.text import Text
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

from ..auditor import Auditor, AuditResult, TimeoutInfo
from ..config import STATE_DESCRIPTIONS
from ..state_machine import CriticalValueChain


class CLIReporter:
    """CLI报告生成器"""

    def __init__(self, use_color: bool = True):
        """
        初始化CLI报告生成器

        Args:
            use_color: 是否使用彩色输出（默认True）
        """
        self.use_color = use_color and RICH_AVAILABLE
        self.console = Console(color_system="auto" if self.use_color else None) if RICH_AVAILABLE else None

    def format_chain_table(
        self,
        chains: List[CriticalValueChain],
        show_timeout_only: bool = False,
        department: Optional[str] = None
    ) -> str:
        """
        格式化输出异常链表格

        Args:
            chains: 状态链列表
            show_timeout_only: 是否仅显示超时链
            department: 按科室筛选（可选）

        Returns:
            str: 格式化的表格字符串
        """
        if not chains:
            return "无状态链数据"

        # 过滤链
        filtered_chains = chains

        if department:
            filtered_chains = [
                c for c in filtered_chains
                if hasattr(c.critical_value_event, 'push_department')
                and c.critical_value_event.push_department == department
            ]

        auditor = Auditor()
        timeout_chain_ids = set()

        if show_timeout_only:
            for chain in filtered_chains:
                timeouts = auditor.check_timeouts(chain)
                if any(t.is_timeout for t in timeouts):
                    timeout_chain_ids.add(chain.chain_id)
            filtered_chains = [c for c in filtered_chains if c.chain_id in timeout_chain_ids]

        if not filtered_chains:
            return "无符合条件的记录"

        # 使用Rich表格或简单文本表格
        if self.use_color and self.console:
            return self._format_rich_table(filtered_chains, auditor)
        else:
            return self._format_plain_table(filtered_chains, auditor)

    def _format_rich_table(
        self,
        chains: List[CriticalValueChain],
        auditor: Auditor
    ) -> str:
        """使用Rich库格式化表格"""
        from io import StringIO

        table = Table(title="危急值响应链异常列表", show_header=True, header_style="bold magenta")
        table.add_column("链ID", style="cyan", width=12)
        table.add_column("患者姓名", style="green", width=10)
        table.add_column("当前状态", style="yellow", width=12)
        table.add_column("闭环", style="blue", width=6)
        table.add_column("总时长(分钟)", justify="right", width=12)
        table.add_column("超时次数", justify="right", width=8)
        table.add_column("严重超时", justify="right", width=8)
        table.add_column("结论", style="white", width=20)

        for chain in chains:
            timeouts = auditor.check_timeouts(chain)
            timeout_count = sum(1 for t in timeouts if t.is_timeout)
            critical_count = sum(1 for t in timeouts if t.is_critical)

            total_duration = chain.elapsed_minutes
            duration_str = f"{total_duration:.1f}" if total_duration else "-"

            # 状态描述
            state_desc = STATE_DESCRIPTIONS.get(chain.current_state, chain.current_state.value)
            is_closed = "是" if chain.is_closed else "否"

            # 结论
            conclusion_parts = []
            if chain.is_closed:
                conclusion_parts.append("已闭环")
            else:
                conclusion_parts.append("未闭环")

            if critical_count > 0:
                conclusion_parts.append(f"严重超时{critical_count}次")
            elif timeout_count > 0:
                conclusion_parts.append(f"超时{timeout_count}次")
            else:
                conclusion_parts.append("正常")

            conclusion_str = "，".join(conclusion_parts)

            # 严重超时标红
            if critical_count > 0:
                conclusion_str = f"[red]{conclusion_str}[/red]"
            elif timeout_count > 0:
                conclusion_str = f"[yellow]{conclusion_str}[/yellow]"

            row_style = None
            if critical_count > 0:
                row_style = "red"
            elif timeout_count > 0:
                row_style = "yellow"

            table.add_row(
                chain.chain_id,
                chain.patient_name,
                state_desc,
                is_closed,
                duration_str,
                str(timeout_count),
                str(critical_count),
                Text.from_markup(conclusion_str),
                style=row_style
            )

        # 渲染到字符串
        string_io = StringIO()
        temp_console = Console(file=string_io, color_system="auto")
        temp_console.print(table)
        return string_io.getvalue()

    def _format_plain_table(
        self,
        chains: List[CriticalValueChain],
        auditor: Auditor
    ) -> str:
        """格式化纯文本表格"""
        lines = []
        lines.append("=" * 120)
        lines.append("危急值响应链异常列表")
        lines.append("=" * 120)

        # 表头
        header = f"{'链ID':<12} {'患者姓名':<10} {'当前状态':<12} {'闭环':<6} {'总时长(分钟)':<12} {'超时次数':<8} {'严重超时':<8} {'结论':<20}"
        lines.append(header)
        lines.append("-" * 120)

        for chain in chains:
            timeouts = auditor.check_timeouts(chain)
            timeout_count = sum(1 for t in timeouts if t.is_timeout)
            critical_count = sum(1 for t in timeouts if t.is_critical)

            total_duration = chain.elapsed_minutes
            duration_str = f"{total_duration:.1f}" if total_duration else "-"

            state_desc = STATE_DESCRIPTIONS.get(chain.current_state, chain.current_state.value)
            is_closed = "是" if chain.is_closed else "否"

            conclusion_parts = []
            if chain.is_closed:
                conclusion_parts.append("已闭环")
            else:
                conclusion_parts.append("未闭环")

            if critical_count > 0:
                conclusion_parts.append(f"严重超时{critical_count}次")
            elif timeout_count > 0:
                conclusion_parts.append(f"超时{timeout_count}次")
            else:
                conclusion_parts.append("正常")

            conclusion_str = "，".join(conclusion_parts)

            lines.append(
                f"{chain.chain_id:<12} {chain.patient_name:<10} {state_desc:<12} {is_closed:<6} "
                f"{duration_str:<12} {timeout_count:<8} {critical_count:<8} {conclusion_str:<20}"
            )

        lines.append("-" * 120)
        return "\n".join(lines)

    def format_department_stats(self, stats: Dict[str, Any]) -> str:
        """
        格式化输出科室统计

        Args:
            stats: 科室统计数据（来自 Auditor.stats_by_department）

        Returns:
            str: 格式化的科室统计字符串
        """
        if not stats or "departments" not in stats:
            return "无科室统计数据"

        departments = stats.get("departments", [])
        if not departments:
            return "无科室统计数据"

        if self.use_color and self.console:
            return self._format_rich_department_stats(stats)
        else:
            return self._format_plain_department_stats(stats)

    def _format_rich_department_stats(self, stats: Dict[str, Any]) -> str:
        """使用Rich库格式化科室统计"""
        from io import StringIO

        departments = stats.get("departments", [])
        total_depts = stats.get("total_departments", len(departments))

        table = Table(title=f"科室统计（共 {total_depts} 个科室）", show_header=True, header_style="bold magenta")
        table.add_column("科室", style="cyan", width=15)
        table.add_column("总数", justify="right", width=8)
        table.add_column("闭环数", justify="right", width=8)
        table.add_column("未闭环", justify="right", width=8)
        table.add_column("闭环率", justify="right", width=10)
        table.add_column("超时数", justify="right", width=8)
        table.add_column("严重超时", justify="right", width=10)
        table.add_column("超时率", justify="right", width=10)
        table.add_column("平均时长(分钟)", justify="right", width=14)

        for dept in departments:
            dept_name = dept.get("department", "未知科室")
            total = dept.get("total_count", 0)
            closed = dept.get("closed_count", 0)
            unclosed = dept.get("unclosed_count", 0)
            closure_rate = dept.get("closure_rate", 0.0)
            timeout_count = dept.get("timeout_count", 0)
            critical_count = dept.get("critical_timeout_count", 0)
            timeout_rate = dept.get("timeout_rate", 0.0)
            avg_duration = dept.get("avg_duration_minutes", 0.0)

            closure_rate_str = f"{closure_rate:.1f}%"
            timeout_rate_str = f"{timeout_rate:.1f}%"
            avg_duration_str = f"{avg_duration:.1f}"

            # 超时率标红
            if timeout_rate >= 50:
                timeout_rate_str = f"[red]{timeout_rate_str}[/red]"
            elif timeout_rate >= 20:
                timeout_rate_str = f"[yellow]{timeout_rate_str}[/yellow]"

            row_style = None
            if timeout_rate >= 50:
                row_style = "red"
            elif timeout_rate >= 20:
                row_style = "yellow"

            table.add_row(
                dept_name,
                str(total),
                str(closed),
                str(unclosed),
                closure_rate_str,
                str(timeout_count),
                str(critical_count),
                Text.from_markup(timeout_rate_str),
                avg_duration_str,
                style=row_style
            )

        string_io = StringIO()
        temp_console = Console(file=string_io, color_system="auto")
        temp_console.print(table)
        return string_io.getvalue()

    def _format_plain_department_stats(self, stats: Dict[str, Any]) -> str:
        """格式化纯文本科室统计"""
        lines = []
        departments = stats.get("departments", [])
        total_depts = stats.get("total_departments", len(departments))

        lines.append("=" * 130)
        lines.append(f"科室统计（共 {total_depts} 个科室）")
        lines.append("=" * 130)

        header = (f"{'科室':<15} {'总数':>8} {'闭环数':>8} {'未闭环':>8} {'闭环率':>10} "
                  f"{'超时数':>8} {'严重超时':>10} {'超时率':>10} {'平均时长(分钟)':>14}")
        lines.append(header)
        lines.append("-" * 130)

        for dept in departments:
            dept_name = dept.get("department", "未知科室")
            total = dept.get("total_count", 0)
            closed = dept.get("closed_count", 0)
            unclosed = dept.get("unclosed_count", 0)
            closure_rate = dept.get("closure_rate", 0.0)
            timeout_count = dept.get("timeout_count", 0)
            critical_count = dept.get("critical_timeout_count", 0)
            timeout_rate = dept.get("timeout_rate", 0.0)
            avg_duration = dept.get("avg_duration_minutes", 0.0)

            lines.append(
                f"{dept_name:<15} {total:>8} {closed:>8} {unclosed:>8} {closure_rate:>9.1f}% "
                f"{timeout_count:>8} {critical_count:>10} {timeout_rate:>9.1f}% {avg_duration:>14.1f}"
            )

        lines.append("-" * 130)
        return "\n".join(lines)

    def format_summary(self, stats: Dict[str, Any]) -> str:
        """
        格式化输出整体摘要

        Args:
            stats: 整体统计数据（来自 Auditor.stats_summary）

        Returns:
            str: 格式化的整体摘要字符串
        """
        if not stats:
            return "无统计数据"

        if self.use_color and self.console:
            return self._format_rich_summary(stats)
        else:
            return self._format_plain_summary(stats)

    def _format_rich_summary(self, stats: Dict[str, Any]) -> str:
        """使用Rich库格式化整体摘要"""
        from io import StringIO

        total_chains = stats.get("total_chains", 0)
        closed_chains = stats.get("closed_chains", 0)
        unclosed_chains = stats.get("unclosed_chains", 0)
        closure_rate = stats.get("closure_rate", 0.0)
        timeout_chains = stats.get("timeout_chains", 0)
        timeout_rate = stats.get("timeout_rate", 0.0)
        critical_chains = stats.get("critical_timeout_chains", 0)
        critical_rate = stats.get("critical_timeout_rate", 0.0)
        avg_duration = stats.get("avg_total_duration_minutes", 0.0)
        avg_response_times = stats.get("avg_response_times", {})

        # 响应时间指标
        lis_to_nurse = avg_response_times.get("lis_to_nurse", 0)
        nurse_to_handle = avg_response_times.get("nurse_to_doctor_handle", 0)

        lines = []
        lines.append("")
        lines.append("[bold cyan]========== 审计整体摘要 ==========[/bold cyan]")
        lines.append("")

        # 概览面板
        overview_grid = [
            ["总链数", str(total_chains)],
            ["已闭环", f"{closed_chains} ({closure_rate:.1f}%)"],
            ["未闭环", str(unclosed_chains)],
            ["超时链数", f"[yellow]{timeout_chains}[/yellow] ({timeout_rate:.1f}%)"],
            ["严重超时链数", f"[red]{critical_chains}[/red] ({critical_rate:.1f}%)"],
            ["平均总时长", f"{avg_duration:.1f} 分钟"],
        ]

        for key, value in overview_grid:
            lines.append(f"  [bold]{key}:[/bold] {value}")

        lines.append("")
        lines.append("[bold cyan]---------- 环节平均响应时间 ----------[/bold cyan]")
        lines.append(f"  LIS推送 → 护士确认: {lis_to_nurse:.1f} 分钟")
        lines.append(f"  护士确认 → 医生处理: {nurse_to_handle:.1f} 分钟")

        string_io = StringIO()
        temp_console = Console(file=string_io, color_system="auto")
        for line in lines:
            temp_console.print(Text.from_markup(line))
        return string_io.getvalue()

    def _format_plain_summary(self, stats: Dict[str, Any]) -> str:
        """格式化纯文本整体摘要"""
        total_chains = stats.get("total_chains", 0)
        closed_chains = stats.get("closed_chains", 0)
        unclosed_chains = stats.get("unclosed_chains", 0)
        closure_rate = stats.get("closure_rate", 0.0)
        timeout_chains = stats.get("timeout_chains", 0)
        timeout_rate = stats.get("timeout_rate", 0.0)
        critical_chains = stats.get("critical_timeout_chains", 0)
        critical_rate = stats.get("critical_timeout_rate", 0.0)
        avg_duration = stats.get("avg_total_duration_minutes", 0.0)
        avg_response_times = stats.get("avg_response_times", {})

        lis_to_nurse = avg_response_times.get("lis_to_nurse", 0)
        nurse_to_handle = avg_response_times.get("nurse_to_doctor_handle", 0)

        lines = []
        lines.append("")
        lines.append("========== 审计整体摘要 ==========")
        lines.append("")
        lines.append(f"  总链数: {total_chains}")
        lines.append(f"  已闭环: {closed_chains} ({closure_rate:.1f}%)")
        lines.append(f"  未闭环: {unclosed_chains}")
        lines.append(f"  超时链数: {timeout_chains} ({timeout_rate:.1f}%)")
        lines.append(f"  严重超时链数: {critical_chains} ({critical_rate:.1f}%)")
        lines.append(f"  平均总时长: {avg_duration:.1f} 分钟")
        lines.append("")
        lines.append("---------- 环节平均响应时间 ----------")
        lines.append(f"  LIS推送 → 护士确认: {lis_to_nurse:.1f} 分钟")
        lines.append(f"  护士确认 → 医生处理: {nurse_to_handle:.1f} 分钟")

        return "\n".join(lines)

    def format_timeout_details(self, timeout_infos: List[TimeoutInfo]) -> str:
        """
        格式化超时详情列表

        Args:
            timeout_infos: 超时信息列表

        Returns:
            str: 格式化的超时详情字符串
        """
        if not timeout_infos:
            return "无超时记录"

        if self.use_color and self.console:
            return self._format_rich_timeout_details(timeout_infos)
        else:
            return self._format_plain_timeout_details(timeout_infos)

    def _format_rich_timeout_details(self, timeout_infos: List[TimeoutInfo]) -> str:
        """使用Rich库格式化超时详情"""
        from io import StringIO

        table = Table(title="超时详情", show_header=True, header_style="bold red")
        table.add_column("链ID", style="cyan", width=12)
        table.add_column("患者姓名", style="green", width=10)
        table.add_column("转换", style="yellow", width=25)
        table.add_column("时长(分钟)", justify="right", width=10)
        table.add_column("阈值", justify="right", width=8)
        table.add_column("超时(分钟)", justify="right", width=10)
        table.add_column("级别", width=8)

        for t in timeout_infos:
            transition = f"{t.source_state} → {t.target_state}"
            duration_str = f"{t.duration_minutes:.1f}"
            threshold_str = f"{t.threshold_minutes:.0f}"
            overtime_str = f"+{t.overtime_minutes:.1f}"

            level = "严重" if t.is_critical else "超时"
            level_style = "red" if t.is_critical else "yellow"

            table.add_row(
                t.chain_id,
                t.patient_name,
                transition,
                duration_str,
                threshold_str,
                Text.from_markup(f"[{level_style}]{overtime_str}[/{level_style}]"),
                Text.from_markup(f"[{level_style}]{level}[/{level_style}]"),
                style=level_style
            )

        string_io = StringIO()
        temp_console = Console(file=string_io, color_system="auto")
        temp_console.print(table)
        return string_io.getvalue()

    def _format_plain_timeout_details(self, timeout_infos: List[TimeoutInfo]) -> str:
        """格式化纯文本超时详情"""
        lines = []
        lines.append("=" * 110)
        lines.append("超时详情")
        lines.append("=" * 110)

        header = f"{'链ID':<12} {'患者姓名':<10} {'转换':<25} {'时长(分钟)':<10} {'阈值':<8} {'超时(分钟)':<10} {'级别':<8}"
        lines.append(header)
        lines.append("-" * 110)

        for t in timeout_infos:
            transition = f"{t.source_state} → {t.target_state}"
            level = "严重" if t.is_critical else "超时"

            lines.append(
                f"{t.chain_id:<12} {t.patient_name:<10} {transition:<25} "
                f"{t.duration_minutes:>10.1f} {t.threshold_minutes:>8.0f} "
                f"{t.overtime_minutes:>+10.1f} {level:<8}"
            )

        lines.append("-" * 110)
        return "\n".join(lines)

    def print_audit_report(
        self,
        audit_result: AuditResult,
        show_chains: bool = True,
        show_summary: bool = True,
        show_timeouts: bool = True,
        show_department_stats: bool = False,
        department_stats: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        打印完整审计报告

        Args:
            audit_result: 审计结果
            show_chains: 是否显示链详情
            show_summary: 是否显示摘要
            show_timeouts: 是否显示超时详情
            show_department_stats: 是否显示科室统计
            department_stats: 科室统计数据（可选）
        """
        if not self.use_color:
            print("\n" + "=" * 80)
            print("危急值响应链审计报告")
            print("=" * 80)
        else:
            print("\n[bold cyan]========================================[/bold cyan]")
            print("[bold cyan]   危急值响应链审计报告[/bold cyan]")
            print("[bold cyan]========================================[/bold cyan]")

        # 整体摘要
        if show_summary:
            # 手动计算摘要
            summary_data = {
                "total_chains": audit_result.total_chains,
                "closed_chains": audit_result.closed_chains,
                "unclosed_chains": audit_result.unclosed_chains,
                "timeout_chains": audit_result.timeout_chains,
                "critical_timeout_chains": audit_result.critical_timeout_chains,
            }
            if audit_result.total_chains > 0:
                summary_data["closure_rate"] = audit_result.closed_chains / audit_result.total_chains * 100
                summary_data["timeout_rate"] = audit_result.timeout_chains / audit_result.total_chains * 100
                summary_data["critical_timeout_rate"] = audit_result.critical_timeout_chains / audit_result.total_chains * 100
            else:
                summary_data["closure_rate"] = 0.0
                summary_data["timeout_rate"] = 0.0
                summary_data["critical_timeout_rate"] = 0.0
            summary_data["avg_total_duration_minutes"] = 0.0
            summary_data["avg_response_times"] = {}

            print(self.format_summary(summary_data))

        # 超时详情
        if show_timeouts and audit_result.timeout_details:
            print(self.format_timeout_details(audit_result.timeout_details))

        # 链详情（从结论中提取）
        if show_chains and audit_result.conclusions:
            print(self.format_chain_table([]))  # 空列表，因为没有chains对象

        # 科室统计
        if show_department_stats and department_stats:
            print(self.format_department_stats(department_stats))

        print("")


def print_audit_report(
    audit_result: AuditResult,
    show_timeouts: bool = True,
    show_summary: bool = True
) -> None:
    """
    快捷函数：打印完整审计报告（使用默认设置）

    Args:
        audit_result: 审计结果
        show_timeouts: 是否显示超时详情
        show_summary: 是否显示摘要
    """
    reporter = CLIReporter(use_color=True)
    reporter.print_audit_report(
        audit_result,
        show_chains=False,
        show_summary=show_summary,
        show_timeouts=show_timeouts
    )
