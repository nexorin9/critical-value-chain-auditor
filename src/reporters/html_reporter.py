"""
HTML报告生成器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

实现HTML格式的审计报告：支持导出，包含图表和交互式表格
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..auditor import Auditor, AuditResult
from ..config import STATE_DESCRIPTIONS
from ..state_machine import CriticalValueChain


class HTMLReportGenerator:
    """HTML报告生成器"""

    def __init__(self, output_dir: str = "report_output"):
        """
        初始化HTML报告生成器

        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_audit_page(
        self,
        chains: List[CriticalValueChain],
        stats: Dict[str, Any]
    ) -> str:
        """
        生成审计概览HTML

        Args:
            chains: 状态链列表
            stats: 统计数据

        Returns:
            str: HTML文件路径
        """
        # 计算统计数据
        total_chains = len(chains)
        closed_chains = sum(1 for c in chains if c.is_closed)
        unclosed_chains = total_chains - closed_chains

        auditor = Auditor()
        timeout_chain_ids = set()
        critical_chain_ids = set()

        for chain in chains:
            timeouts = auditor.check_timeouts(chain)
            for t in timeouts:
                if t.is_timeout:
                    timeout_chain_ids.add(t.chain_id)
                if t.is_critical:
                    critical_chain_ids.add(t.chain_id)

        timeout_chains = len(timeout_chain_ids)
        critical_chains = len(critical_chain_ids)

        closure_rate = (closed_chains / total_chains * 100) if total_chains > 0 else 0
        timeout_rate = (timeout_chains / total_chains * 100) if total_chains > 0 else 0

        # 各环节平均响应时间
        avg_response_times = stats.get("avg_response_times", {})
        lis_to_nurse = avg_response_times.get("lis_to_nurse", 0)
        nurse_to_doctor = avg_response_times.get("nurse_to_doctor_handle", 0)

        # 嵌入数据供JS使用
        embedded_data = self.embed_escaped_data(chains, stats)

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>危急值响应链审计报告</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: #f5f7fa;
            color: #333;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 12px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        .header h1 {{
            font-size: 28px;
            margin-bottom: 10px;
        }}
        .header .subtitle {{
            opacity: 0.9;
            font-size: 14px;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: white;
            padding: 24px;
            border-radius: 12px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.08);
            text-align: center;
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        .stat-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(0,0,0,0.12);
        }}
        .stat-card .value {{
            font-size: 36px;
            font-weight: bold;
            margin-bottom: 8px;
        }}
        .stat-card .label {{
            color: #666;
            font-size: 14px;
        }}
        .stat-card.total .value {{ color: #667eea; }}
        .stat-card.closed .value {{ color: #10b981; }}
        .stat-card.unclosed .value {{ color: #f59e0b; }}
        .stat-card.timeout .value {{ color: #ef4444; }}
        .stat-card.critical .value {{ color: #dc2626; }}

        .section {{
            background: white;
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 30px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.08);
        }}
        .section-title {{
            font-size: 20px;
            font-weight: 600;
            margin-bottom: 20px;
            padding-bottom: 12px;
            border-bottom: 2px solid #e5e7eb;
        }}
        .chart-container {{
            height: 400px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th, td {{
            padding: 12px 16px;
            text-align: left;
            border-bottom: 1px solid #e5e7eb;
        }}
        th {{
            background: #f9fafb;
            font-weight: 600;
            color: #374151;
        }}
        tr:hover {{
            background: #f9fafb;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 500;
        }}
        .badge-closed {{ background: #d1fae5; color: #065f46; }}
        .badge-unclosed {{ background: #fef3c7; color: #92400e; }}
        .badge-timeout {{ background: #fee2e2; color: #991b1b; }}
        .badge-normal {{ background: #dbeafe; color: #1e40af; }}

        .nav-links {{
            display: flex;
            gap: 16px;
            margin-bottom: 20px;
        }}
        .nav-links a {{
            padding: 10px 20px;
            background: #667eea;
            color: white;
            text-decoration: none;
            border-radius: 8px;
            font-size: 14px;
            transition: background 0.2s;
        }}
        .nav-links a:hover {{
            background: #5a67d8;
        }}

        .footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>危急值响应链审计报告</h1>
            <div class="subtitle">生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>

        <div class="nav-links">
            <a href="index.html">审计概览</a>
            <a href="chains.html">链详情</a>
            <a href="departments.html">科室统计</a>
        </div>

        <div class="stats-grid">
            <div class="stat-card total">
                <div class="value">{total_chains}</div>
                <div class="label">总链数</div>
            </div>
            <div class="stat-card closed">
                <div class="value">{closed_chains}</div>
                <div class="label">已闭环 ({closure_rate:.1f}%)</div>
            </div>
            <div class="stat-card unclosed">
                <div class="value">{unclosed_chains}</div>
                <div class="label">未闭环</div>
            </div>
            <div class="stat-card timeout">
                <div class="value">{timeout_chains}</div>
                <div class="label">超时链 ({timeout_rate:.1f}%)</div>
            </div>
            <div class="stat-card critical">
                <div class="value">{critical_chains}</div>
                <div class="label">严重超时</div>
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">响应时间统计</h2>
            <div class="chart-container">
                <div id="response-time-chart"></div>
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">闭环率与超时率</h2>
            <div class="chart-container">
                <div id="rate-chart"></div>
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">未闭环链列表</h2>
            <table>
                <thead>
                    <tr>
                        <th>链ID</th>
                        <th>患者姓名</th>
                        <th>当前状态</th>
                        <th>总时长(分钟)</th>
                        <th>结论</th>
                    </tr>
                </thead>
                <tbody>
"""

        # 添加未闭环链
        for chain in chains:
            if not chain.is_closed:
                state_desc = STATE_DESCRIPTIONS.get(chain.current_state, chain.current_state.value)
                duration = chain.elapsed_minutes
                duration_str = f"{duration:.1f}" if duration else "-"
                conclusion = "未闭环"

                html_content += f"""
                    <tr>
                        <td>{chain.chain_id}</td>
                        <td>{chain.patient_name}</td>
                        <td><span class="badge badge-unclosed">{state_desc}</span></td>
                        <td>{duration_str}</td>
                        <td><span class="badge badge-timeout">{conclusion}</span></td>
                    </tr>
"""

        html_content += """
                </tbody>
            </table>
        </div>

        <div class="footer">
            <p>危急值响应链审计系统 (Critical-Value-Chain-Auditor)</p>
        </div>
    </div>

    <script>
        // 嵌入数据
        const EMBEDDED_DATA = """ + embedded_data + """;

        // 响应时间图表
        const responseTimeTrace = {
            x: ['LIS推送→护士确认', '护士确认→医生处理'],
            y: [""" + str(lis_to_nurse) + """, """ + str(nurse_to_doctor) + """],
            type: 'bar',
            marker: {
                color: ['#667eea', '#764ba2']
            },
            text: [""" + str(lis_to_nurse) + """ + ' min', """ + str(nurse_to_doctor) + """ + ' min'],
            textposition: 'auto'
        };

        const responseTimeLayout = {
            title: '各环节平均响应时间',
            yaxis: { title: '时间 (分钟)' },
            margin: { t: 50, r: 30, b: 50, l: 60 }
        };

        Plotly.newPlot('response-time-chart', [responseTimeTrace], responseTimeLayout);

        // 闭环率与超时率图表
        const rateData = [{
            values: [""" + str(closed_chains) + """, """ + str(timeout_chains) + """, """ + str(unclosed_chains - timeout_chains) + """],
            labels: ['已闭环', '超时', '正常未闭环'],
            type: 'pie',
            marker: {
                colors: ['#10b981', '#ef4444', '#f59e0b']
            }
        }];

        const rateLayout = {
            title: '链状态分布',
            margin: { t: 50, r: 30, b: 50, l: 60 }
        };

        Plotly.newPlot('rate-chart', rateData, rateLayout);
    </script>
</body>
</html>
"""

        output_path = self.output_dir / "index.html"
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(output_path)

    def generate_chain_detail_page(self, chains: List[CriticalValueChain]) -> str:
        """
        生成单条链详情HTML

        Args:
            chains: 状态链列表

        Returns:
            str: HTML文件路径
        """
        auditor = Auditor()

        # 构建链详情数据
        chain_details = []
        for chain in chains:
            timeouts = auditor.check_timeouts(chain)
            timeout_count = sum(1 for t in timeouts if t.is_timeout)
            critical_count = sum(1 for t in timeouts if t.is_critical)
            duration = chain.elapsed_minutes

            events_data = []
            for event in chain.events:
                events_data.append({
                    "type": event.event_type.value,
                    "source": event.source_state.value,
                    "target": event.target_state.value,
                    "time": event.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                    "record_id": event.record_id
                })

            chain_details.append({
                "chain_id": chain.chain_id,
                "patient_name": chain.patient_name,
                "patient_id": chain.patient_id,
                "current_state": chain.current_state.value,
                "state_desc": STATE_DESCRIPTIONS.get(chain.current_state, ""),
                "is_closed": chain.is_closed,
                "duration": round(duration, 2) if duration else 0,
                "timeout_count": timeout_count,
                "critical_count": critical_count,
                "events": events_data
            })

        # 按超时和未闭环排序
        chain_details.sort(key=lambda x: (not x["is_closed"], -x["critical_count"], -x["timeout_count"]))

        embedded_data = json.dumps(chain_details, ensure_ascii=False)

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>链详情 - 危急值响应链审计报告</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: #f5f7fa;
            color: #333;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 12px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            font-size: 28px;
            margin-bottom: 10px;
        }}
        .nav-links {{
            display: flex;
            gap: 16px;
            margin-bottom: 20px;
        }}
        .nav-links a {{
            padding: 10px 20px;
            background: #667eea;
            color: white;
            text-decoration: none;
            border-radius: 8px;
            font-size: 14px;
        }}
        .nav-links a:hover {{
            background: #5a67d8;
        }}
        .filter-bar {{
            background: white;
            padding: 20px;
            border-radius: 12px;
            margin-bottom: 20px;
            display: flex;
            gap: 16px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .filter-bar label {{
            font-weight: 500;
        }}
        .filter-bar select, .filter-bar input {{
            padding: 8px 12px;
            border: 1px solid #d1d5db;
            border-radius: 6px;
            font-size: 14px;
        }}
        .filter-bar button {{
            padding: 8px 20px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
        }}
        .chain-card {{
            background: white;
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.08);
        }}
        .chain-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 16px;
            padding-bottom: 16px;
            border-bottom: 1px solid #e5e7eb;
        }}
        .chain-title {{
            font-size: 18px;
            font-weight: 600;
        }}
        .chain-meta {{
            display: flex;
            gap: 16px;
            font-size: 14px;
            color: #666;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 500;
        }}
        .badge-closed {{ background: #d1fae5; color: #065f46; }}
        .badge-unclosed {{ background: #fef3c7; color: #92400e; }}
        .badge-timeout {{ background: #fee2e2; color: #991b1b; }}
        .badge-critical {{ background: #dc2626; color: white; }}
        .badge-normal {{ background: #dbeafe; color: #1e40af; }}

        .timeline {{
            margin-top: 16px;
        }}
        .timeline-event {{
            display: flex;
            gap: 16px;
            padding: 12px 0;
            border-left: 2px solid #e5e7eb;
            margin-left: 20px;
            padding-left: 20px;
            position: relative;
        }}
        .timeline-event::before {{
            content: '';
            position: absolute;
            left: -6px;
            top: 16px;
            width: 10px;
            height: 10px;
            background: #667eea;
            border-radius: 50%;
        }}
        .timeline-event.timeout-event::before {{
            background: #ef4444;
        }}
        .event-time {{
            font-weight: 500;
            min-width: 140px;
        }}
        .event-content {{
            flex: 1;
        }}
        .event-transition {{
            color: #667eea;
            font-weight: 500;
        }}
        .event-record {{
            font-size: 12px;
            color: #666;
            margin-top: 4px;
        }}

        .footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>链详情</h1>
        </div>

        <div class="nav-links">
            <a href="index.html">审计概览</a>
            <a href="chains.html">链详情</a>
            <a href="departments.html">科室统计</a>
        </div>

        <div class="filter-bar">
            <label>状态筛选:</label>
            <select id="statusFilter">
                <option value="all">全部</option>
                <option value="closed">已闭环</option>
                <option value="unclosed">未闭环</option>
                <option value="timeout">超时</option>
                <option value="critical">严重超时</option>
            </select>
            <label>搜索:</label>
            <input type="text" id="searchInput" placeholder="输入患者姓名或链ID">
            <button onclick="filterChains()">筛选</button>
        </div>

        <div id="chainsContainer">
            <!-- 链详情将通过JS动态渲染 -->
        </div>

        <div class="footer">
            <p>危急值响应链审计系统 (Critical-Value-Chain-Auditor)</p>
        </div>
    </div>

    <script>
        const chainsData = {embedded_data};

        function getBadgeHtml(chain) {{
            if (!chain.is_closed) {{
                return '<span class="badge badge-unclosed">未闭环</span>';
            }}
            if (chain.critical_count > 0) {{
                return '<span class="badge badge-critical">严重超时</span>';
            }}
            if (chain.timeout_count > 0) {{
                return '<span class="badge badge-timeout">超时</span>';
            }}
            return '<span class="badge badge-closed">正常</span>';
        }}

        function renderChains(chains) {{
            const container = document.getElementById('chainsContainer');

            if (chains.length === 0) {{
                container.innerHTML = '<p style="text-align:center;padding:40px;color:#666;">无符合条件的记录</p>';
                return;
            }}

            container.innerHTML = chains.map(chain => `
                <div class="chain-card" data-chain-id="${{chain.chain_id}}" data-status="${{
                    !chain.is_closed ? 'unclosed' :
                    (chain.critical_count > 0 ? 'critical' :
                    (chain.timeout_count > 0 ? 'timeout' : 'closed'))
                }}">
                    <div class="chain-header">
                        <div class="chain-title">
                            链ID: ${{chain.chain_id}} | 患者: ${{chain.patient_name}}
                        </div>
                        <div class="chain-meta">
                            <span>ID: ${{chain.patient_id}}</span>
                            <span>时长: ${{chain.duration}} 分钟</span>
                            ${{getBadgeHtml(chain)}}
                        </div>
                    </div>
                    <div style="margin-bottom:8px;">
                        <strong>当前状态:</strong> ${{chain.state_desc}}
                    </div>
                    <div class="timeline">
                        ${{chain.events.map((event, idx) => `
                            <div class="timeline-event ${{event.type.includes('timeout') || idx < chain.timeout_count ? 'timeout-event' : ''}}">
                                <div class="event-time">${{event.time}}</div>
                                <div class="event-content">
                                    <div class="event-transition">${{event.source}} → ${{event.target}}</div>
                                    <div class="event-record">事件: ${{event.type}} | 记录ID: ${{event.record_id}}</div>
                                </div>
                            </div>
                        `).join('')}}
                    </div>
                </div>
            `).join('');
        }}

        function filterChains() {{
            const status = document.getElementById('statusFilter').value;
            const search = document.getElementById('searchInput').value.toLowerCase();

            let filtered = chainsData;

            // 按状态筛选
            if (status !== 'all') {{
                filtered = filtered.filter(c => {{
                    if (status === 'closed') return c.is_closed && c.timeout_count === 0;
                    if (status === 'unclosed') return !c.is_closed;
                    if (status === 'timeout') return c.timeout_count > 0 && c.critical_count === 0;
                    if (status === 'critical') return c.critical_count > 0;
                    return true;
                }});
            }}

            // 按搜索词筛选
            if (search) {{
                filtered = filtered.filter(c =>
                    c.chain_id.toLowerCase().includes(search) ||
                    c.patient_name.toLowerCase().includes(search)
                );
            }}

            renderChains(filtered);
        }}

        // 初始渲染
        renderChains(chainsData);
    </script>
</body>
</html>
"""

        output_path = self.output_dir / "chains.html"
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(output_path)

    def generate_department_page(self, dept_stats: Dict[str, Any]) -> str:
        """
        生成科室统计HTML

        Args:
            dept_stats: 科室统计数据

        Returns:
            str: HTML文件路径
        """
        departments = dept_stats.get("departments", [])

        # 按超时率排序
        sorted_depts = sorted(
            departments,
            key=lambda x: x.get("timeout_rate", 0),
            reverse=True
        )

        # 准备图表数据
        dept_names = [d.get("department", "") for d in sorted_depts]
        closure_rates = [d.get("closure_rate", 0) for d in sorted_depts]
        timeout_rates = [d.get("timeout_rate", 0) for d in sorted_depts]

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>科室统计 - 危急值响应链审计报告</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: #f5f7fa;
            color: #333;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 12px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            font-size: 28px;
            margin-bottom: 10px;
        }}
        .nav-links {{
            display: flex;
            gap: 16px;
            margin-bottom: 20px;
        }}
        .nav-links a {{
            padding: 10px 20px;
            background: #667eea;
            color: white;
            text-decoration: none;
            border-radius: 8px;
            font-size: 14px;
        }}
        .nav-links a:hover {{
            background: #5a67d8;
        }}
        .section {{
            background: white;
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 30px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.08);
        }}
        .section-title {{
            font-size: 20px;
            font-weight: 600;
            margin-bottom: 20px;
            padding-bottom: 12px;
            border-bottom: 2px solid #e5e7eb;
        }}
        .chart-container {{
            height: 400px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th, td {{
            padding: 12px 16px;
            text-align: left;
            border-bottom: 1px solid #e5e7eb;
        }}
        th {{
            background: #f9fafb;
            font-weight: 600;
            color: #374151;
        }}
        tr:hover {{
            background: #f9fafb;
        }}
        .rate-bar {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .rate-bar-track {{
            flex: 1;
            height: 8px;
            background: #e5e7eb;
            border-radius: 4px;
            overflow: hidden;
        }}
        .rate-bar-fill {{
            height: 100%;
            border-radius: 4px;
            transition: width 0.3s;
        }}
        .rate-bar-fill.low {{ background: #10b981; }}
        .rate-bar-fill.medium {{ background: #f59e0b; }}
        .rate-bar-fill.high {{ background: #ef4444; }}
        .rate-value {{
            min-width: 50px;
            text-align: right;
        }}
        .footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>科室统计</h1>
            <div>共 {len(departments)} 个科室</div>
        </div>

        <div class="nav-links">
            <a href="index.html">审计概览</a>
            <a href="chains.html">链详情</a>
            <a href="departments.html">科室统计</a>
        </div>

        <div class="section">
            <h2 class="section-title">各科室超时率对比</h2>
            <div class="chart-container">
                <div id="timeout-chart"></div>
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">各科室闭环率对比</h2>
            <div class="chart-container">
                <div id="closure-chart"></div>
            </div>
        </div>

        <div class="section">
            <h2 class="section-title">科室详情列表</h2>
            <table>
                <thead>
                    <tr>
                        <th>科室</th>
                        <th>总数</th>
                        <th>闭环数</th>
                        <th>未闭环</th>
                        <th>超时数</th>
                        <th>严重超时</th>
                        <th>闭环率</th>
                        <th>超时率</th>
                        <th>平均时长(分钟)</th>
                    </tr>
                </thead>
                <tbody>
"""

        for dept in sorted_depts:
            dept_name = dept.get("department", "未知科室")
            total = dept.get("total_count", 0)
            closed = dept.get("closed_count", 0)
            unclosed = dept.get("unclosed_count", 0)
            timeout_count = dept.get("timeout_count", 0)
            critical_count = dept.get("critical_timeout_count", 0)
            closure_rate = dept.get("closure_rate", 0)
            timeout_rate = dept.get("timeout_rate", 0)
            avg_duration = dept.get("avg_duration_minutes", 0)

            # 超时率颜色
            rate_class = "low" if timeout_rate < 20 else ("medium" if timeout_rate < 50 else "high")

            html_content += f"""
                    <tr>
                        <td><strong>{dept_name}</strong></td>
                        <td>{total}</td>
                        <td>{closed}</td>
                        <td>{unclosed}</td>
                        <td>{timeout_count}</td>
                        <td>{critical_count}</td>
                        <td>{closure_rate:.1f}%</td>
                        <td>
                            <div class="rate-bar">
                                <div class="rate-bar-track">
                                    <div class="rate-bar-fill {rate_class}" style="width: {min(timeout_rate, 100)}%"></div>
                                </div>
                                <span class="rate-value">{timeout_rate:.1f}%</span>
                            </div>
                        </td>
                        <td>{avg_duration:.1f}</td>
                    </tr>
"""

        html_content += """
                </tbody>
            </table>
        </div>

        <div class="footer">
            <p>危急值响应链审计系统 (Critical-Value-Chain-Auditor)</p>
        </div>
    </div>

    <script>
        // 超时率图表
        const timeoutTrace = {
            x: """ + json.dumps(dept_names) + """,
            y: """ + json.dumps(timeout_rates) + """,
            type: 'bar',
            marker: {
                color: """ + json.dumps(timeout_rates) + """,
                colorscale: [[0, '#10b981'], [0.2, '#f59e0b'], [0.5, '#ef4444'], [1, '#dc2626']]
            },
            text: """ + json.dumps([f"{r:.1f}%" for r in timeout_rates]) + """,
            textposition: 'auto'
        };

        const timeoutLayout = {
            title: '各科室超时率 (%)',
            yaxis: { title: '超时率 (%)' },
            margin: { t: 50, r: 30, b: 100, l: 60 }
        };

        Plotly.newPlot('timeout-chart', [timeoutTrace], timeoutLayout);

        // 闭环率图表
        const closureTrace = {
            x: """ + json.dumps(dept_names) + """,
            y: """ + json.dumps(closure_rates) + """,
            type: 'bar',
            marker: {
                color: '#667eea'
            },
            text: """ + json.dumps([f"{r:.1f}%" for r in closure_rates]) + """,
            textposition: 'auto'
        };

        const closureLayout = {
            title: '各科室闭环率 (%)',
            yaxis: { title: '闭环率 (%)', range: [0, 100] },
            margin: { t: 50, r: 30, b: 100, l: 60 }
        };

        Plotly.newPlot('closure-chart', [closureTrace], closureLayout);
    </script>
</body>
</html>
"""

        output_path = self.output_dir / "departments.html"
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(output_path)

    def embed_escaped_data(
        self,
        chains: List[CriticalValueChain],
        stats: Dict[str, Any]
    ) -> str:
        """
        将原始数据嵌入HTML供JS使用（转义处理）

        Args:
            chains: 状态链列表
            stats: 统计数据

        Returns:
            str: JSON格式的转义数据
        """
        auditor = Auditor()

        # 构建简洁的链数据
        chain_summaries = []
        for chain in chains:
            timeouts = auditor.check_timeouts(chain)
            timeout_count = sum(1 for t in timeouts if t.is_timeout)
            critical_count = sum(1 for t in timeouts if t.is_critical)

            chain_summaries.append({
                "chain_id": chain.chain_id,
                "patient_name": chain.patient_name,
                "patient_id": chain.patient_id,
                "current_state": chain.current_state.value,
                "is_closed": chain.is_closed,
                "duration": round(chain.elapsed_minutes, 2) if chain.elapsed_minutes else 0,
                "timeout_count": timeout_count,
                "critical_count": critical_count,
            })

        data = {
            "chains": chain_summaries,
            "stats": stats
        }

        # JSON序列化并转义HTML特殊字符
        json_str = json.dumps(data, ensure_ascii=False)
        return json_str.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')

    def generate_full_report(
        self,
        chains: List[CriticalValueChain],
        audit_result: Optional[AuditResult] = None
    ) -> Dict[str, str]:
        """
        生成完整HTML报告

        Args:
            chains: 状态链列表
            audit_result: 审计结果（可选）

        Returns:
            Dict[str, str]: 各HTML文件路径
        """
        auditor = Auditor()

        # 生成统计数据
        stats = auditor.stats_summary(chains)

        output_files = {}

        # 生成各页面
        output_files["index"] = self.generate_audit_page(chains, stats)
        output_files["chains"] = self.generate_chain_detail_page(chains)

        # 生成科室统计
        dept_stats = auditor.stats_by_department(chains)
        output_files["departments"] = self.generate_department_page(dept_stats)

        return output_files
