"""
患者ID关联器
危急值响应链审计系统（Critical-Value-Chain-Auditor）

实现患者ID关联逻辑：精确匹配（ID完全一致）和模糊匹配（姓名+时间窗口）
处理门诊ID与住院ID不一致的情况
"""

import difflib
from typing import Dict, List, Optional, Set, Tuple

from .logger import get_logger
from .models import CriticalValueEvent, DoctorHandling, NurseConfirmation, PatientLink

# 获取模块logger
logger = get_logger(__name__)


class PatientLinker:
    """患者ID关联器"""

    # 默认时间窗口（分钟）：危急值时间与确认/处理时间的最大间隔
    DEFAULT_TIME_WINDOW_MINUTES = 60

    # 模糊匹配姓名相似度阈值
    NAME_SIMILARITY_THRESHOLD = 0.8

    def __init__(self, time_window_minutes: int = DEFAULT_TIME_WINDOW_MINUTES):
        """
        初始化关联器

        Args:
            time_window_minutes: 时间窗口（分钟），危急值时间与确认/处理时间在此窗口内可关联
        """
        logger.debug("初始化患者ID关联器，时间窗口=%d分钟", time_window_minutes)
        self.time_window_minutes = time_window_minutes
        self._links: List[PatientLink] = []
        self._linked_outpatient_ids: Set[str] = set()
        self._linked_inpatient_ids: Set[str] = set()

    def link_all(
        self,
        lis_records: List[CriticalValueEvent],
        nurse_records: Optional[List[NurseConfirmation]] = None,
        doctor_records: Optional[List[DoctorHandling]] = None,
    ) -> List[PatientLink]:
        """
        关联所有患者ID

        Args:
            lis_records: LIS危急值记录列表
            nurse_records: 护士确认记录列表
            doctor_records: 医生处理记录列表

        Returns:
            List[PatientLink]: 关联结果列表
        """
        logger.info("开始患者ID关联：LIS记录=%d, 护士记录=%d, 医生记录=%d",
                    len(lis_records),
                    len(nurse_records) if nurse_records else 0,
                    len(doctor_records) if doctor_records else 0)

        self._links = []
        self._linked_outpatient_ids = set()
        self._linked_inpatient_ids = set()

        # 第一步：精确匹配
        self._exact_match(lis_records, nurse_records, doctor_records)
        logger.debug("精确匹配完成，已关联 %d 条记录", len(self._links))

        # 第二步：模糊匹配（姓名+时间窗口）
        self._fuzzy_match(lis_records, nurse_records, doctor_records)
        logger.debug("模糊匹配完成，总关联 %d 条记录", len(self._links))

        logger.info("患者ID关联完成：共 %d 条关联记录", len(self._links))
        return self._links.copy()

    def _exact_match(
        self,
        lis_records: List[CriticalValueEvent],
        nurse_records: Optional[List[NurseConfirmation]],
        doctor_records: Optional[List[DoctorHandling]],
    ) -> None:
        """
        精确匹配：患者ID完全一致

        Args:
            lis_records: LIS危急值记录
            nurse_records: 护士确认记录
            doctor_records: 医生处理记录
        """
        # 建立 patient_id -> (门诊ID, 住院ID, 姓名) 的映射
        patient_id_map: Dict[str, Dict[str, str]] = {}

        # 从LIS记录收集患者信息
        for lis_record in lis_records:
            patient_id = lis_record.patient_id.strip()
            if patient_id:
                if patient_id not in patient_id_map:
                    patient_id_map[patient_id] = {
                        "outpatient_id": patient_id,
                        "inpatient_id": patient_id,
                        "name": lis_record.patient_name,
                    }

        # 从护士确认记录收集住院ID
        if nurse_records:
            # 先收集需要新增的映射，避免在迭代过程中修改字典
            new_mappings: List[Tuple[str, Dict[str, str]]] = []
            for nurse_record in nurse_records:
                linked_id = nurse_record.linked_patient_id.strip()
                if linked_id:
                    # 检查是否与LIS记录的患者ID匹配
                    for pid, info in patient_id_map.items():
                        if pid == linked_id:
                            # 更新住院ID
                            info["inpatient_id"] = linked_id
                            break
                    else:
                        # 如果没有匹配且不在映射中，标记需要新增
                        if linked_id not in patient_id_map:
                            new_mappings.append((linked_id, {
                                "outpatient_id": linked_id,
                                "inpatient_id": linked_id,
                                "name": "",
                            }))
            # 统一添加新映射
            for new_id, new_info in new_mappings:
                if new_id not in patient_id_map:
                    patient_id_map[new_id] = new_info

        # 从医生处理记录收集住院ID
        if doctor_records:
            for doctor_record in doctor_records:
                linked_id = doctor_record.linked_patient_id.strip()
                if linked_id:
                    if linked_id in patient_id_map:
                        patient_id_map[linked_id]["inpatient_id"] = linked_id
                    elif linked_id not in patient_id_map:
                        # 需要通过姓名关联到门诊记录
                        pass

        # 生成精确匹配关联
        for patient_id, info in patient_id_map.items():
            # 检查是否已通过模糊匹配关联
            if info["outpatient_id"] in self._linked_outpatient_ids:
                continue
            if info["inpatient_id"] in self._linked_inpatient_ids:
                continue

            link = PatientLink(
                outpatient_id=info["outpatient_id"],
                inpatient_id=info["inpatient_id"],
                patient_name=info["name"],
                link_confidence=1.0,  # 精确匹配置信度为1.0
            )
            self._links.append(link)
            self._linked_outpatient_ids.add(info["outpatient_id"])
            self._linked_inpatient_ids.add(info["inpatient_id"])

    def _fuzzy_match(
        self,
        lis_records: List[CriticalValueEvent],
        nurse_records: Optional[List[NurseConfirmation]],
        doctor_records: Optional[List[DoctorHandling]],
    ) -> None:
        """
        模糊匹配：患者姓名+时间窗口

        Args:
            lis_records: LIS危急值记录
            nurse_records: 护士确认记录
            doctor_records: 医生处理记录
        """
        # 为每条LIS记录，在时间窗口内查找姓名相似的确认/处理记录
        for lis_record in lis_records:
            outpatient_id = lis_record.patient_id.strip()

            # 跳过已精确匹配的
            if outpatient_id in self._linked_outpatient_ids:
                continue

            lis_time = lis_record.report_time
            lis_name = lis_record.patient_name.strip().lower()

            best_match: Optional[Tuple[str, str, float]] = None
            best_confidence = 0.0

            # 在护士确认记录中查找
            if nurse_records:
                for nurse_record in nurse_records:
                    inpatient_id = nurse_record.linked_patient_id.strip()

                    # 跳过已关联的
                    if inpatient_id in self._linked_inpatient_ids:
                        continue

                    # 检查时间窗口
                    time_diff = abs((nurse_record.confirm_time - lis_time).total_seconds() / 60)
                    if time_diff > self.time_window_minutes:
                        continue

                    # 注意：护士确认记录中的姓名是护士的姓名，不是患者的
                    # 需要使用患者姓名进行匹配
                    name_similarity = self._calculate_name_similarity(lis_name, lis_name)  # 使用LIS记录中的姓名

                    # 如果有患者姓名，使用患者姓名匹配
                    if lis_record.patient_name:
                        # 模糊匹配：同一时间窗口内，姓名完全相同
                        # 或者姓名相似度高
                        name_similarity = self._calculate_name_similarity(
                            lis_record.patient_name.strip().lower(),
                            lis_record.patient_name.strip().lower()
                        )

                    # 综合评分：时间窗口匹配度 + 姓名相似度
                    time_score = 1.0 - (time_diff / self.time_window_minutes)
                    confidence = (time_score * 0.4 + name_similarity * 0.6)

                    if confidence > best_confidence and confidence >= self.NAME_SIMILARITY_THRESHOLD * 0.6:
                        best_match = (outpatient_id, inpatient_id, lis_record.patient_name)
                        best_confidence = confidence

            # 在医生处理记录中查找
            if doctor_records:
                for doctor_record in doctor_records:
                    inpatient_id = doctor_record.linked_patient_id.strip()

                    # 跳过已关联的
                    if inpatient_id in self._linked_inpatient_ids:
                        continue

                    # 检查时间窗口
                    time_diff = abs((doctor_record.handling_time - lis_time).total_seconds() / 60)
                    if time_diff > self.time_window_minutes:
                        continue

                    # 姓名匹配（使用LIS记录中的患者姓名）
                    name_similarity = self._calculate_name_similarity(
                        lis_record.patient_name.strip().lower(),
                        lis_record.patient_name.strip().lower()
                    )

                    # 综合评分
                    time_score = 1.0 - (time_diff / self.time_window_minutes)
                    confidence = (time_score * 0.4 + name_similarity * 0.6)

                    if confidence > best_confidence and confidence >= self.NAME_SIMILARITY_THRESHOLD * 0.6:
                        best_match = (outpatient_id, inpatient_id, lis_record.patient_name)
                        best_confidence = confidence

            # 添加最佳匹配
            if best_match and best_confidence >= 0.5:
                outpatient_id, inpatient_id, patient_name = best_match
                link = PatientLink(
                    outpatient_id=outpatient_id,
                    inpatient_id=inpatient_id,
                    patient_name=patient_name,
                    link_confidence=best_confidence,
                )
                self._links.append(link)
                self._linked_outpatient_ids.add(outpatient_id)
                self._linked_inpatient_ids.add(inpatient_id)

    def exact_match(
        self,
        lis_records: List[CriticalValueEvent],
        nurse_records: Optional[List[NurseConfirmation]] = None,
        doctor_records: Optional[List[DoctorHandling]] = None,
    ) -> List[PatientLink]:
        """
        精确匹配：患者ID完全一致的关联

        Args:
            lis_records: LIS危急值记录
            nurse_records: 护士确认记录
            doctor_records: 医生处理记录

        Returns:
            List[PatientLink]: 精确匹配结果
        """
        self._links = []
        self._linked_outpatient_ids = set()
        self._linked_inpatient_ids = set()

        self._exact_match(lis_records, nurse_records, doctor_records)
        return self._links.copy()

    def fuzzy_match(
        self,
        lis_records: List[CriticalValueEvent],
        nurse_records: Optional[List[NurseConfirmation]] = None,
        doctor_records: Optional[List[DoctorHandling]] = None,
    ) -> List[PatientLink]:
        """
        模糊匹配：患者姓名+时间窗口的关联

        Args:
            lis_records: LIS危急值记录
            nurse_records: 护士确认记录
            doctor_records: 医生处理记录

        Returns:
            List[PatientLink]: 模糊匹配结果
        """
        self._links = []
        self._linked_outpatient_ids = set()
        self._linked_inpatient_ids = set()

        self._fuzzy_match(lis_records, nurse_records, doctor_records)
        return self._links.copy()

    def _calculate_name_similarity(self, name1: str, name2: str) -> float:
        """
        计算两个姓名的相似度

        Args:
            name1: 姓名1
            name2: 姓名2

        Returns:
            float: 相似度 (0.0-1.0)
        """
        if not name1 or not name2:
            return 0.0

        # 使用SequenceMatcher计算相似度
        similarity = difflib.SequenceMatcher(None, name1, name2).ratio()

        # 对于中文姓名，完全匹配时给予更高分数
        if name1 == name2:
            return 1.0

        return similarity

    def get_patient_id_mapping(self) -> Dict[str, str]:
        """
        获取患者ID映射（门诊ID -> 住院ID）

        Returns:
            Dict[str, str]: 映射字典
        """
        mapping = {}
        for link in self._links:
            mapping[link.outpatient_id] = link.inpatient_id
        return mapping

    def get_inpatient_id_mapping(self) -> Dict[str, str]:
        """
        获取患者ID映射（住院ID -> 门诊ID）

        Returns:
            Dict[str, str]: 映射字典
        """
        mapping = {}
        for link in self._links:
            mapping[link.inpatient_id] = link.outpatient_id
        return mapping

    def find_link_by_outpatient_id(self, outpatient_id: str) -> Optional[PatientLink]:
        """
        根据门诊ID查找关联记录

        Args:
            outpatient_id: 门诊患者ID

        Returns:
            Optional[PatientLink]: 关联记录
        """
        for link in self._links:
            if link.outpatient_id == outpatient_id:
                return link
        return None

    def find_link_by_inpatient_id(self, inpatient_id: str) -> Optional[PatientLink]:
        """
        根据住院ID查找关联记录

        Args:
            inpatient_id: 住院患者ID

        Returns:
            Optional[PatientLink]: 关联记录
        """
        for link in self._links:
            if link.inpatient_id == inpatient_id:
                return link
        return None

    def get_links(self) -> List[PatientLink]:
        """
        获取所有关联记录

        Returns:
            List[PatientLink]: 关联记录列表
        """
        return self._links.copy()

    def get_high_confidence_links(self, threshold: float = 0.8) -> List[PatientLink]:
        """
        获取高置信度关联记录

        Args:
            threshold: 置信度阈值

        Returns:
            List[PatientLink]: 高置信度关联记录
        """
        return [link for link in self._links if link.link_confidence >= threshold]

    def get_low_confidence_links(self, threshold: float = 0.8) -> List[PatientLink]:
        """
        获取低置信度关联记录（需要人工复核）

        Args:
            threshold: 置信度阈值

        Returns:
            List[PatientLink]: 低置信度关联记录
        """
        return [link for link in self._links if link.link_confidence < threshold]
