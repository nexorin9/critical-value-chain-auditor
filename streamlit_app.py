#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
危急值响应链审计系统 - Streamlit可视化仪表盘
Critical-Value-Chain-Auditor

提供交互式Web界面，用于查看危急值响应链审计结果
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
from typing import Optional, List, Dict, Any
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.loaders import MultiSourceLoader
from src.linker import PatientLinker
from src.state_machine import CriticalValueChain, CriticalValueStateMachine, Event, TransitionEvent, State
from src.auditor import Auditor


def build_chains(
    lis_records: List,
    nurse_records: List,
    doctor_records: List,
    patient_links: List = None
) -> List[CriticalValueChain]:
    """
    根据加载的数据构建状态链
    """
    chains: List[CriticalValueChain] = []
    state_machine = CriticalValueStateMachine()

    # 为每条LIS记录创建一个状态链
    for lis_record in lis_records:
        chain_id = f"chain_{lis_record.id}"

        chain = CriticalValueChain(
            chain_id=chain_id,
            patient_id=lis_record.patient_id,
            patient_name=lis_record.patient_name,
            critical_value_event=lis_record,
            events=[],
            current_state=State.NEW,
            created_at=lis_record.report_time,
            is_closed=False,
        )

        # 添加LIS推送事件
        lis_event = Event(
            event_type=TransitionEvent.LIS_PUSH,
            source_state=State.NEW,
            target_state=State.LIS_SENT,
            timestamp=lis_record.report_time,
            record_id=lis_record.id,
            extra_data={
                "lis_id": lis_record.lis_id,
                "test_item": lis_record.test_item,
                "critical_value": lis_record.critical_value,
                "result_value": lis_record.result_value,
                "unit": lis_record.unit,
                "push_department": lis_record.push_department,
                "push_doctor": lis_record.push_doctor,
            }
        )
        chain.events.append(lis_event)
        chain.current_state = State.LIS_SENT
        chains.append(chain)

    # 匹配护士确认记录
    for nurse_record in nurse_records:
        target_lis_id = nurse_record.linked_lis_id
        target_chain = None

        for chain in chains:
            if chain.critical_value_event and chain.critical_value_event.id == target_lis_id:
                target_chain = chain
                break

        if target_chain and target_chain.current_state == State.LIS_SENT:
            state_machine.process_nurse_confirmation(target_chain, nurse_record)

    # 匹配医生处理记录
    for doctor_record in doctor_records:
        target_chain = None
        lis_record = None

        for chain in chains:
            cve = chain.critical_value_event
            if cve and cve.patient_id == doctor_record.linked_patient_id:
                if cve.report_time <= doctor_record.handling_time:
                    if lis_record is None or cve.report_time < lis_record.report_time:
                        lis_record = cve
                        target_chain = chain

        if target_chain and target_chain.current_state in [State.NURSE_CONFIRMED, State.DOCTOR_NOTIFIED]:
            state_machine.process_doctor_handled(target_chain, doctor_record)
            state_machine.close_chain(target_chain, "医生处理完成，自动闭环")

    return chains


def load_data(lis_file, nurse_file, doctor_file, patient_link_file=None) -> tuple:
    """
    加载数据并构建状态链
    """
    loader = MultiSourceLoader()
    load_result = loader.load_all(
        lis_path=lis_file.name if hasattr(lis_file, 'name') else None,
        nurse_path=nurse_file.name if nurse_file and hasattr(nurse_file, 'name') else None,
        doctor_path=doctor_file.name if doctor_file and hasattr(doctor_file, 'name') else None,
    )

    # 如果传的是文件对象，需要重新加载
    if hasattr(lis_file, 'name') and os.path.exists(lis_file.name):
        lis_path = lis_file.name
    else:
        # 使用pandas读取上传的文件
        import io
        lis_df = pd.read_csv(io.StringIO(lis_file.getvalue().decode('utf-8')))
        # 临时保存
        temp_lis = '/tmp/lis_temp.csv'
        lis_df.to_csv(temp_lis, index=False)
        lis_path = temp_lis

    nurse_path = None
    doctor_path = None

    if nurse_file:
        if hasattr(nurse_file, 'name') and os.path.exists(nurse_file.name):
            nurse_path = nurse_file.name
        else:
            import io
            nurse_df = pd.read_csv(io.StringIO(nurse_file.getvalue().decode('utf-8')))
            temp_nurse = '/tmp/nurse_temp.csv'
            nurse_df.to_csv(temp_nurse, index=False)
            nurse_path = temp_nurse

    if doctor_file:
        if hasattr(doctor_file, 'name') and os.path.exists(doctor_file.name):
            doctor_path = doctor_file.name
        else:
            import io
            doctor_df = pd.read_csv(io.StringIO(doctor_file.getvalue().decode('utf-8')))
            temp_doctor = '/tmp/doctor_temp.csv'
            doctor_df.to_csv(temp_doctor, index=False)
            doctor_path = temp_doctor

    # 重新加载
    load_result = loader.load_all(
        lis_path=lis_path,
        nurse_path=nurse_path,
        doctor_path=doctor_path
    )

    # 加载患者关联数据
    patient_links = None
    if patient_link_file:
        patient_links = load_patient_links(patient_link_file)

    chains = build_chains(
        load_result.lis_records,
        load_result.nurse_records,
        load_result.doctor_records,
        patient_links
    )

    auditor = Auditor()
    audit_result = auditor.audit_chains(chains)
    dept_stats = auditor.stats_by_department(chains)
    time_period_stats = auditor.stats_by_time_period(chains)
    test_type_stats = auditor.stats_by_test_type(chains)
    doctor_stats = auditor.stats_by_doctor(chains)
    summary_stats = auditor.stats_summary(chains)

    return chains, audit_result, dept_stats, time_period_stats, test_type_stats, doctor_stats, summary_stats


def load_patient_links(patient_link_file) -> list:
    """
    从上传的CSV文件加载患者ID关联数据

    Args:
        patient_link_file: 上传的患者关联数据文件

    Returns:
        list: PatientLink对象列表
    """
    import io
    from src.models import PatientLink

    # 读取CSV文件
    if hasattr(patient_link_file, 'name') and os.path.exists(patient_link_file.name):
        df = pd.read_csv(patient_link_file.name)
    else:
        df = pd.read_csv(io.StringIO(patient_link_file.getvalue().decode('utf-8')))

    patient_links = []
    errors = []

    # 字段映射
    field_mapping = {
        'outpatient_id': 'outpatient_id',
        'inpatient_id': 'inpatient_id',
        'patient_name': 'patient_name',
        'link_type': 'link_type',
        'confidence': 'confidence',
        # 别名
        'outpatientNo': 'outpatient_id',
        'inpatientNo': 'inpatient_id',
        'name': 'patient_name',
        'type': 'link_type',
        'conf': 'confidence',
    }

    # 标准化列名
    df.columns = [field_mapping.get(col.strip(), col.strip()) for col in df.columns]

    for idx, row in df.iterrows():
        try:
            outpatient_id = str(row.get('outpatient_id', '')).strip()
            inpatient_id = str(row.get('inpatient_id', '')).strip()
            patient_name = str(row.get('patient_name', '')).strip()
            link_type = str(row.get('link_type', 'none')).strip().lower()
            confidence = float(row.get('confidence', 0.0))

            # 至少需要一个ID
            if not outpatient_id and not inpatient_id:
                errors.append(f"行{idx+2}: 缺少患者ID（outpatient_id和inpatient_id都为空）")
                continue

            # 验证confidence范围
            if confidence < 0 or confidence > 1:
                errors.append(f"行{idx+2}: confidence值{confidence}超出[0,1]范围，已修正为0")
                confidence = 0.0

            # 标准化link_type
            if link_type not in ['exact', 'fuzzy', 'none']:
                link_type = 'none'

            patient_link = PatientLink(
                outpatient_id=outpatient_id if outpatient_id else "",
                inpatient_id=inpatient_id if inpatient_id else "",
                patient_name=patient_name if patient_name else "",
                link_confidence=confidence
            )
            patient_links.append(patient_link)

        except Exception as e:
            errors.append(f"行{idx+2}: 解析错误 - {str(e)}")

    if errors:
        error_msg = "; ".join(errors[:5])  # 只显示前5个错误
        if len(errors) > 5:
            error_msg += f" ... (共{len(errors)}个错误)"
        st.warning(f"患者关联数据部分记录有问题: {error_msg}")

    return patient_links


def validate_uploaded_file(file, file_type: str) -> tuple:
    """
    验证上传的文件格式和内容

    Args:
        file: 上传的文件对象
        file_type: 文件类型 ('lis', 'nurse', 'doctor', 'patient_link')

    Returns:
        tuple: (is_valid, error_message)
    """
    if file is None:
        return True, ""  # 可选文件允许为空

    try:
        import io

        # 读取文件内容
        if hasattr(file, 'name') and os.path.exists(file.name):
            df = pd.read_csv(file.name)
        else:
            df = pd.read_csv(io.StringIO(file.getvalue().decode('utf-8')))

        # 检查是否为空
        if df.empty:
            return False, "文件为空或没有有效数据"

        # 根据文件类型验证必需字段
        required_fields = {
            'lis': ['patient_id', 'patient_name', 'test_item'],
            'nurse': ['linked_patient_id', 'confirm_time'],
            'doctor': ['linked_patient_id', 'handling_time'],
            'patient_link': ['outpatient_id', 'inpatient_id']  # 至少需要一个
        }

        fields = required_fields.get(file_type, [])

        # 对于patient_link，至少需要一个ID字段
        if file_type == 'patient_link':
            has_outpatient = 'outpatient_id' in df.columns
            has_inpatient = 'inpatient_id' in df.columns
            if not (has_outpatient or has_inpatient):
                # 尝试使用常见的别名
                cols_lower = [c.lower() for c in df.columns]
                if 'outpatientno' in cols_lower or 'mzid' in cols_lower:
                    return True, ""  # 字段名不同但存在
                if 'inpatientno' in cols_lower or 'zyid' in cols_lower:
                    return True, ""  # 字段名不同但存在
                return False, f"缺少患者ID字段（outpatient_id 或 inpatient_id）"
        else:
            # 检查必需字段
            missing_fields = [f for f in fields if f not in df.columns]
            if missing_fields:
                return False, f"缺少必需字段: {', '.join(missing_fields)}"

        return True, ""

    except pd.errors.EmptyDataError:
        return False, "文件为空或格式不正确"
    except pd.errors.ParserError:
        return False, "CSV格式解析错误，请检查文件格式"
    except UnicodeDecodeError:
        return False, "文件编码错误，请使用UTF-8编码的CSV文件"
    except Exception as e:
        return False, f"文件读取错误: {str(e)}"


def chains_to_dataframe(chains: List[CriticalValueChain]) -> pd.DataFrame:
    """将状态链转换为DataFrame"""
    data = []
    for chain in chains:
        cve = chain.critical_value_event
        timeout_infos = []
        is_timeout = False
        is_critical = False

        auditor = Auditor()
        timeouts = auditor.check_timeouts(chain)
        for t in timeouts:
            if t.is_timeout:
                is_timeout = True
            if t.is_critical:
                is_critical = True
            timeout_infos.append(f"{t.source_state}→{t.target_state}: +{t.overtime_minutes}分钟")

        data.append({
            "链ID": chain.chain_id,
            "患者ID": chain.patient_id,
            "患者姓名": chain.patient_name,
            "当前状态": chain.current_state.value,
            "是否闭环": "是" if chain.is_closed else "否",
            "是否超时": "是" if is_timeout else "否",
            "是否严重超时": "是" if is_critical else "否",
            "检验项目": cve.test_item if cve else "",
            "危急值": cve.critical_value if cve else "",
            "结果值": cve.result_value if cve else "",
            "单位": cve.unit if cve else "",
            "推送科室": cve.push_department if cve else "",
            "推送医生": cve.push_doctor if cve else "",
            "开始时间": cve.report_time if cve else None,
            "结束时间": chain.closed_at if chain.closed_at else None,
            "总时长(分钟)": round(chain.elapsed_minutes, 2) if chain.elapsed_minutes else None,
            "超时环节": "; ".join(timeout_infos) if timeout_infos else "",
        })
    return pd.DataFrame(data)


def main():
    st.set_page_config(
        page_title="危急值响应链审计系统",
        page_icon="🏥",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # 标题
    st.title("🏥 危急值响应链审计系统")
    st.markdown("### Critical-Value-Chain-Auditor Dashboard")

    # 侧边栏 - 数据上传
    st.sidebar.header("📂 数据上传")
    st.sidebar.markdown("上传CSV格式的数据文件")

    lis_file = st.sidebar.file_uploader(
        "LIS危急值数据 (必填)",
        type=['csv'],
        help="上传LIS系统导出的危急值记录CSV文件"
    )

    nurse_file = st.sidebar.file_uploader(
        "护理确认数据 (可选)",
        type=['csv'],
        help="上传护理系统导出的确认记录CSV文件"
    )

    doctor_file = st.sidebar.file_uploader(
        "医生处理数据 (可选)",
        type=['csv'],
        help="上传EMR系统导出的处理记录CSV文件"
    )

    patient_link_file = st.sidebar.file_uploader(
        "患者ID关联数据 (可选)",
        type=['csv'],
        help="上传患者门诊ID与住院ID关联记录CSV文件，用于关联不同数据源中的患者"
    )

    # 全局筛选器（仅在数据加载后显示）
    if st.session_state.data_loaded and all_chains:
        st.sidebar.divider()
        st.sidebar.header("🔍 全局筛选器")

        # 获取所有链的DataFrame用于提取筛选选项
        df_all = chains_to_dataframe(all_chains)

        # 1. 科室多选筛选器
        all_departments = sorted(df_all["推送科室"].dropna().unique().tolist())
        default_depts = all_departments[:5] if len(all_departments) > 5 else all_departments
        selected_departments = st.sidebar.multiselect(
            "推送科室",
            options=all_departments,
            default=default_depts,
            help="选择要查看的科室（留空或全选表示全部）"
        )

        # 2. 时间范围选择器
        st.sidebar.subheader("📅 时间范围")
        col_start, col_end = st.sidebar.columns(2)
        with col_start:
            start_date = st.date_input(
                "开始日期",
                value=None,
                help="筛选开始日期（留空表示不限制）"
            )
        with col_end:
            end_date = st.date_input(
                "结束日期",
                value=None,
                help="筛选结束日期（留空表示不限制）"
            )

        # 3. 超时类型筛选
        timeout_options = ["全部", "仅超时", "仅未闭环", "超时且未闭环"]
        selected_timeout_type = st.sidebar.selectbox(
            "超时类型",
            options=timeout_options,
            index=0,
            help="按超时状态筛选"
        )

        # 4. 检验项目类型多选筛选器
        all_test_types = sorted(df_all["检验项目"].dropna().unique().tolist())
        selected_test_types = st.sidebar.multiselect(
            "检验项目类型",
            options=all_test_types,
            default=all_test_types,
            help="选择要查看的检验项目类型（留空或全选表示全部）"
        )

        # 5. 关键字搜索
        search_term = st.sidebar.text_input(
            "🔎 关键字搜索",
            value="",
            help="搜索患者姓名、链ID、推送医生（支持模糊匹配）"
        )

        # 保存筛选状态
        st.session_state.filter_department = selected_departments
        st.session_state.filter_start_date = start_date
        st.session_state.filter_end_date = end_date
        st.session_state.filter_timeout_type = selected_timeout_type
        st.session_state.filter_test_type = selected_test_types
        st.session_state.filter_search = search_term
        st.session_state.filter_initialized = True

        # 应用全局筛选函数
        def apply_global_filters(chains, departments, start_date, end_date,
                                 timeout_type, test_types, search):
            """应用全局筛选条件到链列表"""
            if not chains:
                return chains

            df = chains_to_dataframe(chains)

            # 科室筛选
            if departments:
                df = df[df["推送科室"].isin(departments)]

            # 时间范围筛选
            if start_date:
                start_datetime = datetime.combine(start_date, datetime.min.time())
                df = df[df["开始时间"] >= start_datetime]
            if end_date:
                end_datetime = datetime.combine(end_date, datetime.max.time())
                df = df[df["开始时间"] <= end_datetime]

            # 超时类型筛选
            if timeout_type == "仅超时":
                df = df[df["是否超时"] == "是"]
            elif timeout_type == "仅未闭环":
                df = df[df["是否闭环"] == "否"]
            elif timeout_type == "超时且未闭环":
                df = df[(df["是否超时"] == "是") | (df["是否闭环"] == "否")]

            # 检验项目类型筛选
            if test_types:
                df = df[df["检验项目"].isin(test_types)]

            # 关键字搜索
            if search:
                search_lower = search.lower()
                df = df[
                    df["患者姓名"].str.lower().str.contains(search_lower, na=False) |
                    df["链ID"].str.lower().str.contains(search_lower, na=False) |
                    df["推送医生"].str.lower().str.contains(search_lower, na=False)
                ]

            # 返回筛选后的链ID列表
            filtered_chain_ids = df["链ID"].tolist()

            # 根据筛选后的ID返回链列表（保持原始顺序）
            chain_map = {chain.chain_id: chain for chain in chains}
            return [chain_map[cid] for cid in filtered_chain_ids if cid in chain_map]

        # 应用全局筛选获取筛选后的链
        filtered_chains = apply_global_filters(
            all_chains,
            st.session_state.filter_department,
            st.session_state.filter_start_date,
            st.session_state.filter_end_date,
            st.session_state.filter_timeout_type,
            st.session_state.filter_test_type,
            st.session_state.filter_search
        )

        # 显示筛选结果统计
        st.sidebar.divider()
        st.sidebar.caption(f"**筛选结果: {len(filtered_chains)} / {len(all_chains)} 条链**")

        # 重置筛选按钮
        if st.sidebar.button("🔄 重置筛选"):
            st.session_state.filter_department = []
            st.session_state.filter_start_date = None
            st.session_state.filter_end_date = None
            st.session_state.filter_timeout_type = "全部"
            st.session_state.filter_test_type = []
            st.session_state.filter_search = ""
            st.rerun()

        # 筛选统计信息
        if filtered_chains:
            filtered_auditor = Auditor()
            filtered_audit_result = filtered_auditor.audit_chains(filtered_chains)
            filtered_summary = filtered_auditor.stats_summary(filtered_chains)
        else:
            filtered_audit_result = None
            filtered_summary = None
    else:
        # 数据未加载时，使用全部链（空列表）
        filtered_chains = all_chains
        filtered_audit_result = st.session_state.audit_result
        filtered_summary = st.session_state.summary_stats

    # 文件格式说明
    with st.sidebar.expander("📋 数据格式说明"):
        st.markdown("""
        **LIS危急值数据（必填）**
        - patient_id, patient_name, test_item, critical_value, result_value, unit, report_time, push_department, push_doctor

        **护理确认数据（可选）**
        - linked_lis_id, linked_patient_id, confirm_time, confirmer_id, confirmer_name, confirm_method

        **医生处理数据（可选）**
        - linked_patient_id, handling_time, doctor_id, doctor_name, consultation_summary, handling_result

        **患者ID关联数据（可选）**
        - outpatient_id, inpatient_id, patient_name, link_type, confidence
        """)

    # 加载示例数据按钮
    use_sample_data = st.sidebar.button("📊 使用示例数据")

    # 初始化会话状态
    if 'data_loaded' not in st.session_state:
        st.session_state.data_loaded = False
        st.session_state.chains = None
        st.session_state.audit_result = None
        st.session_state.dept_stats = None
        st.session_state.time_period_stats = None
        st.session_state.test_type_stats = None
        st.session_state.doctor_stats = None
        st.session_state.summary_stats = None
        st.session_state.patient_links = None
        st.session_state.load_errors = []

    # 初始化筛选状态
    if 'filter_initialized' not in st.session_state:
        st.session_state.filter_initialized = False
        st.session_state.filter_department = []
        st.session_state.filter_start_date = None
        st.session_state.filter_end_date = None
        st.session_state.filter_timeout_type = "全部"
        st.session_state.filter_test_type = []
        st.session_state.filter_search = ""

    # 获取所有链数据（用于筛选）
    all_chains = st.session_state.chains if st.session_state.data_loaded else None

    # 加载数据
    if lis_file is not None or use_sample_data:
        with st.spinner("正在加载和处理数据..."):
            try:
                # 验证LIS文件
                if not use_sample_data and lis_file is not None:
                    is_valid, error_msg = validate_uploaded_file(lis_file, 'lis')
                    if not is_valid:
                        st.error(f"❌ LIS文件验证失败: {error_msg}")
                        st.session_state.data_loaded = False
                        st.stop()

                # 验证护理确认文件（如果提供）
                if not use_sample_data and nurse_file is not None:
                    is_valid, error_msg = validate_uploaded_file(nurse_file, 'nurse')
                    if not is_valid:
                        st.error(f"❌ 护理确认文件验证失败: {error_msg}")
                        st.session_state.data_loaded = False
                        st.stop()

                # 验证医生处理文件（如果提供）
                if not use_sample_data and doctor_file is not None:
                    is_valid, error_msg = validate_uploaded_file(doctor_file, 'doctor')
                    if not is_valid:
                        st.error(f"❌ 医生处理文件验证失败: {error_msg}")
                        st.session_state.data_loaded = False
                        st.stop()

                # 验证患者关联文件（如果提供）
                patient_links = None
                if not use_sample_data and patient_link_file is not None:
                    is_valid, error_msg = validate_uploaded_file(patient_link_file, 'patient_link')
                    if not is_valid:
                        st.error(f"❌ 患者关联文件验证失败: {error_msg}")
                        st.session_state.data_loaded = False
                        st.stop()
                    # 加载患者关联数据
                    patient_links = load_patient_links(patient_link_file)

                if use_sample_data:
                    # 使用示例数据
                    project_dir = os.path.dirname(os.path.abspath(__file__))
                    lis_path = os.path.join(project_dir, 'data', 'lis_critical_values.csv')
                    nurse_path = os.path.join(project_dir, 'data', 'nurse_confirmations.csv')
                    doctor_path = os.path.join(project_dir, 'data', 'emr_handlings.csv')
                    patient_link_path = os.path.join(project_dir, 'data', 'sample_patient_links.csv')

                    loader = MultiSourceLoader()
                    load_result = loader.load_all(lis_path, nurse_path, doctor_path)

                    # 加载示例患者关联数据
                    if os.path.exists(patient_link_path):
                        patient_links_df = pd.read_csv(patient_link_path)
                        patient_links = []
                        from src.models import PatientLink
                        for _, row in patient_links_df.iterrows():
                            pl = PatientLink(
                                outpatient_id=str(row.get('outpatient_id', '')).strip(),
                                inpatient_id=str(row.get('inpatient_id', '')).strip(),
                                patient_name=str(row.get('patient_name', '')).strip(),
                                link_confidence=float(row.get('confidence', 0.0))
                            )
                            patient_links.append(pl)

                    chains = build_chains(
                        load_result.lis_records,
                        load_result.nurse_records,
                        load_result.doctor_records,
                        patient_links
                    )

                    auditor = Auditor()
                    audit_result = auditor.audit_chains(chains)
                    dept_stats = auditor.stats_by_department(chains)
                    time_period_stats = auditor.stats_by_time_period(chains)
                    test_type_stats = auditor.stats_by_test_type(chains)
                    doctor_stats = auditor.stats_by_doctor(chains)
                    summary_stats = auditor.stats_summary(chains)
                else:
                    # 使用上传的文件
                    chains, audit_result, dept_stats, time_period_stats, test_type_stats, doctor_stats, summary_stats = load_data(
                        lis_file, nurse_file, doctor_file, patient_link_file
                    )

                # 保存到会话状态
                st.session_state.data_loaded = True
                st.session_state.chains = chains
                st.session_state.audit_result = audit_result
                st.session_state.dept_stats = dept_stats
                st.session_state.time_period_stats = time_period_stats
                st.session_state.test_type_stats = test_type_stats
                st.session_state.doctor_stats = doctor_stats
                st.session_state.summary_stats = summary_stats
                st.session_state.patient_links = patient_links

                # 显示加载统计信息
                if patient_links:
                    st.success(f"✅ 数据加载成功！共加载 {len(chains)} 条链，{len(patient_links)} 条患者关联记录")
                else:
                    st.success(f"✅ 数据加载成功！共加载 {len(chains)} 条链")

            except Exception as e:
                st.error(f"❌ 数据加载失败: {str(e)}")
                st.session_state.data_loaded = False

    # 主页面
    if st.session_state.data_loaded:
        tabs = st.tabs([
            "📊 概览统计",
            "🏥 科室维度",
            "⚠️ 异常链详情",
            "📈 时间趋势",
            "💾 数据导出"
        ])

        # 计算筛选后数据的统计
        if filtered_chains:
            filter_auditor = Auditor()
            filter_audit_result = filter_auditor.audit_chains(filtered_chains)
            filter_dept_stats = filter_auditor.stats_by_department(filtered_chains)
            filter_time_period_stats = filter_auditor.stats_by_time_period(filtered_chains)
            filter_test_type_stats = filter_auditor.stats_by_test_type(filtered_chains)
            filter_doctor_stats = filter_auditor.stats_by_doctor(filtered_chains)
            filter_summary_stats = filter_auditor.stats_summary(filtered_chains)
        else:
            filter_audit_result = None
            filter_dept_stats = None
            filter_time_period_stats = None
            filter_test_type_stats = None
            filter_doctor_stats = None
            filter_summary_stats = None

        # ========== 概览统计页面 ==========
        with tabs[0]:
            st.header("📊 审计概览")

            summary = filter_summary_stats if filter_summary_stats else st.session_state.summary_stats
            audit_result = filter_audit_result if filter_audit_result else st.session_state.audit_result

            # 统计卡片
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric(
                    label="总链数",
                    value=summary.get('total_chains', 0),
                    delta=None
                )
            with col2:
                closure_rate = summary.get('closure_rate', 0)
                st.metric(
                    label="闭环率",
                    value=f"{closure_rate:.1f}%",
                    delta=None
                )
            with col3:
                timeout_rate = summary.get('timeout_rate', 0)
                st.metric(
                    label="超时率",
                    value=f"{timeout_rate:.1f}%",
                    delta="⚠️ 超时" if timeout_rate > 20 else None
                )
            with col4:
                avg_duration = summary.get('avg_total_duration_minutes', 0)
                st.metric(
                    label="平均处理时长",
                    value=f"{avg_duration:.1f}分钟",
                    delta=None
                )

            st.divider()

            # 详细统计
            col1, col2 = st.columns(2)

            with col1:
                st.subheader("📋 审计结果汇总")
                df_summary = pd.DataFrame({
                    "指标": ["总链数", "已闭环", "未闭环", "超时链", "严重超时链"],
                    "数量": [
                        audit_result.total_chains,
                        audit_result.closed_chains,
                        audit_result.unclosed_chains,
                        audit_result.timeout_chains,
                        audit_result.critical_timeout_chains,
                    ]
                })
                st.dataframe(df_summary, use_container_width=True, hide_index=True)

            with col2:
                st.subheader("📈 响应时间统计")
                avg_times = summary.get('avg_response_times', {})
                if avg_times:
                    df_times = pd.DataFrame([
                        {"环节": k.replace('_', '→').title(), "平均时长(分钟)": v}
                        for k, v in avg_times.items()
                    ])
                    st.dataframe(df_times, use_container_width=True, hide_index=True)

            st.divider()

            # 超时详情
            if audit_result.timeout_details:
                st.subheader("⚠️ 超时事件详情")
                timeout_data = []
                for t in audit_result.timeout_details:
                    timeout_data.append({
                        "链ID": t.chain_id,
                        "患者姓名": t.patient_name,
                        "转换": f"{t.source_state} → {t.target_state}",
                        "时长(分钟)": t.duration_minutes,
                        "阈值(分钟)": t.threshold_minutes,
                        "超时(分钟)": t.overtime_minutes,
                        "严重程度": "🔴 严重" if t.is_critical else "🟡 超时"
                    })
                df_timeout = pd.DataFrame(timeout_data)
                st.dataframe(df_timeout, use_container_width=True, hide_index=True)
            else:
                st.info("✅ 暂无超时事件")

        # ========== 科室维度页面 ==========
        with tabs[1]:
            st.header("🏥 科室维度分析")

            dept_stats = filter_dept_stats if filter_dept_stats else st.session_state.dept_stats
            departments = dept_stats.get('departments', []) if dept_stats else []

            if departments:
                # 科室选择器
                dept_names = [d['department'] for d in departments]
                selected_depts = st.multiselect(
                    "选择科室",
                    options=dept_names,
                    default=dept_names[:5] if len(dept_names) > 5 else dept_names
                )

                # 过滤数据
                filtered_depts = [d for d in departments if d['department'] in selected_depts]

                if filtered_depts:
                    # 科室统计表
                    st.subheader("📊 科室统计表")
                    df_dept = pd.DataFrame(filtered_depts)
                    display_cols = ['department', 'total_count', 'closed_count', 'unclosed_count',
                                    'closure_rate', 'timeout_count', 'timeout_rate', 'avg_duration_minutes']
                    df_display = df_dept[[c for c in display_cols if c in df_dept.columns]].copy()
                    df_display.columns = ['科室', '总数', '已闭环', '未闭环', '闭环率(%)', '超时数', '超时率(%)', '平均时长(分钟)']
                    st.dataframe(df_display, use_container_width=True, hide_index=True)

                    # 图表
                    col1, col2 = st.columns(2)

                    with col1:
                        st.subheader("📊 科室闭环率对比")
                        fig_closure = px.bar(
                            df_display,
                            x='科室',
                            y='闭环率(%)',
                            color='闭环率(%)',
                            color_continuous_scale='RdYlGn',
                            range_color=[0, 100]
                        )
                        fig_closure.update_layout(height=400)
                        st.plotly_chart(fig_closure, use_container_width=True)

                    with col2:
                        st.subheader("⚠️ 科室超时率对比")
                        fig_timeout = px.bar(
                            df_display,
                            x='科室',
                            y='超时率(%)',
                            color='超时率(%)',
                            color_continuous_scale='Reds'
                        )
                        fig_timeout.update_layout(height=400)
                        st.plotly_chart(fig_timeout, use_container_width=True)

                    # 平均处理时长
                    st.subheader("⏱️ 科室平均处理时长")
                    fig_duration = px.bar(
                        df_display,
                        x='科室',
                        y='平均时长(分钟)',
                        color='平均时长(分钟)',
                        color_continuous_scale='Blues'
                    )
                    fig_duration.update_layout(height=400)
                    st.plotly_chart(fig_duration, use_container_width=True)
            else:
                st.info("暂无科室统计数据")

        # ========== 异常链详情页面 ==========
        with tabs[2]:
            st.header("⚠️ 异常链详情")

            chains = filtered_chains if filtered_chains else []
            df_chains = chains_to_dataframe(chains) if chains else pd.DataFrame()

            # 筛选器
            col1, col2, col3 = st.columns(3)

            with col1:
                filter_status = st.selectbox(
                    "闭环状态",
                    ["全部", "已闭环", "未闭环"]
                )

            with col2:
                filter_timeout = st.selectbox(
                    "超时状态",
                    ["全部", "超时", "未超时"]
                )

            with col3:
                filter_critical = st.selectbox(
                    "严重程度",
                    ["全部", "严重超时", "一般超时", "正常"]
                )

            # 应用筛选
            df_filtered = df_chains.copy()

            if filter_status != "全部":
                df_filtered = df_filtered[df_filtered["是否闭环"] == filter_status]

            if filter_timeout == "超时":
                df_filtered = df_filtered[df_filtered["是否超时"] == "是"]
            elif filter_timeout == "未超时":
                df_filtered = df_filtered[df_filtered["是否超时"] == "否"]

            if filter_critical == "严重超时":
                df_filtered = df_filtered[df_filtered["是否严重超时"] == "是"]
            elif filter_critical == "一般超时":
                df_filtered = df_filtered[(df_filtered["是否超时"] == "是") & (df_filtered["是否严重超时"] == "否")]
            elif filter_critical == "正常":
                df_filtered = df_filtered[df_filtered["是否超时"] == "否"]

            # 搜索框
            search_term = st.text_input("🔍 搜索患者姓名或链ID", "")

            if search_term:
                df_filtered = df_filtered[
                    df_filtered["患者姓名"].str.contains(search_term, na=False) |
                    df_filtered["链ID"].str.contains(search_term, na=False)
                ]

            # 显示统计
            st.markdown(f"**共找到 {len(df_filtered)} 条异常链**")

            # 异常链表格
            if not df_filtered.empty:
                display_cols = ["链ID", "患者姓名", "检验项目", "当前状态", "是否闭环",
                               "是否超时", "推送科室", "总时长(分钟)"]
                st.dataframe(
                    df_filtered[display_cols],
                    use_container_width=True,
                    hide_index=True
                )

                # 详情展开
                st.subheader("📋 异常链详情")
                for _, row in df_filtered.iterrows():
                    with st.expander(f"链ID: {row['链ID']} - {row['患者姓名']}"):
                        col_info = st.columns(2)
                        with col_info[0]:
                            st.write(f"**患者ID:** {row['患者ID']}")
                            st.write(f"**检验项目:** {row['检验项目']}")
                            st.write(f"**危急值:** {row['危急值']} {row['单位']}")
                            st.write(f"**结果值:** {row['结果值']}")
                        with col_info[1]:
                            st.write(f"**推送科室:** {row['推送科室']}")
                            st.write(f"**推送医生:** {row['推送医生']}")
                            st.write(f"**当前状态:** {row['当前状态']}")
                            st.write(f"**是否闭环:** {row['是否闭环']}")
                            st.write(f"**总时长:** {row['总时长(分钟)']} 分钟")
                        if row.get('超时环节'):
                            st.warning(f"**超时环节:** {row['超时环节']}")
            else:
                st.info("✅ 没有符合条件的异常链")

        # ========== 时间趋势页面 ==========
        with tabs[3]:
            st.header("📈 时间趋势分析")

            time_period_stats = filter_time_period_stats if filter_time_period_stats else st.session_state.time_period_stats
            periods = time_period_stats.get('periods', []) if time_period_stats else []

            if periods:
                # 时段统计表
                st.subheader("⏰ 各时段统计")
                df_period = pd.DataFrame(periods)
                display_periods = df_period[['period', 'total_count', 'timeout_count',
                                             'timeout_rate', 'critical_timeout_count', 'critical_timeout_rate',
                                             'avg_lis_to_nurse_minutes', 'avg_nurse_to_doctor_minutes']].copy()
                display_periods.columns = ['时段', '总数', '超时数', '超时率(%)',
                                           '严重超时数', '严重超时率(%)',
                                           'LIS→护士平均(分钟)', '护士→医生平均(分钟)']
                st.dataframe(display_periods, use_container_width=True, hide_index=True)

                # 时段分布图
                col1, col2 = st.columns(2)

                with col1:
                    st.subheader("📊 各时段危急值数量")
                    fig_count = px.bar(
                        display_periods,
                        x='时段',
                        y='总数',
                        color='总数',
                        color_continuous_scale='Viridis'
                    )
                    fig_count.update_layout(height=400)
                    st.plotly_chart(fig_count, use_container_width=True)

                with col2:
                    st.subheader("⚠️ 各时段超时率对比")
                    fig_timeout_rate = px.bar(
                        display_periods,
                        x='时段',
                        y='超时率(%)',
                        color='超时率(%)',
                        color_continuous_scale='Reds'
                    )
                    fig_timeout_rate.update_layout(height=400)
                    st.plotly_chart(fig_timeout_rate, use_container_width=True)

                # 响应时间趋势
                st.subheader("⏱️ 各环节平均响应时间")
                fig_response = go.Figure()
                fig_response.add_trace(go.Bar(
                    name='LIS→护士(分钟)',
                    x=display_periods['时段'],
                    y=display_periods['LIS→护士平均(分钟)'],
                    marker_color='steelblue'
                ))
                fig_response.add_trace(go.Bar(
                    name='护士→医生(分钟)',
                    x=display_periods['时段'],
                    y=display_periods['护士→医生平均(分钟)'],
                    marker_color='darkorange'
                ))
                fig_response.update_layout(height=400, barmode='group')
                st.plotly_chart(fig_response, use_container_width=True)
            else:
                st.info("暂无时段统计数据")

            # 检验项目统计
            test_type_stats = filter_test_type_stats if filter_test_type_stats else st.session_state.test_type_stats
            test_types = test_type_stats.get('test_types', [])

            if test_types:
                st.divider()
                st.subheader("🧪 检验项目分布")
                df_test = pd.DataFrame(test_types)

                if not df_test.empty:
                    # 取前10个项目
                    df_test_top = df_test.head(10)

                    fig_test = px.pie(
                        df_test_top,
                        values='total_count',
                        names='test_item',
                        title='检验项目分布 (Top 10)'
                    )
                    fig_test.update_layout(height=500)
                    st.plotly_chart(fig_test, use_container_width=True)

                    # 检验项目统计表
                    st.subheader("📊 检验项目统计表")
                    display_test = df_test_top[['test_item', 'total_count', 'closed_count',
                                                  'closure_rate', 'timeout_count', 'timeout_rate',
                                                  'avg_duration_minutes']].copy()
                    display_test.columns = ['检验项目', '总数', '已闭环', '闭环率(%)',
                                            '超时数', '超时率(%)', '平均时长(分钟)']
                    st.dataframe(display_test, use_container_width=True, hide_index=True)
            else:
                st.info("暂无检验项目统计数据")

        # ========== 数据导出页面 ==========
        with tabs[4]:
            st.header("💾 数据导出")

            st.subheader("📤 导出审计报告")

            export_format = st.selectbox(
                "选择导出格式",
                ["CSV", "JSON", "Excel"]
            )

            chains = filtered_chains if filtered_chains else []
            audit_result = filter_audit_result if filter_audit_result else st.session_state.audit_result
            dept_stats = filter_dept_stats if filter_dept_stats else st.session_state.dept_stats

            if st.button("📥 生成导出文件"):
                with st.spinner("正在生成导出文件..."):
                    if export_format == "CSV":
                        df_chains = chains_to_dataframe(chains)
                        csv_data = df_chains.to_csv(index=False)
                        st.download_button(
                            label="下载 CSV 文件",
                            data=csv_data,
                            file_name="audit_chains.csv",
                            mime="text/csv"
                        )
                        st.success("✅ CSV 文件已生成")

                    elif export_format == "JSON":
                        import json
                        from datetime import datetime

                        # 转换chains为可序列化格式
                        chains_data = []
                        for chain in chains:
                            cve = chain.critical_value_event
                            chain_dict = {
                                "chain_id": chain.chain_id,
                                "patient_id": chain.patient_id,
                                "patient_name": chain.patient_name,
                                "current_state": chain.current_state.value,
                                "is_closed": chain.is_closed,
                                "is_timeout": any(
                                    Auditor().check_timeouts(chain)[i].is_timeout
                                    for i in range(len(Auditor().check_timeouts(chain)))
                                ) if Auditor().check_timeouts(chain) else False,
                                "events": [
                                    {
                                        "event_type": e.event_type.value,
                                        "source_state": e.source_state.value,
                                        "target_state": e.target_state.value,
                                        "timestamp": e.timestamp.strftime("%Y-%m-%d %H:%M:%S") if e.timestamp else None,
                                        "record_id": e.record_id,
                                    }
                                    for e in chain.events
                                ],
                                "critical_value_event": {
                                    "test_item": cve.test_item if cve else None,
                                    "critical_value": cve.critical_value if cve else None,
                                    "result_value": cve.result_value if cve else None,
                                    "unit": cve.unit if cve else None,
                                    "push_department": cve.push_department if cve else None,
                                } if cve else None,
                                "elapsed_minutes": chain.elapsed_minutes,
                            }
                            chains_data.append(chain_dict)

                        json_data = json.dumps(chains_data, ensure_ascii=False, indent=2)
                        st.download_button(
                            label="下载 JSON 文件",
                            data=json_data,
                            file_name="audit_report.json",
                            mime="application/json"
                        )
                        st.success("✅ JSON 文件已生成")

                    elif export_format == "Excel":
                        try:
                            from io import BytesIO
                            df_chains = chains_to_dataframe(chains)

                            output = BytesIO()
                            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                                df_chains.to_excel(writer, sheet_name='异常链详情', index=False)

                                # 科室统计
                                if dept_stats.get('departments'):
                                    df_dept = pd.DataFrame(dept_stats['departments'])
                                    df_dept.to_excel(writer, sheet_name='科室统计', index=False)

                            st.download_button(
                                label="下载 Excel 文件",
                                data=output.getvalue(),
                                file_name="audit_report.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                            )
                            st.success("✅ Excel 文件已生成")
                        except ImportError:
                            st.error("请先安装 openpyxl: pip install openpyxl")

            st.divider()

            # 报告预览
            st.subheader("📄 快速预览")

            preview_data = st.selectbox(
                "选择预览内容",
                ["概览统计", "异常链", "科室统计", "时段统计"]
            )

            if preview_data == "概览统计":
                summary = st.session_state.summary_stats
                st.json(summary)

            elif preview_data == "异常链":
                chains = st.session_state.chains
                df_chains = chains_to_dataframe(chains)
                st.dataframe(df_chains, use_container_width=True, hide_index=True)

            elif preview_data == "科室统计":
                dept_stats = st.session_state.dept_stats
                if dept_stats.get('departments'):
                    df_dept = pd.DataFrame(dept_stats['departments'])
                    st.dataframe(df_dept, use_container_width=True, hide_index=True)
                else:
                    st.info("暂无科室统计数据")

            elif preview_data == "时段统计":
                time_period_stats = st.session_state.time_period_stats
                if time_period_stats.get('periods'):
                    df_period = pd.DataFrame(time_period_stats['periods'])
                    st.dataframe(df_period, use_container_width=True, hide_index=True)
                else:
                    st.info("暂无时段统计数据")

    else:
        # 没有数据时显示欢迎页面
        st.info("👈 请在侧边栏上传CSV数据文件或点击「使用示例数据」开始分析")
        st.markdown("""
        ### 使用说明

        1. **上传数据文件**
           - LIS危急值数据（必填）：CSV格式，包含患者信息、检验项目、危急值等
           - 护理确认数据（可选）：CSV格式，包含护士确认记录
           - 医生处理数据（可选）：CSV格式，包含医生处理记录

        2. **数据格式要求**
           - CSV文件应包含表头
           - 时间格式：YYYY-MM-DD HH:MM:SS
           - 字符编码：UTF-8

        3. **分析维度**
           - 📊 概览统计：整体审计结果和关键指标
           - 🏥 科室维度：各科室危急值响应情况
           - ⚠️ 异常链详情：超时和未闭环链详情
           - 📈 时间趋势：按时段分析响应时间
           - 💾 数据导出：导出各种格式的报告

        ### 下载示例数据
        如需测试，可点击侧边栏的「使用示例数据」按钮加载内置示例数据。
        """)


if __name__ == "__main__":
    main()
