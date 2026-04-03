"""
柱状图生成器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

生成科室统计、闭环率对比、超时率对比等柱状图
"""

from typing import Any, Dict

import plotly.graph_objects as go
from plotly.subplots import make_subplots


class BarChartGenerator:
    """柱状图生成器"""

    @staticmethod
    def generate_department_stats_chart(dept_stats: Dict[str, Any]) -> go.Figure:
        """
        生成科室统计柱状图

        Args:
            dept_stats: 科室统计数据（来自 Auditor.stats_by_department）

        Returns:
            plotly.graph_objects.Figure: 科室统计柱状图
        """
        departments = dept_stats.get("departments", [])

        if not departments:
            fig = go.Figure()
            fig.add_annotation(text="暂无科室统计数据", showarrow=False)
            return fig

        # 提取数据
        dept_names = [d["department"] for d in departments]
        closed_counts = [d["closed_count"] for d in departments]
        timeout_counts = [d["timeout_count"] for d in departments]
        critical_counts = [d["critical_timeout_count"] for d in departments]

        # 创建子图
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=(
                "各科室危急值数量",
                "各科室闭环情况",
                "各科室超时情况",
                "各科室平均处理时长(分钟)"
            ),
            specs=[[{"type": "bar"}, {"type": "bar"}],
                   [{"type": "bar"}, {"type": "bar"}]]
        )

        # 图1：各科室危急值总数
        fig.add_trace(
            go.Bar(
                x=dept_names,
                y=[d["total_count"] for d in departments],
                name="总数",
                marker_color="#4C78A8",
                text=[d["total_count"] for d in departments],
                textposition="outside"
            ),
            row=1, col=1
        )

        # 图2：各科室闭环情况
        fig.add_trace(
            go.Bar(
                x=dept_names,
                y=closed_counts,
                name="已闭环",
                marker_color="#57B559",
                text=closed_counts,
                textposition="outside"
            ),
            row=1, col=2
        )
        fig.add_trace(
            go.Bar(
                x=dept_names,
                y=[d["unclosed_count"] for d in departments],
                name="未闭环",
                marker_color="#E45756",
                text=[d["unclosed_count"] for d in departments],
                textposition="outside"
            ),
            row=1, col=2
        )

        # 图3：各科室超时情况
        fig.add_trace(
            go.Bar(
                x=dept_names,
                y=timeout_counts,
                name="超时",
                marker_color="#F58518",
                text=timeout_counts,
                textposition="outside"
            ),
            row=2, col=1
        )
        fig.add_trace(
            go.Bar(
                x=dept_names,
                y=critical_counts,
                name="严重超时",
                marker_color="#E45756",
                text=critical_counts,
                textposition="outside"
            ),
            row=2, col=1
        )

        # 图4：各科室平均处理时长
        avg_durations = [d.get("avg_duration_minutes", 0) for d in departments]
        fig.add_trace(
            go.Bar(
                x=dept_names,
                y=avg_durations,
                name="平均时长(分钟)",
                marker_color="#72B7F2",
                text=[f"{d:.1f}" for d in avg_durations],
                textposition="outside"
            ),
            row=2, col=2
        )

        # 更新布局
        fig.update_layout(
            title_text="科室危急值响应统计",
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            ),
            height=800,
            barmode="group"
        )

        # 更新轴标签
        fig.update_xaxes(title_text="科室", tickangle=45, row=1, col=1)
        fig.update_xaxes(title_text="科室", tickangle=45, row=1, col=2)
        fig.update_xaxes(title_text="科室", tickangle=45, row=2, col=1)
        fig.update_xaxes(title_text="科室", tickangle=45, row=2, col=2)

        return fig

    @staticmethod
    def generate_closure_rate_chart(dept_stats: Dict[str, Any]) -> go.Figure:
        """
        生成科室闭环率对比柱状图

        Args:
            dept_stats: 科室统计数据

        Returns:
            plotly.graph_objects.Figure: 闭环率对比图
        """
        departments = dept_stats.get("departments", [])

        if not departments:
            fig = go.Figure()
            fig.add_annotation(text="暂无科室统计数据", showarrow=False)
            return fig

        # 按闭环率排序
        sorted_depts = sorted(departments, key=lambda x: x.get("closure_rate", 0), reverse=True)

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                x=[d["department"] for d in sorted_depts],
                y=[d.get("closure_rate", 0) for d in sorted_depts],
                marker_color=[
                    "#57B559" if r >= 90 else "#F58518" if r >= 70 else "#E45756"
                    for r in [d.get("closure_rate", 0) for d in sorted_depts]
                ],
                text=[f"{r:.1f}%" for r in [d.get("closure_rate", 0) for d in sorted_depts]],
                textposition="outside",
                name="闭环率"
            )
        )

        fig.update_layout(
            title="科室闭环率对比（%）",
            yaxis_title="闭环率（%）",
            xaxis_title="科室",
            yaxis_range=[0, 105],
            height=500
        )

        fig.update_xaxes(tickangle=45)

        return fig

    @staticmethod
    def generate_timeout_rate_chart(dept_stats: Dict[str, Any]) -> go.Figure:
        """
        生成科室超时率对比柱状图

        Args:
            dept_stats: 科室统计数据

        Returns:
            plotly.graph_objects.Figure: 超时率对比图
        """
        departments = dept_stats.get("departments", [])

        if not departments:
            fig = go.Figure()
            fig.add_annotation(text="暂无科室统计数据", showarrow=False)
            return fig

        # 按超时率排序
        sorted_depts = sorted(departments, key=lambda x: x.get("timeout_rate", 0), reverse=True)

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                x=[d["department"] for d in sorted_depts],
                y=[d.get("timeout_rate", 0) for d in sorted_depts],
                marker_color=[
                    "#E45756" if r >= 30 else "#F58518" if r >= 15 else "#57B559"
                    for r in [d.get("timeout_rate", 0) for d in sorted_depts]
                ],
                text=[f"{r:.1f}%" for r in [d.get("timeout_rate", 0) for d in sorted_depts]],
                textposition="outside",
                name="超时率"
            )
        )

        fig.update_layout(
            title="科室超时率对比（%）",
            yaxis_title="超时率（%）",
            xaxis_title="科室",
            yaxis_range=[0, max([d.get("timeout_rate", 0) for d in sorted_depts] or [100]) * 1.2],
            height=500
        )

        fig.update_xaxes(tickangle=45)

        return fig

    @staticmethod
    def generate_time_period_chart(time_period_stats: Dict[str, Any]) -> go.Figure:
        """
        生成时段统计柱状图

        Args:
            time_period_stats: 时段统计数据（来自 Auditor.stats_by_time_period）

        Returns:
            plotly.graph_objects.Figure: 时段统计图
        """
        periods = time_period_stats.get("periods", [])

        if not periods:
            fig = go.Figure()
            fig.add_annotation(text="暂无时段统计数据", showarrow=False)
            return fig

        period_names = [p["period"] for p in periods]
        total_counts = [p["total_count"] for p in periods]
        timeout_counts = [p["timeout_count"] for p in periods]
        critical_counts = [p["critical_timeout_count"] for p in periods]

        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=("各时段危急值数量", "各时段超时情况"),
            specs=[[{"type": "bar"}, {"type": "bar"}]]
        )

        # 左图：各时段危急值数量
        fig.add_trace(
            go.Bar(
                x=period_names,
                y=total_counts,
                marker_color="#4C78A8",
                text=total_counts,
                textposition="outside",
                name="总数"
            ),
            row=1, col=1
        )

        # 右图：各时段超时情况
        fig.add_trace(
            go.Bar(
                x=period_names,
                y=timeout_counts,
                marker_color="#F58518",
                text=timeout_counts,
                textposition="outside",
                name="超时"
            ),
            row=1, col=2
        )
        fig.add_trace(
            go.Bar(
                x=period_names,
                y=critical_counts,
                marker_color="#E45756",
                text=critical_counts,
                textposition="outside",
                name="严重超时"
            ),
            row=1, col=2
        )

        fig.update_layout(
            title="时段危急值响应统计",
            showlegend=True,
            height=450
        )

        return fig

    @staticmethod
    def generate_test_type_chart(test_type_stats: Dict[str, Any], top_n: int = 10) -> go.Figure:
        """
        生成检验项目类型统计柱状图

        Args:
            test_type_stats: 检验项目类型统计数据（来自 Auditor.stats_by_test_type）
            top_n: 显示前N个检验项目

        Returns:
            plotly.graph_objects.Figure: 检验项目统计图
        """
        test_types = test_type_stats.get("test_types", [])

        if not test_types:
            fig = go.Figure()
            fig.add_annotation(text="暂无检验项目统计数据", showarrow=False)
            return fig

        # 取前N个
        top_types = test_types[:top_n]

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                x=[t["test_item"] for t in top_types],
                y=[t["total_count"] for t in top_types],
                marker_color="#4C78A8",
                text=[t["total_count"] for t in top_types],
                textposition="outside",
                name="总数"
            )
        )

        fig.update_layout(
            title=f"检验项目类型统计（Top {top_n}）",
            xaxis_title="检验项目",
            yaxis_title="数量",
            height=500
        )

        fig.update_xaxes(tickangle=45)

        return fig

    @staticmethod
    def generate_doctor_stats_chart(doctor_stats: Dict[str, Any], top_n: int = 15) -> go.Figure:
        """
        生成医生处理统计柱状图

        Args:
            doctor_stats: 医生统计数据（来自 Auditor.stats_by_doctor）
            top_n: 显示前N个医生

        Returns:
            plotly.graph_objects.Figure: 医生统计图
        """
        doctors = doctor_stats.get("doctors", [])

        if not doctors:
            fig = go.Figure()
            fig.add_annotation(text="暂无医生统计数据", showarrow=False)
            return fig

        # 取前N个
        top_doctors = doctors[:top_n]

        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=("医生处理数量", "平均处理时长"),
            specs=[[{"type": "bar"}, {"type": "bar"}]]
        )

        # 左图：处理数量
        doctor_labels = [f"{d['doctor_id']}<br>{d['doctor_name']}" for d in top_doctors]
        fig.add_trace(
            go.Bar(
                x=doctor_labels,
                y=[d["total_handled"] for d in top_doctors],
                marker_color="#4C78A8",
                text=[d["total_handled"] for d in top_doctors],
                textposition="outside",
                name="处理数量"
            ),
            row=1, col=1
        )

        # 右图：平均处理时长
        fig.add_trace(
            go.Bar(
                x=doctor_labels,
                y=[d.get("avg_duration_minutes", 0) for d in top_doctors],
                marker_color="#72B7F2",
                text=[f"{d.get('avg_duration_minutes', 0):.1f}" for d in top_doctors],
                textposition="outside",
                name="平均时长(分钟)"
            ),
            row=1, col=2
        )

        fig.update_layout(
            title=f"医生处理统计（Top {top_n}）",
            showlegend=True,
            height=500
        )

        return fig

    @staticmethod
    def generate_response_time_chart(avg_response_times: Dict[str, float]) -> go.Figure:
        """
        生成各环节平均响应时间柱状图

        Args:
            avg_response_times: 各环节平均响应时间（来自 Auditor.calculate_avg_response_times）

        Returns:
            plotly.graph_objects.Figure: 响应时间图
        """
        if not avg_response_times:
            fig = go.Figure()
            fig.add_annotation(text="暂无响应时间数据", showarrow=False)
            return fig

        # 环节名称映射
        transition_names = {
            "lis_to_nurse": "LIS推送→护士确认",
            "nurse_to_doctor_notify": "护士确认→医生通知",
            "nurse_to_doctor_handle": "护士确认→医生处理",
            "doctor_notify_to_handle": "医生通知→医生处理",
            "handle_to_close": "医生处理→闭环",
        }

        labels = [transition_names.get(k, k) for k in avg_response_times.keys()]
        values = list(avg_response_times.values())

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                x=labels,
                y=values,
                marker_color="#72B7F2",
                text=[f"{v:.1f}" for v in values],
                textposition="outside",
                name="平均时长(分钟)"
            )
        )

        fig.update_layout(
            title="各环节平均响应时间",
            xaxis_title="环节",
            yaxis_title="平均时长（分钟）",
            height=400
        )

        fig.update_xaxes(tickangle=30)

        return fig
