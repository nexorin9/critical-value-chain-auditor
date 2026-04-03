# 危急值响应链审计系统（Critical-Value-Chain-Auditor）

## 项目简介

危急值响应链审计系统用于串联 LIS 危急值推送、护士确认、医生处理三源数据，构建状态机，自动还原危急值响应链，标记延迟确认和未闭环事件，输出科室级审计报告。

## 核心模块

- **数据加载**：支持 CSV/Excel 格式加载 LIS 危急值、护理确认、医生处理三源数据
- **患者ID关联**：精确匹配与模糊匹配，处理门诊ID与住院ID不一致的情况
- **状态机**：NEW → LIS_SENT → NURSE_CONFIRMED → DOCTOR_NOTIFIED → DOCTOR_HANDLED → CLOSED
- **审计引擎**：检测超时节点、未闭环链，计算平均响应时间
- **报告生成**：支持 CLI 表格输出、HTML 可视化报告、JSON 导出、Excel 导出
- **Streamlit 仪表盘**：交互式可视化界面，支持数据上传和筛选

## 安装

```bash
# 克隆项目
git clone <repository-url>
cd critical-value-chain-auditor

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 使用示例

### 生成模拟数据

在正式使用前，可以先生成模拟数据用于测试：

```bash
python data/generate_sample_data.py
```

该脚本会生成以下文件：
- `data/lis_critical_values.csv` - LIS 危急值记录
- `data/nurse_confirmations.csv` - 护理确认记录
- `data/emr_handlings.csv` - 医生处理记录
- `data/sample_patient_links.csv` - 患者ID关联数据

---

## 【CLI使用示例】

### 1. 加载数据并执行审计

```bash
python cli.py audit --lis data/lis_critical_values.csv \
                    --nurse data/nurse_confirmations.csv \
                    --doctor data/emr_handlings.csv
```

**输出说明**：
- 终端会以彩色表格形式显示审计结果
- 超时节点标红显示
- 显示总链数、闭环率、超时率、平均响应时间
- 按科室分组展示异常链列表

**输出示例**：
```
============= 危急值响应链审计报告 ============
总链数: 50  |  闭环率: 82%  |  超时率: 18%
平均确认时间: 8.3 分钟  |  平均处理时间: 22.1 分钟

【超时链】（9 条）
┌─────────────────────────────────────────────┐
│ 患者: 张三  科室: 心内科  超时: LIS→确认 28min │
│ 患者: 李四  科室: 急诊科  超时: 确认→处理 45min │
└─────────────────────────────────────────────┘

【未闭环链】（3 条）
┌─────────────────────────────────────────────┐
│ 患者: 王五  科室: 呼吸科  状态: DOCTOR_HANDLED  │
└─────────────────────────────────────────────┘
```

### 2. 生成HTML报告

```bash
python cli.py audit --lis data/lis_critical_values.csv \
                    --nurse data/nurse_confirmations.csv \
                    --doctor data/emr_handlings.csv \
                    --format html \
                    --output report_output/
```

**输出说明**：
- 在 `report_output/` 目录生成 HTML 文件
- 包含交互式图表和可点击钻取的详情页
- 支持导出为 PDF（浏览器打印）

**生成文件**：
- `report_output/audit_overview.html` - 审计概览
- `report_output/chain_details.html` - 链详情
- `report_output/department_stats.html` - 科室统计

### 3. 批量查询指定科室

```bash
python cli.py batch --department 心内科 \
                    --start-date 2024-01-01 \
                    --end-date 2024-01-31
```

**筛选参数说明**：
- `--department`：指定科室名称（支持模糊匹配）
- `--start-date`：开始日期（格式 YYYY-MM-DD）
- `--end-date`：结束日期（格式 YYYY-MM-DD）
- `--test-type`：检验项目类型（如 血钾、血钠）
- `--output`：输出文件路径（可选，默认输出到终端）

**输出说明**：
- 显示符合条件的链列表
- 统计该科室的超时率、闭环率
- 支持导出为 CSV 格式

### 4. 导出Excel报告

```bash
python cli.py export --output audit_report.xlsx
```

**Excel 文件包含以下 Sheet**：

| Sheet 名称 | 内容说明 |
|-----------|---------|
| Sheet1: 概览统计 | 总链数、闭环率、超时率、平均响应时间 |
| Sheet2: 超时链详情 | 所有超时链的详细信息（患者、科室、超时类型、延迟时长） |
| Sheet3: 未闭环链 | 所有未闭环链的当前状态和待处理环节 |
| Sheet4: 科室统计 | 各科室的危急值数量、响应率、超时率排名 |
| Sheet5: 原始数据 | 导入的原始数据记录 |

---

## 【Streamlit使用示例】

### 1. 启动仪表盘

```bash
streamlit run streamlit_app.py
```

启动后在浏览器中打开 http://localhost:8501

### 2. 上传数据文件

在左侧边栏的 **「数据上传」** 区域依次上传：

| 文件类型 | 说明 |
|---------|------|
| LIS危急值 CSV | 必填，LIS系统导出的危急值记录 |
| 护理确认 CSV | 必填，护理系统导出的确认记录 |
| 医生处理 CSV | 必填，EMR系统导出的处理记录 |
| 患者关联 CSV | 可选，患者门诊ID与住院ID关联数据 |

**上传校验**：
- 系统会自动检查必填字段是否完整
- 校验时间戳格式是否合法
- 显示数据加载结果（成功条数、跳过条数、错误条数）

### 3. 使用筛选器

在左侧边栏的 **「筛选条件」** 区域设置：

- **科室多选**：选择要查看的科室（支持 Ctrl/Cmd 多选）
- **时间范围**：选择日期范围（默认显示最近30天）
- **超时类型**：
  - 全部（默认）
  - 仅显示超时链
  - 仅显示未闭环链
- **检验项目类型**：下拉选择或输入搜索
- **关键字搜索**：按患者姓名或医生姓名搜索

**实时更新**：筛选条件变更后，所有图表和表格会自动重新计算并刷新显示。

### 4. 导出报告

在页面右上角或筛选器下方提供导出选项：

| 导出格式 | 说明 |
|---------|------|
| 下载 HTML | 导出自包含的 HTML 报告（可发邮件） |
| 下载 CSV | 导出现代数据表格为 CSV 文件 |
| 下载 Excel | 导出不同时 Sheet 的完整 Excel 报告 |

---

## 【配置说明】

### 环境变量

可通过 `.env` 文件或环境变量配置：

```bash
# 创建 .env 文件
cp .env.example .env

# 编辑配置
LOG_LEVEL=INFO        # 日志级别：DEBUG/INFO/WARNING/ERROR
DATA_DIR=./data       # 数据目录路径
OUTPUT_DIR=./report_output  # 报告输出目录
LOG_DIR=./logs        # 日志文件目录
```

### 数据文件路径

可通过 CLI 参数指定不同路径：

```bash
python cli.py audit --lis /path/to/lis.csv \
                    --nurse /path/to/nurse.csv \
                    --doctor /path/to/doctor.csv
```

### 字段映射配置

如数据源字段名与系统标准字段不一致，可在 `src/config.py` 中配置字段映射：

```python
LIS_CRITICAL_VALUE_MAPPING = {
    '原始字段名': '标准字段名',
    # 例如：
    'patient_id': '患者ID',
    'report_time': '报告时间',
}
```

详细映射配置请参考 `src/config.py` 中的注释说明。

## 项目结构

```
critical-value-chain-auditor/
├── src/
│   ├── models.py          # 数据模型定义
│   ├── config.py          # 配置和字段映射
│   ├── linker.py          # 患者ID关联器
│   ├── state_machine.py   # 状态机
│   ├── auditor.py         # 审计引擎
│   ├── logger.py          # 日志模块
│   ├── validators.py      # 数据验证
│   ├── loaders/           # 数据加载器
│   └── reporters/          # 报告生成器
├── data/                  # 数据目录
├── tests/                 # 单元测试
├── cli.py                 # CLI 入口
├── streamlit_app.py       # Streamlit 仪表盘
├── requirements.txt      # 依赖清单
└── pyproject.toml        # 包配置
```

## 状态转换规则

| 状态转换 | 最大允许时间 |
|---------|-------------|
| LIS_SENT → NURSE_CONFIRMED | 15 分钟 |
| NURSE_CONFIRMED → DOCTOR_HANDLED | 30 分钟 |

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
