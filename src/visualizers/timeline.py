"""
时间轴可视化生成器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

生成单条危急值响应链的时间轴可视化
"""

from datetime import datetime
from typing import Any, Dict, List

import plotly.graph_objects as go


class TimelineGenerator:
    """时间轴可视化生成器"""

    # 状态颜色映射
    STATE_COLORS = {
        "NEW": "#D3D3D3",
        "LIS_SENT": "#4C78A8",
        "NURSE_CONFIRMED": "#57B559",
        "DOCTOR_NOTIFIED": "#F58518",
        "DOCTOR_HANDLED": "#72B7F2",
        "CLOSED": "#9EC5FE",
    }

    # 状态中文名称
    STATE_NAMES = {
        "NEW": "新建",
        "LIS_SENT": "LIS已推送",
        "NURSE_CONFIRMED": "护士已确认",
        "DOCTOR_NOTIFIED": "医生已通知",
        "DOCTOR_HANDLED": "医生已处理",
        "CLOSED": "已闭环",
    }

    @staticmethod
    def generate_chain_timeline(chain: Any,
                                show_threshold: bool = True) -> go.Figure:
        """
        生成单条链的时间轴可视化

        Args:
            chain: CriticalValueChain 对象
            show_threshold: 是否显示超时阈值线

        Returns:
            plotly.graph_objects.Figure: 时间轴图
        """
        if not chain.events:
            fig = go.Figure()
            fig.add_annotation(text="暂无事件数据", showarrow=False)
            return fig

        # 收集事件信息
        event_times = []
        event_states = []
        event_labels = []
        event_colors = []
        event_infos = []

        for i, event in enumerate(chain.events):
            state_value = event.target_state.value
            event_times.append(event.timestamp)
            event_states.append(state_value)
            event_labels.append(f"{i+1}. {TimelineGenerator.STATE_NAMES.get(state_value, state_value)}")
            event_colors.append(TimelineGenerator.STATE_COLORS.get(state_value, "#4C78A8"))

            # 事件详情
            info_parts = [
                f"时间: {event.timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
                f"事件: {event.event_type.value}",
                f"状态: {event.source_state.value} → {event.target_state.value}",
            ]

            if event.extra_data:
                if "confirmer_name" in event.extra_data:
                    info_parts.append(f"确认人: {event.extra_data['confirmer_name']}")
                if "handler_name" in event.extra_data:
                    info_parts.append(f"处理人: {event.extra_data['handler_name']}")
                if "reason" in event.extra_data:
                    info_parts.append(f"原因: {event.extra_data['reason']}")

            event_infos.append("<br>".join(info_parts))

        # 创建时间轴图
        fig = go.Figure()

        # 添加事件节点
        fig.add_trace(
            go.Scatter(
                x=event_times,
                y=[1] * len(event_times),
                mode="markers+lines",
                marker=dict(
                    size=20,
                    color=event_colors,
                    line=dict(width=2, color="#333")
                ),
                line=dict(color="#666", width=2),
                text=event_labels,
                hoverinfo="text",
                name="事件"
            )
        )

        # 添加事件标签
        for i, (time, label) in enumerate(zip(event_times, event_labels)):
            fig.add_annotation(
                x=time,
                y=1,
                text=label,
                showarrow=True,
                arrowhead=2,
                arrowsize=1,
                arrowwidth=2,
                arrowcolor="#666",
                ax=0,
                ay=-40 - (i % 3) * 15,
                font=dict(size=10),
                bgcolor="white",
                bordercolor=event_colors[i],
                borderwidth=1,
                borderpad=4
            )

        # 添加事件详情悬停
        for i, (time, info) in enumerate(zip(event_times, event_infos)):
            fig.add_trace(
                go.Scatter(
                    x=[time],
                    y=[1],
                    mode="markers",
                    marker=dict(size=1, opacity=0),
                    text=info,
                    hoverinfo="text",
                    showlegend=False
                )
            )

        # 显示超时阈值线
        if show_threshold:
            from ..config import STATE_THRESHOLDS

            # 获取各状态转换的阈值
            thresholds_shown = set()

            for event in chain.events:
                key = (event.source_state, event.target_state)
                if key not in thresholds_shown:
                    thresholds_shown.add(key)

                    threshold = STATE_THRESHOLDS.get(key)

                    if threshold and threshold != float('inf'):
                        # 添加阈值注释
                        fig.add_annotation(
                            x=event.timestamp,
                            y=1.15,
                            text=f"阈值: {threshold}分钟",
                            showarrow=False,
                            font=dict(size=9, color="#888"),
                            align="center"
                        )

        # 更新布局
        fig.update_layout(
            title=dict(
                text=f"链 {chain.chain_id} - {chain.patient_name} 时间轴",
                font=dict(size=14)
            ),
            showlegend=False,
            height=300,
            xaxis=dict(
                title="时间",
                showgrid=True,
                gridcolor="#E0E0E0",
                tickformat="%H:%M<br>%m-%d"
            ),
            yaxis=dict(
                showticklabels=False,
                showgrid=False,
                range=[0.5, 1.5]
            ),
            plot_bgcolor="white",
            margin=dict(l=50, r=50, t=80, b=50)
        )

        # 添加底部状态说明
        legend_items = []
        for state, color in TimelineGenerator.STATE_COLORS.items():
            if state != "NEW":
                legend_items.append(
                    f"<span style='color:{color}'>●</span> {TimelineGenerator.STATE_NAMES.get(state, state)}"
                )

        fig.add_annotation(
            x=0.5,
            y=-0.15,
            text=" | ".join(legend_items),
            showarrow=False,
            font=dict(size=9),
            xref="paper",
            yref="paper",
            xanchor="center"
        )

        return fig

    @staticmethod
    def generate_multi_chain_timeline(chains: List[Any],
                                      max_chains: int = 20) -> go.Figure:
        """
        生成多条链的对比时间轴

        Args:
            chains: CriticalValueChain 列表
            max_chains: 最大显示链数

        Returns:
            plotly.graph_objects.Figure: 多链时间轴图
        """
        if not chains:
            fig = go.Figure()
            fig.add_annotation(text="暂无数据", showarrow=False)
            return fig

        # 限制显示数量
        display_chains = chains[:max_chains]

        fig = go.Figure()

        # 为每条链生成一行
        for i, chain in enumerate(display_chains):
            if not chain.events:
                continue

            y = max_chains - i  # 从上到下排列

            # 添加链标签
            fig.add_annotation(
                x=0,
                y=y,
                text=f"{chain.chain_id}<br>{chain.patient_name}",
                showarrow=False,
                font=dict(size=8),
                xref="paper",
                yref="y",
                xanchor="right"
            )

            # 添加事件节点
            event_times = [e.timestamp for e in chain.events]
            event_states = [e.target_state.value for e in chain.events]

            # 连接线
            fig.add_trace(
                go.Scatter(
                    x=event_times,
                    y=[y] * len(event_times),
                    mode="lines",
                    line=dict(
                        color="#AAA" if chain.is_closed else "#E45756",
                        width=1,
                        dash="solid" if chain.is_closed else "dash"
                    ),
                    showlegend=False,
                    hoverinfo="skip"
                )
            )

            # 事件节点
            fig.add_trace(
                go.Scatter(
                    x=event_times,
                    y=[y] * len(event_times),
                    mode="markers",
                    marker=dict(
                        size=10,
                        color=[TimelineGenerator.STATE_COLORS.get(s, "#4C78A8") for s in event_states],
                        line=dict(width=1, color="#333")
                    ),
                    text=[f"{TimelineGenerator.STATE_NAMES.get(s, s)}" for s in event_states],
                    hoverinfo="text",
                    showlegend=False
                )
            )

            # 添加状态标签
            for time, state in zip(event_times, event_states):
                fig.add_annotation(
                    x=time,
                    y=y + 0.2,
                    text=TimelineGenerator.STATE_NAMES.get(state, state),
                    showarrow=False,
                    font=dict(size=7, color="#666"),
                    textangle=-30
                )

        # 更新布局
        fig.update_layout(
            title=dict(
                text=f"危急值响应链时间轴对比（显示前 {len(display_chains)} 条）",
                font=dict(size=14)
            ),
            showlegend=False,
            height=300 + len(display_chains) * 20,
            xaxis=dict(
                title="时间",
                showgrid=True,
                gridcolor="#E0E0E0",
                tickformat="%H:%M<br>%m-%d"
            ),
            yaxis=dict(
                showticklabels=False,
                showgrid=False,
                range=[0, max_chains + 1]
            ),
            plot_bgcolor="white",
            margin=dict(l=120, r=30, t=60, b=30)
        )

        # 添加图例
        fig.add_annotation(
            x=0.5,
            y=-0.05,
            text="<span style='color:#AAA'>—</span> 已闭环 | <span style='color:#E45756'>- -</span> 未闭环",
            showarrow=False,
            font=dict(size=9),
            xref="paper",
            yref="paper",
            xanchor="center"
        )

        return fig

    @staticmethod
    def generate_gantt_chart(chains: List[Any],
                            show_labels: bool = True) -> go.Figure:
        """
        生成甘特图样式的响应链时长可视化

        Args:
            chains: CriticalValueChain 列表
            show_labels: 是否显示标签

        Returns:
            plotly.graph_objects.Figure: 甘特图
        """
        if not chains:
            fig = go.Figure()
            fig.add_annotation(text="暂无数据", showarrow=False)
            return fig

        fig = go.Figure()

        # 状态转换配置
        from ..state_machine import CriticalValueStateMachine

        sm = CriticalValueStateMachine()

        # 为每条链生成甘特条
        for i, chain in enumerate(chains):
            if not chain.events or len(chain.events) < 2:
                continue

            # 遍历事件对（每个事件代表一个转换）
            for j, event in enumerate(chain.events):
                # 计算从源状态到目标状态的时长
                if j == 0:
                    # 第一个事件的时长计算需要特殊处理
                    duration = 0
                else:
                    prev_event = chain.events[j - 1]
                    start_time = prev_event.timestamp
                    end_time = event.timestamp
                    duration = (end_time - start_time).total_seconds() / 60.0

                # 获取阈值
                rule = sm.get_transition_rule(event.source_state, event.target_state)
                threshold = rule.max_duration_minutes if rule else None

                # 判断是否超时
                is_timeout = threshold and duration > threshold if threshold else False
                is_critical = False
                if rule and threshold:
                    from ..config import STATE_CRITICAL_THRESHOLDS
                    critical_threshold = STATE_CRITICAL_THRESHOLDS.get(
                        (event.source_state, event.target_state), float('inf')
                    )
                    is_critical = duration > critical_threshold if critical_threshold != float('inf') else False

                # 颜色
                if chain.is_closed:
                    color = "#57B559"  # 绿色-已闭环
                elif is_critical:
                    color = "#E45756"  # 红色-严重超时
                elif is_timeout:
                    color = "#F58518"  # 橙色-超时
                else:
                    color = "#4C78A8"  # 蓝色-正常

                # 标签
                if show_labels:
                    label = f"{TimelineGenerator.STATE_NAMES.get(event.target_state.value, event.target_state.value)}"
                    if is_critical:
                        label += " ⚠️严重"
                    elif is_timeout:
                        label += " ⚠️超时"
                else:
                    label = None

                # 添加条形
                fig.add_trace(
                    go.Bar(
                        x=[duration if duration > 0 else 0.1],  # 最小宽度
                        y=[f"{chain.chain_id}"],
                        orientation="h",
                        marker=dict(color=color),
                        text=label if show_labels else None,
                        textposition="inside",
                        insidetextanchor="start",
                        showlegend=False,
                        hovertemplate=(
                            f"<b>{chain.chain_id} - {chain.patient_name}</b><br>"
                            f"状态: {event.source_state.value} → {event.target_state.value}<br>"
                            f"时长: {duration:.1f} 分钟<br>"
                            f"<extra></extra>"
                        )
                    )
                )

        fig.update_layout(
            title="危急值响应链时长甘特图",
            barmode="stack",
            height=max(300, 50 + len(chains) * 30),
            xaxis=dict(
                title="时长（分钟）",
                showgrid=True,
                gridcolor="#E0E0E0"
            ),
            yaxis=dict(
                title="",
                showticklabels=True,
                tickfont=dict(size=10)
            ),
            plot_bgcolor="white",
            margin=dict(l=100, r=30, t=50, b=50),
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )

        return fig

    @staticmethod
    def generate_state_distribution_timeline(chains: List[Any]) -> go.Figure:
        """
        生成状态分布随时间变化图

        Args:
            chains: CriticalValueChain 列表

        Returns:
            plotly.graph_objects.Figure: 状态分布时间线
        """
        if not chains:
            fig = go.Figure()
            fig.add_annotation(text="暂无数据", showarrow=False)
            return fig

        # 收集所有事件时间点
        all_times: List[datetime] = []
        for chain in chains:
            for event in chain.events:
                all_times.append(event.timestamp)

        if not all_times:
            fig = go.Figure()
            fig.add_annotation(text="暂无事件数据", showarrow=False)
            return fig

        # 获取时间范围
        min_time = min(all_times)
        max_time = max(all_times)

        # 按小时分段统计各状态数量
        from datetime import timedelta

        time_points = []
        state_counts_at_time: Dict[str, List[int]] = {
            "LIS_SENT": [],
            "NURSE_CONFIRMED": [],
            "DOCTOR_NOTIFIED": [],
            "DOCTOR_HANDLED": [],
            "CLOSED": []
        }

        current_time = min_time.replace(minute=0, second=0, microsecond=0)
        while current_time <= max_time:
            time_points.append(current_time)

            # 统计当前时间点各状态的数量
            for state_key in state_counts_at_time.keys():
                count = 0
                for chain in chains:
                    # 找到链在当前时间点的状态
                    chain_state_at_time = None
                    for event in chain.events:
                        if event.timestamp <= current_time:
                            chain_state_at_time = event.target_state.value
                        else:
                            break

                    if chain_state_at_time == state_key:
                        count += 1

                state_counts_at_time[state_key].append(count)

            current_time += timedelta(hours=1)

        if not time_points:
            fig = go.Figure()
            fig.add_annotation(text="暂无有效数据", showarrow=False)
            return fig

        # 创建面积图
        fig = go.Figure()

        colors = {
            "LIS_SENT": "#4C78A8",
            "NURSE_CONFIRMED": "#57B559",
            "DOCTOR_NOTIFIED": "#F58518",
            "DOCTOR_HANDLED": "#72B7F2",
            "CLOSED": "#9EC5FE"
        }

        for state_key, counts in state_counts_at_time.items():
            if any(c > 0 for c in counts):
                fig.add_trace(
                    go.Scatter(
                        x=time_points,
                        y=counts,
                        mode="lines",
                        stackgroup="one",
                        name=TimelineGenerator.STATE_NAMES.get(state_key, state_key),
                        line=dict(width=0.5, color=colors.get(state_key)),
                        fillcolor=colors.get(state_key, "#4C78A8") + "80",
                        hovertemplate=(
                            f"{TimelineGenerator.STATE_NAMES.get(state_key, state_key)}: %{{y}}<br>"
                            "<extra></extra>"
                        )
                    )
                )

        fig.update_layout(
            title="状态分布随时间变化",
            xaxis_title="时间",
            yaxis_title="数量",
            hovermode="x unified",
            height=400,
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )

        return fig
