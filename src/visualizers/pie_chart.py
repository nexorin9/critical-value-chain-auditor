"""
饼图生成器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

生成超时类型分布、闭环状态分布、科室占比等饼图
"""

from typing import Any, Dict, List

import plotly.graph_objects as go
from plotly.subplots import make_subplots


class PieChartGenerator:
    """饼图生成器"""

    @staticmethod
    def generate_timeout_type_distribution(timeout_details: List[Any]) -> go.Figure:
        """
        生成超时类型分布饼图

        Args:
            timeout_details: 超时详情列表（来自 AuditResult.timeout_details）

        Returns:
            plotly.graph_objects.Figure: 超时类型分布饼图
        """
        if not timeout_details:
            fig = go.Figure()
            fig.add_annotation(text="暂无超时数据", showarrow=False)
            return fig

        # 按状态转换类型统计
        transition_counts: Dict[str, int] = {}

        for timeout in timeout_details:
            transition = f"{timeout.source_state} → {timeout.target_state}"
            transition_counts[transition] = transition_counts.get(transition, 0) + 1

        if not transition_counts:
            fig = go.Figure()
            fig.add_annotation(text="暂无超时数据", showarrow=False)
            return fig

        labels = list(transition_counts.keys())
        values = list(transition_counts.values())

        fig = go.Figure()

        fig.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                textinfo="label+percent",
                textposition="outside",
                textfont=dict(size=11),
                marker=dict(
                    colors=["#4C78A8", "#57B559", "#F58518", "#E45756", "#72B7F2", "#9EC5FE"]
                ),
                hole=0.4
            )
        )

        fig.update_layout(
            title="超时类型分布",
            height=500,
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=-0.2,
                xanchor="center",
                x=0.5
            )
        )

        return fig

    @staticmethod
    def generate_closure_status_distribution(audit_result: Any) -> go.Figure:
        """
        生成闭环状态分布饼图

        Args:
            audit_result: 审计结果（来自 Auditor.audit_chains）

        Returns:
            plotly.graph_objects.Figure: 闭环状态分布图
        """
        total = audit_result.total_chains
        closed = audit_result.closed_chains
        unclosed = audit_result.unclosed_chains

        if total == 0:
            fig = go.Figure()
            fig.add_annotation(text="暂无数据", showarrow=False)
            return fig

        labels = ["已闭环", "未闭环"]
        values = [closed, unclosed]
        colors = ["#57B559", "#E45756"]

        fig = go.Figure()

        fig.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                textinfo="label+value+percent",
                textposition="outside",
                textfont=dict(size=12),
                marker=dict(colors=colors),
                hole=0.4
            )
        )

        fig.update_layout(
            title=f"闭环状态分布（总数: {total}）",
            height=450,
            showlegend=True
        )

        return fig

    @staticmethod
    def generate_severity_distribution(timeout_details: List[Any]) -> go.Figure:
        """
        生成超时严重程度分布饼图

        Args:
            timeout_details: 超时详情列表

        Returns:
            plotly.graph_objects.Figure: 严重程度分布图
        """
        if not timeout_details:
            fig = go.Figure()
            fig.add_annotation(text="暂无超时数据", showarrow=False)
            return fig

        # 分类统计
        normal_timeout = 0
        critical_timeout = 0

        for timeout in timeout_details:
            if timeout.is_critical:
                critical_timeout += 1
            elif timeout.is_timeout:
                normal_timeout += 1

        if normal_timeout == 0 and critical_timeout == 0:
            fig = go.Figure()
            fig.add_annotation(text="暂无超时数据", showarrow=False)
            return fig

        labels = ["普通超时", "严重超时"]
        values = [normal_timeout, critical_timeout]
        colors = ["#F58518", "#E45756"]

        fig = go.Figure()

        fig.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                textinfo="label+value+percent",
                textposition="outside",
                textfont=dict(size=12),
                marker=dict(colors=colors),
                hole=0.4
            )
        )

        fig.update_layout(
            title="超时严重程度分布",
            height=450,
            showlegend=True
        )

        return fig

    @staticmethod
    def generate_department_distribution(dept_stats: Dict[str, Any]) -> go.Figure:
        """
        生成科室危急值占比饼图

        Args:
            dept_stats: 科室统计数据

        Returns:
            plotly.graph_objects.Figure: 科室占比图
        """
        departments = dept_stats.get("departments", [])

        if not departments:
            fig = go.Figure()
            fig.add_annotation(text="暂无科室数据", showarrow=False)
            return fig

        # 按总数排序取前10
        sorted_depts = sorted(departments, key=lambda x: x["total_count"], reverse=True)[:10]

        labels = [d["department"] for d in sorted_depts]
        values = [d["total_count"] for d in sorted_depts]

        fig = go.Figure()

        fig.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                textinfo="label+percent",
                textposition="outside",
                textfont=dict(size=10),
                marker=dict(
                    colors=[
                        "#4C78A8", "#57B559", "#F58518", "#E45756", "#72B7F2",
                        "#9EC5FE", "#C6CDF3", "#D4A574", "#8DD3C7", "#B3B3B3"
                    ]
                ),
                hole=0.4
            )
        )

        fig.update_layout(
            title="科室危急值占比（Top 10）",
            height=500,
            showlegend=True,
            legend=dict(
                orientation="v",
                yanchor="middle",
                y=0.5,
                xanchor="left",
                x=1.05
            )
        )

        return fig

    @staticmethod
    def generate_test_type_distribution(test_type_stats: Dict[str, Any],
                                       top_n: int = 8) -> go.Figure:
        """
        生成检验项目类型占比饼图

        Args:
            test_type_stats: 检验项目类型统计数据
            top_n: 显示前N个类型

        Returns:
            plotly.graph_objects.Figure: 检验项目占比图
        """
        test_types = test_type_stats.get("test_types", [])

        if not test_types:
            fig = go.Figure()
            fig.add_annotation(text="暂无检验项目数据", showarrow=False)
            return fig

        # 取前N个，其余归为"其他"
        top_types = test_types[:top_n]
        other_count = sum(t["total_count"] for t in test_types[top_n:])

        labels = [t["test_item"] for t in top_types]
        values = [t["total_count"] for t in top_types]

        if other_count > 0:
            labels.append("其他")
            values.append(other_count)

        fig = go.Figure()

        fig.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                textinfo="label+percent",
                textposition="outside",
                textfont=dict(size=10),
                marker=dict(
                    colors=[
                        "#4C78A8", "#57B559", "#F58518", "#E45756", "#72B7F2",
                        "#9EC5FE", "#C6CDF3", "#D4A574", "#8DD3C7"
                    ]
                ),
                hole=0.4
            )
        )

        fig.update_layout(
            title=f"检验项目类型占比（Top {top_n}）",
            height=500,
            showlegend=True,
            legend=dict(
                orientation="v",
                yanchor="middle",
                y=0.5,
                xanchor="left",
                x=1.05
            )
        )

        return fig

    @staticmethod
    def generate_time_period_distribution(time_period_stats: Dict[str, Any]) -> go.Figure:
        """
        生成时段分布饼图

        Args:
            time_period_stats: 时段统计数据

        Returns:
            plotly.graph_objects.Figure: 时段分布图
        """
        periods = time_period_stats.get("periods", [])

        if not periods:
            fig = go.Figure()
            fig.add_annotation(text="暂无时段数据", showarrow=False)
            return fig

        labels = [p["period"] for p in periods]
        values = [p["total_count"] for p in periods]

        fig = go.Figure()

        fig.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                textinfo="label+value+percent",
                textposition="outside",
                textfont=dict(size=11),
                marker=dict(
                    colors=["#4C78A8", "#F58518", "#9EC5FE"]
                ),
                hole=0.4
            )
        )

        fig.update_layout(
            title="时段分布",
            height=450,
            showlegend=True
        )

        return fig

    @staticmethod
    def generate_summary_pie_charts(audit_result: Any,
                                   dept_stats: Dict[str, Any]) -> go.Figure:
        """
        生成综合汇总饼图（多子图）

        Args:
            audit_result: 审计结果
            dept_stats: 科室统计数据

        Returns:
            plotly.graph_objects.Figure: 综合饼图
        """
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=(
                "闭环状态分布",
                "超时严重程度",
                "科室分布（Top 5）",
                "超时类型分布"
            ),
            specs=[
                [{"type": "pie"}, {"type": "pie"}],
                [{"type": "pie"}, {"type": "pie"}]
            ]
        )

        # 图1：闭环状态
        fig.add_trace(
            go.Pie(
                labels=["已闭环", "未闭环"],
                values=[audit_result.closed_chains, audit_result.unclosed_chains],
                textinfo="label+percent",
                marker=dict(colors=["#57B559", "#E45756"]),
                hole=0.4
            ),
            row=1, col=1
        )

        # 图2：超时严重程度
        timeout_counts = {"普通超时": 0, "严重超时": 0}
        for timeout in audit_result.timeout_details:
            if timeout.is_critical:
                timeout_counts["严重超时"] += 1
            elif timeout.is_timeout:
                timeout_counts["普通超时"] += 1

        fig.add_trace(
            go.Pie(
                labels=list(timeout_counts.keys()),
                values=list(timeout_counts.values()),
                textinfo="label+percent",
                marker=dict(colors=["#F58518", "#E45756"]),
                hole=0.4
            ),
            row=1, col=2
        )

        # 图3：科室分布
        departments = dept_stats.get("departments", [])
        sorted_depts = sorted(departments, key=lambda x: x["total_count"], reverse=True)[:5]
        fig.add_trace(
            go.Pie(
                labels=[d["department"] for d in sorted_depts],
                values=[d["total_count"] for d in sorted_depts],
                textinfo="label+percent",
                marker=dict(
                    colors=["#4C78A8", "#57B559", "#F58518", "#E45756", "#72B7F2"]
                ),
                hole=0.4
            ),
            row=2, col=1
        )

        # 图4：超时类型
        transition_counts: Dict[str, int] = {}
        for timeout in audit_result.timeout_details:
            transition = f"{timeout.source_state}→{timeout.target_state}"
            transition_counts[transition] = transition_counts.get(transition, 0) + 1

        fig.add_trace(
            go.Pie(
                labels=list(transition_counts.keys()),
                values=list(transition_counts.values()),
                textinfo="label+percent",
                hole=0.4
            ),
            row=2, col=2
        )

        fig.update_layout(
            title_text="危急值响应链审计综合统计",
            height=800,
            showlegend=False
        )

        return fig
