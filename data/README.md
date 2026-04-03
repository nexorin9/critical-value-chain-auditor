# 数据说明文档

危急值响应链审计系统（Critical-Value-Chain-Auditor）

本文档说明模拟数据的字段结构和生成逻辑，便于用户理解如何准备自己的数据。

---

## 目录

- [LIS危急值字段结构](#lis危急值字段结构)
- [护理确认字段结构](#护理确认字段结构)
- [医生处理字段结构](#医生处理字段结构)
- [患者ID关联字段结构](#患者id关联字段结构)
- [患者ID关联逻辑](#患者id关联逻辑)
- [数据准备Checklist](#数据准备checklist)

---

## LIS危急值字段结构

LIS危急值记录（`lis_critical_values.csv`）来自医院检验信息系统，包含检验结果的危急值报告。

### 字段说明

| 字段名 | 类型 | 必填 | 说明 | 示例值 |
|--------|------|------|------|--------|
| `id` | 字符串 | 是 | 记录唯一标识符 | `LIS001` |
| `lis_id` | 字符串 | 是 | LIS系统中的检验报告ID | `LR0001` |
| `patient_id` | 字符串 | 是 | 患者ID（门诊或住院ID） | `MZ001` |
| `patient_name` | 字符串 | 是 | 患者姓名 | `张伟` |
| `test_item` | 字符串 | 是 | 检验项目名称 | `血钾` |
| `test_code` | 字符串 | 否 | 检验项目代码 | `K` |
| `critical_value` | 数值 | 是 | 危急值阈值 | `3.5` 或 `5.5` |
| `result_value` | 数值 | 是 | 实际检验结果值（超出危急值） | `2.8` 或 `6.2` |
| `unit` | 字符串 | 是 | 计量单位 | `mmol/L` |
| `report_time` | 日期时间 | 是 | LIS报告时间（格式：YYYY-MM-DD HH:MM:SS） | `2026-03-28 14:30:00` |
| `push_department` | 字符串 | 否 | 推送目标科室 | `心内科` |
| `push_doctor` | 字符串 | 否 | 推送医生工号 | `D001` |

### 字段别名映射

系统支持多种常见字段别名，自动映射到标准字段名：

| 标准字段名 | 常见别名 |
|------------|----------|
| `patient_id` | `patientId`, `patient_no`, `patientNo`, `pat_id`, `id_no`, `person_id` |
| `patient_name` | `patientName`, `name`, `patient`, `pat_name` |
| `test_item` | `item`, `test_name`, `testName`, `assay_item`, `exam_item` |
| `report_time` | `reportTime`, `result_time`, `resultTime`, `test_time`, `check_time` |
| `push_department` | `dept`, `department`, `dept_name`, `target_dept` |
| `push_doctor` | `doctor`, `doctor_id`, `push_doctor_id` |

### 场景说明

模拟数据包含三种场景，用于测试系统的不同功能：

- **正常链**：护士在15分钟内确认，医生在30分钟内处理
- **超时链**：护士确认或医生处理超过规定时间阈值
- **未闭环链**：只有LIS记录，无后续护士确认或医生处理

---

## 护理确认字段结构

护理确认记录（`nurse_confirmations.csv`）来自护理信息系统，记录护士对危急值的确认操作。

### 字段说明

| 字段名 | 类型 | 必填 | 说明 | 示例值 |
|--------|------|------|------|--------|
| `id` | 字符串 | 是 | 记录唯一标识符 | `NC001` |
| `confirm_time` | 日期时间 | 是 | 护士确认时间（格式：YYYY-MM-DD HH:MM:SS） | `2026-03-28 14:45:00` |
| `confirmer_id` | 字符串 | 是 | 确认护士工号 | `N001` |
| `confirmer_name` | 字符串 | 是 | 确认护士姓名 | `王芳` |
| `linked_patient_id` | 字符串 | 是 | 关联的患者ID（与LIS记录中的patient_id对应） | `MZ001` |
| `linked_lis_id` | 字符串 | 否 | 关联的LIS报告ID | `LR0001` |
| `confirm_method` | 字符串 | 否 | 确认方式 | `电话`、`短信`、`系统确认`、`现场确认`、`呼叫器` |

### 字段别名映射

| 标准字段名 | 常见别名 |
|------------|----------|
| `confirm_time` | `confirmTime`, `nurse_confirm_time`, `confirmed_time` |
| `confirmer_id` | `nurse_id`, `operator_id`, `nurse_no` |
| `confirmer_name` | `nurse_name`, `operator_name`, `confirmed_by` |
| `linked_patient_id` | `patient_id`, `patientId`, `pat_id` |
| `confirm_method` | `method`, `confirm_type`, `confirmWay` |

### 时间要求

- 确认时间应 **晚于** LIS报告时间
- 正常场景：应在15分钟内确认
- 超时场景：确认时间超过15分钟

---

## 医生处理字段结构

医生处理记录（`emr_handlings.csv`）来自电子病历系统（EMR），记录医生对危急值的处理操作。

### 字段说明

| 字段名 | 类型 | 必填 | 说明 | 示例值 |
|--------|------|------|------|--------|
| `id` | 字符串 | 是 | 记录唯一标识符 | `DH001` |
| `handling_time` | 日期时间 | 是 | 医生处理时间（格式：YYYY-MM-DD HH:MM:SS） | `2026-03-28 15:10:00` |
| `handler_id` | 字符串 | 是 | 处理医生工号 | `D001` |
| `handler_name` | 字符串 | 是 | 处理医生姓名 | `刘海` |
| `linked_patient_id` | 字符串 | 是 | 关联的患者ID（与LIS记录中的patient_id对应） | `MZ001` |
| `consultation_summary` | 字符串 | 否 | 会诊/处理摘要 | `危急值血钾（6.2mmol/L），已电话通知主管医师，建议立即处理` |
| `handling_result` | 字符串 | 否 | 处理结果 | `已处理`、`会诊中`、`转科`、`出院` |

### 字段别名映射

| 标准字段名 | 常见别名 |
|------------|----------|
| `handling_time` | `handle_time`, `handleTime`, `treatment_time`, `deal_time` |
| `handler_id` | `doctor_id`, `operator_id`, `doctor_no` |
| `handler_name` | `doctor_name`, `operator_name`, `handler` |
| `linked_patient_id` | `patient_id`, `patientId`, `pat_id` |
| `handling_result` | `result`, `handle_result`, `treatment_result` |

### 时间要求

- 处理时间应 **晚于** 护士确认时间
- 正常场景：应在护士确认后30分钟内处理
- 超时场景：处理时间超过30分钟

---

## 患者ID关联字段结构

患者ID关联记录（`sample_patient_links.csv`）用于关联同一患者在不同系统中的不同ID（门诊ID、住院ID）。

### 字段说明

| 字段名 | 类型 | 必填 | 说明 | 示例值 |
|--------|------|------|------|--------|
| `outpatient_id` | 字符串 | 是* | 门诊患者ID（至少需要一个ID） | `MZ001` |
| `inpatient_id` | 字符串 | 是* | 住院患者ID（至少需要一个ID） | `ZY001` |
| `patient_name` | 字符串 | 否 | 患者姓名（用于模糊匹配） | `张伟` |
| `link_type` | 字符串 | 是 | 关联类型：`exact`（精确）、`fuzzy`（模糊）、`none`（无关联） | `exact` |
| `confidence` | 数值 | 是 | 关联置信度：0.0-1.0 | `1.0` |

### 关联类型说明

| 类型 | 说明 | 置信度 |
|------|------|--------|
| `exact` | 精确匹配，患者ID完全一致或已知对应关系 | `1.0` |
| `fuzzy` | 模糊匹配，通过姓名+时间窗口推断的关联 | `0.5-0.9` |
| `none` | 无关联，无法建立关联 | `0.0` |

### 字段别名映射

| 标准字段名 | 常见别名 |
|------------|----------|
| `outpatient_id` | `outpatientNo`, `outpatient_no`, `mz_id`, `mz_no`, `clinic_id` |
| `inpatient_id` | `inpatientNo`, `inpatient_no`, `zy_id`, `zy_no`, `hospital_id` |
| `patient_name` | `name`, `patient_name`, `pat_name` |
| `link_type` | `type`, `linkType`, `match_type` |
| `confidence` | `conf`, `score`, `similarity` |

---

## 患者ID关联逻辑

系统通过以下方式将三个数据源（LIS、护理、医生处理）关联在一起：

### 关联步骤

```
1. 精确匹配（Exact Match）
   └─ 患者ID完全一致 → 置信度 = 1.0

2. 模糊匹配（Fuzzy Match）
   ├─ 患者姓名相似度 > 0.6
   └─ 时间窗口内（默认60分钟）有相关记录 → 置信度 = 姓名相似度

3. 关联查询
   ├─ LIS记录通过 patient_id 关联 护理确认记录
   ├─ LIS记录通过 patient_id 关联 医生处理记录
   └─ 护理确认记录通过 confirm_time 与 医生处理记录 handling_time 验证时间顺序
```

### 时间窗口说明

- **默认时间窗口**：60分钟
- **含义**：护理确认或医生处理的时间应在LIS报告时间的60分钟内
- **可配置**：通过 `PatientLinker` 构造函数修改 `time_window_minutes` 参数

### 关联验证规则

1. 护士确认时间必须 **晚于** LIS报告时间
2. 医生处理时间必须 **晚于** 护士确认时间
3. 三条记录的患者ID必须相同（或通过关联表建立了映射关系）

---

## 数据准备Checklist

在准备自己的数据时，请按以下清单检查：

### 1. LIS危急值数据

- [ ] CSV/Excel文件已准备好
- [ ] 包含必填字段：`id`, `patient_id`, `patient_name`, `test_item`, `critical_value`, `result_value`, `report_time`
- [ ] `report_time` 格式正确：`YYYY-MM-DD HH:MM:SS`
- [ ] 患者ID格式统一（如：门诊以 `MZ` 开头，住院以 `ZY` 开头）
- [ ] 时间戳合理（不早于入院时间，不晚于当前时间）

### 2. 护理确认数据

- [ ] CSV/Excel文件已准备好
- [ ] 包含必填字段：`id`, `confirm_time`, `linked_patient_id`
- [ ] `confirm_time` 格式正确：`YYYY-MM-DD HH:MM:SS`
- [ ] `linked_patient_id` 与LIS数据中的 `patient_id` 可以匹配
- [ ] 确认时间晚于LIS报告时间

### 3. 医生处理数据

- [ ] CSV/Excel文件已准备好
- [ ] 包含必填字段：`id`, `handling_time`, `linked_patient_id`
- [ ] `handling_time` 格式正确：`YYYY-MM-DD HH:MM:SS`
- [ ] `linked_patient_id` 与LIS数据中的 `patient_id` 可以匹配
- [ ] 处理时间晚于护士确认时间

### 4. 患者ID关联数据（可选）

- [ ] 如果门诊ID和住院ID不同，准备关联数据
- [ ] CSV/Excel文件包含：`outpatient_id`, `inpatient_id`, `link_type`, `confidence`
- [ ] 关联类型和置信度填写正确

### 5. 数据文件放置

将数据文件放置在项目 `data/` 目录下：

```
critical-value-chain-auditor/
├── data/
│   ├── lis_critical_values.csv      # LIS危急值数据（必需）
│   ├── nurse_confirmations.csv      # 护理确认数据（可选）
│   ├── emr_handlings.csv            # 医生处理数据（可选）
│   └── sample_patient_links.csv     # 患者ID关联（可选）
```

### 6. 使用示例数据测试

如果暂时没有真实数据，可以使用模拟数据进行测试：

```bash
# 生成模拟数据
python data/generate_sample_data.py

# 使用CLI执行审计
python cli.py audit --lis data/lis_critical_values.csv \
                    --nurse data/nurse_confirmations.csv \
                    --doctor data/emr_handlings.csv \
                    --format html

# 启动Streamlit仪表盘
streamlit run streamlit_app.py
```

---

## 数据格式示例

### LIS危急值示例（lis_critical_values.csv）

```csv
id,lis_id,patient_id,patient_name,test_item,test_code,critical_value,result_value,unit,report_time,push_department,push_doctor
LIS001,LR0001,MZ001,张伟,血钾,K,3.5,2.8,mmol/L,2026-03-28 14:30:00,心内科,D001
LIS002,LR0002,MZ002,李娜,血糖,GLU,3.9,2.5,mmol/L,2026-03-28 15:00:00,内分泌科,D002
```

### 护理确认示例（nurse_confirmations.csv）

```csv
id,confirm_time,confirmer_id,confirmer_name,linked_patient_id,linked_lis_id,confirm_method
NC001,2026-03-28 14:45:00,N001,王芳,MZ001,LR0001,电话
NC002,2026-03-28 15:15:00,N002,李娟,MZ002,LR0002,系统确认
```

### 医生处理示例（emr_handlings.csv）

```csv
id,handling_time,handler_id,handler_name,linked_patient_id,consultation_summary,handling_result
DH001,2026-03-28 15:10:00,D001,刘海,MZ001,危急值血钾（2.8mmol/L），已电话通知主管医师，建议立即处理,已处理
DH002,2026-03-28 15:45:00,D002,王磊,MZ002,危急值血糖（2.5mmol/L），已会诊，建议调整胰岛素剂量,会诊中
```

### 患者ID关联示例（sample_patient_links.csv）

```csv
outpatient_id,inpatient_id,patient_name,link_type,confidence
MZ001,ZY001,张伟,exact,1.0
MZ002,ZY002,李娜,exact,1.0
MZ003,,王芳,fuzzy,0.85
```

---

如有问题，请检查数据格式是否与上述要求一致。
