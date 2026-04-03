"""
折线图生成器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

生成时间趋势、响应时间变化等折线图
"""

from typing import Any, Dict, List

import plotly.graph_objects as go
from plotly.subplots import make_subplots


class LineChartGenerator:
    """折线图生成器"""

    @staticmethod
    def generate_daily_trend(chains: List[Any],
                            date_format: str = "%Y-%m-%d") -> go.Figure:
        """
        生成每日危急值数量趋势图

        Args:
            chains: 状态链列表
            date_format: 日期格式

        Returns:
            plotly.graph_objects.Figure: 每日趋势图
        """
        if not chains:
            fig = go.Figure()
            fig.add_annotation(text="暂无数据", showarrow=False)
            return fig

        # 按日期统计
        daily_stats: Dict[str, Dict[str, int]] = {}

        for chain in chains:
            start_time = chain.start_time
            if start_time is None:
                continue

            date_key = start_time.strftime(date_format)

            if date_key not in daily_stats:
                daily_stats[date_key] = {
                    "total": 0,
                    "closed": 0,
                    "unclosed": 0,
                    "timeout": 0
                }

            daily_stats[date_key]["total"] += 1

            if chain.is_closed:
                daily_stats[date_key]["closed"] += 1
            else:
                daily_stats[date_key]["unclosed"] += 1

            # 检查超时
            for event in chain.events:
                from ..config import STATE_THRESHOLDS
                src = event.source_state
                dst = event.target_state
                duration_key = (src, dst)

                # 简单计算时长
                if event == chain.events[0]:
                    continue

                # 检查是否超时（这里简化处理）
                threshold = STATE_THRESHOLDS.get(duration_key, float('inf'))
                if threshold != float('inf'):
                    daily_stats[date_key]["timeout"] += 1
                    break

        if not daily_stats:
            fig = go.Figure()
            fig.add_annotation(text="暂无有效数据", showarrow=False)
            return fig

        # 排序日期
        sorted_dates = sorted(daily_stats.keys())

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=sorted_dates,
                y=[daily_stats[d]["total"] for d in sorted_dates],
                mode="lines+markers",
                name="总数",
                line=dict(color="#4C78A8", width=2),
                marker=dict(size=8)
            )
        )

        fig.add_trace(
            go.Scatter(
                x=sorted_dates,
                y=[daily_stats[d]["closed"] for d in sorted_dates],
                mode="lines+markers",
                name="已闭环",
                line=dict(color="#57B559", width=2),
                marker=dict(size=8)
            )
        )

        fig.add_trace(
            go.Scatter(
                x=sorted_dates,
                y=[daily_stats[d]["unclosed"] for d in sorted_dates],
                mode="lines+markers",
                name="未闭环",
                line=dict(color="#E45756", width=2),
                marker=dict(size=8)
            )
        )

        fig.update_layout(
            title="每日危急值数量趋势",
            xaxis_title="日期",
            yaxis_title="数量",
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            ),
            height=400,
            hovermode="x unified"
        )

        return fig

    @staticmethod
    def generate_hourly_distribution(chains: List[Any]) -> go.Figure:
        """
        生成24小时危急值分布图

        Args:
            chains: 状态链列表

        Returns:
            plotly.graph_objects.Figure: 24小时分布图
        """
        if not chains:
            fig = go.Figure()
            fig.add_annotation(text="暂无数据", showarrow=False)
            return fig

        # 按小时统计
        hourly_stats = {h: 0 for h in range(24)}

        for chain in chains:
            start_time = chain.start_time
            if start_time is not None:
                hourly_stats[start_time.hour] += 1

        hours = list(range(24))
        counts = [hourly_stats[h] for h in hours]

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=hours,
                y=counts,
                mode="lines+markers",
                name="危急值数量",
                line=dict(color="#4C78A8", width=2),
                marker=dict(size=8),
                text=counts,
                textposition="top center"
            )
        )

        fig.update_layout(
            title="24小时危急值分布",
            xaxis_title="小时",
            yaxis_title="数量",
            xaxis=dict(
                tickmode="array",
                tickvals=hours,
                ticktext=[f"{h:02d}:00" for h in hours]
            ),
            height=400
        )

        # 添加白班/夜班背景
        fig.add_vrect(x0=8, x1=18, fillcolor="#F0F8FF", layer="below", line_width=0)
        fig.add_annotation(x=13, y=max(counts) if counts else 10, text="白班", showarrow=False)
        fig.add_annotation(x=3, y=max(counts) if counts else 10, text="夜班", showarrow=False)
        fig.add_annotation(x=21, y=max(counts) if counts else 10, text="夜班", showarrow=False)

        return fig

    @staticmethod
    def generate_response_time_trend(chains: List[Any],
                                    time_period_stats: Dict[str, Any]) -> go.Figure:
        """
        生成响应时间趋势图

        Args:
            chains: 状态链列表
            time_period_stats: 时段统计数据

        Returns:
            plotly.graph_objects.Figure: 响应时间趋势图
        """
        periods = time_period_stats.get("periods", [])

        if not periods:
            fig = go.Figure()
            fig.add_annotation(text="暂无时段数据", showarrow=False)
            return fig

        period_names = [p["period"] for p in periods]
        avg_lis_to_nurse = [p.get("avg_lis_to_nurse_minutes", 0) for p in periods]
        avg_nurse_to_doctor = [p.get("avg_nurse_to_doctor_minutes", 0) for p in periods]

        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=("LIS→护士 平均响应时间", "护士→医生 平均响应时间"),
            specs=[[{"type": "scatter"}, {"type": "scatter"}]]
        )

        # 左图：LIS到护士
        fig.add_trace(
            go.Scatter(
                x=period_names,
                y=avg_lis_to_nurse,
                mode="lines+markers",
                name="平均时长",
                line=dict(color="#4C78A8", width=2),
                marker=dict(size=10),
                text=[f"{v:.1f}分钟" for v in avg_lis_to_nurse],
                textposition="top center"
            ),
            row=1, col=1
        )

        # 右图：护士到医生
        fig.add_trace(
            go.Scatter(
                x=period_names,
                y=avg_nurse_to_doctor,
                mode="lines+markers",
                name="平均时长",
                line=dict(color="#F58518", width=2),
                marker=dict(size=10),
                text=[f"{v:.1f}分钟" for v in avg_nurse_to_doctor],
                textposition="top center"
            ),
            row=1, col=2
        )

        fig.update_layout(
            title="不同时段平均响应时间对比",
            showlegend=False,
            height=400
        )

        return fig

    @staticmethod
    def generate_weekly_trend(chains: List[Any]) -> go.Figure:
        """
        生成每周危急值趋势图

        Args:
            chains: 状态链列表

        Returns:
            plotly.graph_objects.Figure: 每周趋势图
        """
        if not chains:
            fig = go.Figure()
            fig.add_annotation(text="暂无数据", showarrow=False)
            return fig

        # 按周统计
        weekly_stats: Dict[str, Dict[str, int]] = {}

        for chain in chains:
            start_time = chain.start_time
            if start_time is None:
                continue

            # 获取周标识 (年-周数)
            week_key = start_time.strftime("%Y-W%W")

            if week_key not in weekly_stats:
                weekly_stats[week_key] = {
                    "total": 0,
                    "closed": 0,
                    "timeout": 0,
                    "critical_timeout": 0
                }

            weekly_stats[week_key]["total"] += 1

            if chain.is_closed:
                weekly_stats[week_key]["closed"] += 1

        if not weekly_stats:
            fig = go.Figure()
            fig.add_annotation(text="暂无有效数据", showarrow=False)
            return fig

        # 排序周
        sorted_weeks = sorted(weekly_stats.keys())

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=sorted_weeks,
                y=[weekly_stats[w]["total"] for w in sorted_weeks],
                mode="lines+markers",
                name="总数",
                line=dict(color="#4C78A8", width=2),
                marker=dict(size=8)
            )
        )

        fig.add_trace(
            go.Scatter(
                x=sorted_weeks,
                y=[weekly_stats[w]["closed"] for w in sorted_weeks],
                mode="lines+markers",
                name="已闭环",
                line=dict(color="#57B559", width=2),
                marker=dict(size=8)
            )
        )

        fig.update_layout(
            title="每周危急值趋势",
            xaxis_title="周",
            yaxis_title="数量",
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            ),
            height=400,
            hovermode="x unified"
        )

        return fig

    @staticmethod
    def generate_duration_histogram(chains: List[Any],
                                   bins: int = 20) -> go.Figure:
        """
        生成处理时长直方图

        Args:
            chains: 状态链列表
            bins: 直方图分桶数

        Returns:
            plotly.graph_objects.Figure: 时长分布直方图
        """
        durations = []

        for chain in chains:
            if chain.elapsed_minutes is not None:
                durations.append(chain.elapsed_minutes)

        if not durations:
            fig = go.Figure()
            fig.add_annotation(text="暂无时长数据", showarrow=False)
            return fig

        fig = go.Figure()

        fig.add_trace(
            go.Histogram(
                x=durations,
                nbinsx=bins,
                name="处理时长",
                marker_color="#4C78A8",
                opacity=0.7
            )
        )

        fig.update_layout(
            title="处理时长分布",
            xaxis_title="时长（分钟）",
            yaxis_title="频次",
            height=400,
            bargap=0.1
        )

        # 添加统计线
        import statistics
        mean_duration = statistics.mean(durations)
        median_duration = statistics.median(durations)

        fig.add_vline(
            x=mean_duration,
            line_dash="dash",
            line_color="red",
            annotation_text=f"均值: {mean_duration:.1f}分钟"
        )
        fig.add_vline(
            x=median_duration,
            line_dash="dot",
            line_color="green",
            annotation_text=f"中位数: {median_duration:.1f}分钟"
        )

        return fig
