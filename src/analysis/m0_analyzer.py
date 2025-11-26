"""
M0基线分析模块

核心功能：
1. 提取每次就诊的用药信息
2. 综合分析确定首次用药时间和M0基线
"""

import pandas as pd
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from ..config import get_settings
from ..llm import LLMClient


class M0Analyzer:
    """M0基线分析器"""
    
    def __init__(
        self,
        settings=None,
        max_patient_workers: int = 5,
        max_extract_workers: int = 3
    ):
        """
        初始化分析器
        
        Args:
            settings: 配置对象
            max_patient_workers: 患者级别并发数
            max_extract_workers: 提取级别并发数
        """
        self.settings = settings or get_settings()
        self.max_patient_workers = max_patient_workers
        self.max_extract_workers = max_extract_workers
        
        # 线程安全
        self.print_lock = threading.Lock()
        self.stats_lock = threading.Lock()
        
        # 统计信息
        self.stats = {"total_tokens": 0, "patients_processed": 0}
        
        # 初始化LLM客户端
        self.client = LLMClient(self.settings)
        
        # 加载Prompt
        self._load_prompts()
    
    def _load_prompts(self):
        """加载Prompt文件"""
        prompts_dir = self.settings.prompts_dir
        
        extract_file = prompts_dir / "extract_visit.txt"
        determine_file = prompts_dir / "determine_m0.txt"
        
        if not extract_file.exists():
            raise FileNotFoundError(f"Prompt文件不存在: {extract_file}")
        if not determine_file.exists():
            raise FileNotFoundError(f"Prompt文件不存在: {determine_file}")
        
        self.extract_prompt = extract_file.read_text(encoding='utf-8')
        self.determine_prompt = determine_file.read_text(encoding='utf-8')
        
        with self.print_lock:
            print("[M0Analyzer] 已加载Prompt文件")
    
    def _update_stats(self, tokens: int):
        """更新统计信息"""
        with self.stats_lock:
            self.stats["total_tokens"] += tokens
    
    def extract_visit(
        self, 
        visit: Dict, 
        visit_index: int = 0, 
        total: int = 0
    ) -> Tuple[Dict, int]:
        """
        提取单次就诊的用药信息
        
        Args:
            visit: 就诊记录
            visit_index: 就诊序号
            total: 总就诊次数
        
        Returns:
            (提取结果, token数)
        """
        # 构建病历内容
        content_parts = [f"就诊日期: {visit['就诊日期']}"]
        
        if visit.get('病历原文'):
            content_parts.append(f"\n{visit['病历原文']}")
        else:
            if visit.get('主诉'):
                content_parts.append(f"主诉: {visit['主诉']}")
            if visit.get('诊断'):
                content_parts.append(f"诊断: {visit['诊断']}")
            if visit.get('用药'):
                content_parts.append(f"用药: {visit['用药']}")
            if visit.get('说明'):
                content_parts.append(f"说明: {visit['说明']}")
        
        user_prompt = self.extract_prompt + "\n".join(content_parts)
        
        try:
            result = self.client.analyze(
                system_prompt="你是骨质疏松专科医生，专注于识别用药信息。只输出JSON。",
                user_prompt=user_prompt
            )
            
            tokens = result.get('usage', {}).get('total_tokens', 0)
            
            if result['success'] and result['parsed_result']:
                self._update_stats(tokens)
                return {
                    "success": True,
                    "就诊日期": visit['就诊日期'],
                    "extracted": result['parsed_result'],
                    "tokens": tokens
                }, tokens
            else:
                return {
                    "success": False,
                    "就诊日期": visit['就诊日期'],
                    "error": result.get('error', '解析失败')
                }, 0
                
        except Exception as e:
            return {
                "success": False,
                "就诊日期": visit['就诊日期'],
                "error": str(e)
            }, 0
    
    def determine_m0(
        self, 
        patient_id: str, 
        patient_name: str,
        extracted_visits: List[Dict]
    ) -> Tuple[Dict, int]:
        """
        综合分析确定首次用药和M0
        
        Args:
            patient_id: 患者ID
            patient_name: 患者姓名
            extracted_visits: 提取结果列表
        
        Returns:
            (分析结果, token数)
        """
        # 格式化提取结果
        extracted_text = []
        for i, v in enumerate(extracted_visits, 1):
            if v['success']:
                extracted_text.append(f"【第{i}次就诊 - {v['就诊日期']}】")
                extracted_text.append(json.dumps(v['extracted'], ensure_ascii=False, indent=2))
                extracted_text.append("")
        
        user_prompt = self.determine_prompt.format(
            patient_id=patient_id,
            patient_name=patient_name,
            visit_count=len(extracted_visits),
            extracted_visits="\n".join(extracted_text)
        )
        
        try:
            result = self.client.analyze(
                system_prompt="你是骨质疏松专科医生，请准确确定首次用药时间和M0基线。只输出JSON。",
                user_prompt=user_prompt
            )
            
            tokens = result.get('usage', {}).get('total_tokens', 0)
            
            if result['success'] and result['parsed_result']:
                self._update_stats(tokens)
                return {
                    "success": True,
                    "analysis": result['parsed_result'],
                    "tokens": tokens
                }, tokens
            else:
                return {
                    "success": False,
                    "error": result.get('error', '解析失败')
                }, 0
                
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }, 0
    
    def analyze_patient(
        self, 
        df: pd.DataFrame, 
        patient_id: str,
        patient_index: int = 0,
        total_patients: int = 0
    ) -> Dict:
        """
        分析单个患者
        
        Args:
            df: 完整数据DataFrame
            patient_id: 患者登记号
            patient_index: 患者序号
            total_patients: 总患者数
        
        Returns:
            分析结果
        """
        patient_df = df[df['登记号'] == patient_id].sort_values('就诊时间')
        patient_name = patient_df.iloc[0]['姓名']
        
        prefix = f"[{patient_index}/{total_patients}]" if total_patients > 0 else ""
        
        with self.print_lock:
            print(f"\n{prefix} {patient_name} ({patient_id}) | 就诊: {len(patient_df)}次")
        
        patient_tokens = 0
        
        # 准备就诊记录
        visits = []
        for idx, row in patient_df.iterrows():
            visit = {
                "就诊日期": str(row['就诊时间']),
                "数据来源": row['数据来源'],
                "诊断": str(row['诊断']) if pd.notna(row['诊断']) else None,
                "用药": str(row['用药']) if pd.notna(row['用药']) else None,
                "说明": str(row['说明']) if pd.notna(row['说明']) else None,
                "主诉": str(row['主诉']) if pd.notna(row.get('主诉')) else None,
                "病历原文": str(row['病历原文']) if pd.notna(row.get('病历原文')) else None,
            }
            visits.append(visit)
        
        # 阶段1：提取信息
        extracted_visits = []
        
        with ThreadPoolExecutor(max_workers=self.max_extract_workers) as executor:
            futures = {
                executor.submit(
                    self.extract_visit, visit, i, len(visits)
                ): i for i, visit in enumerate(visits, 1)
            }
            results = [None] * len(visits)
            for future in as_completed(futures):
                idx = futures[future] - 1
                result, tokens = future.result()
                results[idx] = result
                patient_tokens += tokens
            extracted_visits = results
        
        # 阶段2：确定M0
        m0_result, m0_tokens = self.determine_m0(
            patient_id, patient_name, extracted_visits
        )
        patient_tokens += m0_tokens
        
        with self.print_lock:
            if m0_result.get('success'):
                analysis = m0_result.get('analysis', {})
                first_drug = analysis.get('首次用药时间', {})
                m0_baseline = analysis.get('M0基线', {})
                print(f"  → 首次用药: {first_drug.get('日期', '?')} | M0: {m0_baseline.get('日期', '?')}")
        
        with self.stats_lock:
            self.stats["patients_processed"] += 1
        
        return {
            "patient_id": patient_id,
            "patient_name": patient_name,
            "visit_count": len(visits),
            "extraction_results": extracted_visits,
            "m0_result": m0_result,
            "stats": {"total_tokens": patient_tokens}
        }
    
    def analyze_batch(
        self, 
        df: pd.DataFrame, 
        patient_ids: List[str],
        output_file: Optional[Path] = None
    ) -> List[Dict]:
        """
        批量分析患者
        
        Args:
            df: 完整数据DataFrame
            patient_ids: 患者ID列表
            output_file: 输出文件路径
        
        Returns:
            分析结果列表
        """
        print(f"\n{'='*60}")
        print(f"M0基线分析 - 共 {len(patient_ids)} 位患者")
        print(f"{'='*60}")
        
        all_results = []
        
        with ThreadPoolExecutor(max_workers=self.max_patient_workers) as executor:
            futures = {
                executor.submit(
                    self.analyze_patient, 
                    df, pid, i, len(patient_ids)
                ): pid for i, pid in enumerate(patient_ids, 1)
            }
            
            for future in as_completed(futures):
                try:
                    result = future.result()
                    all_results.append(result)
                except Exception as e:
                    pid = futures[future]
                    print(f"✗ 患者 {pid} 处理失败: {e}")
        
        # 按原始顺序排序
        all_results.sort(key=lambda x: patient_ids.index(x['patient_id']))
        
        # 保存结果
        if output_file:
            output_file = Path(output_file)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(all_results, f, ensure_ascii=False, indent=2)
            
            print(f"\n✓ 结果已保存: {output_file}")
        
        # 打印统计
        self._print_summary(all_results)
        
        return all_results
    
    def _print_summary(self, results: List[Dict]):
        """打印分析摘要"""
        print(f"\n{'='*60}")
        print("分析摘要")
        print(f"{'='*60}")
        
        total_tokens = sum(r['stats']['total_tokens'] for r in results)
        print(f"患者数: {len(results)} | Token: {total_tokens:,}")
        
        # 分类统计
        success_count = sum(1 for r in results if r.get('m0_result', {}).get('success'))
        print(f"成功分析: {success_count}/{len(results)}")
        
        print("-" * 60)
        print(f"{'患者':<10} {'首次用药':<12} {'M0基线':<12} {'主要药物':<10}")
        print("-" * 60)
        
        for result in results:
            m0 = result.get('m0_result', {})
            if m0.get('success'):
                analysis = m0.get('analysis', {})
                first_drug = analysis.get('首次用药时间', {})
                m0_baseline = analysis.get('M0基线', {})
                treatment = analysis.get('治疗方案', {})
                
                print(f"{result['patient_name']:<10} "
                      f"{first_drug.get('日期', '?'):<12} "
                      f"{m0_baseline.get('日期', '?'):<12} "
                      f"{treatment.get('主要药物', first_drug.get('药物', '?')):<10}")
            else:
                print(f"{result['patient_name']:<10} 分析失败")

