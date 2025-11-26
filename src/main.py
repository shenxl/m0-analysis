#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
M0基线分析系统 - 主入口

用法：
    python -m src.main merge       # 合并原始数据
    python -m src.main analyze     # 分析M0基线（旧版）
    python -m src.main batch       # 批量分析（增强版，推荐）
    python -m src.main report      # 生成报告
    python -m src.main all         # 执行全部流程
"""

import argparse
import json
from pathlib import Path
from datetime import datetime
from typing import List, Optional

from .config import Settings, get_settings
from .data import DataLoader, DataMerger, DataValidator
from .analysis import M0Analyzer
from .analysis.batch_runner import BatchRunner
from .report import M0ReportGenerator


class M0Pipeline:
    """M0分析流水线"""
    
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        
        # 验证配置
        if not self.settings.validate():
            raise RuntimeError("配置验证失败")
    
    def step_merge(self) -> Path:
        """
        步骤1：合并原始数据
        
        Returns:
            处理后数据文件路径
        """
        print("\n" + "=" * 60)
        print("步骤1：合并原始数据")
        print("=" * 60)
        
        # 加载数据
        loader = DataLoader(self.settings)
        df_manual = loader.load_manual_data()
        df_his = loader.load_his_data()
        
        # 合并数据
        merger = DataMerger(self.settings)
        df_merged = merger.merge(df_manual, df_his)
        df_cleaned = merger.clean_and_sort(df_merged)
        
        # 验证数据
        validator = DataValidator()
        validation_result = validator.validate(df_cleaned)
        
        if not validation_result.passed:
            print("⚠ 数据验证有警告，请检查")
        
        # 保存数据
        merger.save(df_cleaned)
        
        output_file = self.settings.data.processed_data_dir / f"{self.settings.data.merged_file}.parquet"
        print(f"\n✓ 数据合并完成: {output_file}")
        
        return output_file
    
    def step_analyze(
        self, 
        patient_ids: Optional[List[str]] = None,
        batch_size: int = 80,
        min_visits: int = 2,
        max_visits: int = 50,
        data_source: Optional[str] = None
    ) -> Path:
        """
        步骤2：分析M0基线
        
        Args:
            patient_ids: 指定患者ID列表，如果为None则自动选择
            batch_size: 批处理大小
            min_visits: 最少就诊次数
            max_visits: 最多就诊次数
            data_source: 数据来源过滤
        
        Returns:
            分析结果文件路径
        """
        print("\n" + "=" * 60)
        print("步骤2：分析M0基线")
        print("=" * 60)
        
        # 加载数据
        loader = DataLoader(self.settings)
        df = loader.load_processed_data()
        
        # 选择患者
        if patient_ids is None:
            patient_ids = loader.get_patient_list(
                df, 
                min_visits=min_visits, 
                max_visits=max_visits,
                data_source=data_source
            )
            
            # 限制批量大小
            if len(patient_ids) > batch_size:
                patient_ids = patient_ids[:batch_size]
        
        print(f"待分析患者: {len(patient_ids)}")
        
        # 分析
        analyzer = M0Analyzer(
            self.settings,
            max_patient_workers=self.settings.analysis.max_patient_workers,
            max_extract_workers=self.settings.analysis.max_extract_workers
        )
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = self.settings.data.output_dir / 'analysis_results' / f'm0_analysis_{timestamp}.json'
        
        results = analyzer.analyze_batch(df, patient_ids, output_file)
        
        print(f"\n✓ 分析完成: {output_file}")
        
        return output_file
    
    def step_batch(
        self,
        count: int = 100,
        offset: int = 0,
        workers: int = 5,
        data_source: str = "HIS系统"
    ) -> Path:
        """
        步骤2B：批量分析M0基线（增强版）
        
        功能：
        - API错误自动重试
        - 实时进度和ETA
        - Token消耗和成本统计
        - 断点续传支持
        
        Args:
            count: 处理患者数量
            offset: 起始偏移量
            workers: 并发数
            data_source: 数据来源 ("HIS系统" | "手动处理" | "all")
        
        Returns:
            分析结果文件路径
        """
        print("\n" + "=" * 60)
        print("步骤2：批量分析M0基线（增强版）")
        print("=" * 60)
        
        import pandas as pd
        
        # 加载数据
        parquet_file = self.settings.data.processed_data_dir / f"{self.settings.data.merged_file}.parquet"
        print(f"加载数据: {parquet_file}")
        
        df = pd.read_parquet(parquet_file)
        df['登记号'] = df['登记号'].astype(str).str.zfill(8)
        
        # 筛选患者
        if data_source == "HIS系统":
            his_only = df.groupby('登记号')['数据来源'].apply(
                lambda x: x.eq('HIS系统').all()
            )
            patient_ids = his_only[his_only].index.tolist()
        elif data_source == "手动处理":
            manual_patients = df[df['数据来源'].str.contains('手动', na=False)]['登记号'].unique()
            patient_ids = list(manual_patients)
        else:
            patient_ids = df['登记号'].unique().tolist()
        
        print(f"符合条件的患者数: {len(patient_ids)}")
        
        # 应用offset和count
        patient_ids = patient_ids[offset:offset + count]
        print(f"本次处理: {len(patient_ids)}位患者 (offset={offset})")
        
        if not patient_ids:
            print("⚠ 没有符合条件的患者")
            return None
        
        # 运行分析
        runner = BatchRunner(
            settings=self.settings,
            max_workers=workers,
            max_retries=3,
            retry_delay=5.0,
            cache_hit_rate=0.5
        )
        
        output_dir = self.settings.data.output_dir / 'analysis_results'
        results, stats = runner.run(df, patient_ids, output_dir)
        
        # 返回最新的结果文件
        json_files = list(output_dir.glob('m0_analysis_*.json'))
        if json_files:
            return max(json_files, key=lambda x: x.stat().st_mtime)
        
        return None
    
    def step_report(self, analysis_file: Optional[Path] = None) -> List[Path]:
        """
        步骤3：生成报告
        
        Args:
            analysis_file: 分析结果文件，如果为None则使用最新的
        
        Returns:
            生成的报告文件列表
        """
        print("\n" + "=" * 60)
        print("步骤3：生成报告")
        print("=" * 60)
        
        # 查找分析结果文件
        if analysis_file is None:
            results_dir = self.settings.data.output_dir / 'analysis_results'
            json_files = list(results_dir.glob('m0_analysis_*.json'))
            
            if not json_files:
                raise FileNotFoundError("未找到分析结果文件，请先运行分析")
            
            analysis_file = max(json_files, key=lambda x: x.stat().st_mtime)
        
        print(f"使用分析结果: {analysis_file}")
        
        # 加载分析结果
        with open(analysis_file, 'r', encoding='utf-8') as f:
            results = json.load(f)
        
        print(f"患者数: {len(results)}")
        
        # 生成报告
        generator = M0ReportGenerator(self.settings)
        output_dir = self.settings.data.output_dir / 'm0_reports'
        
        report_files = generator.generate_reports(results, output_dir)
        
        print(f"\n✓ 报告生成完成: {output_dir}")
        
        return report_files
    
    def run_all(
        self, 
        patient_ids: Optional[List[str]] = None,
        batch_size: int = 80
    ):
        """
        执行全部流程
        
        Args:
            patient_ids: 指定患者ID列表
            batch_size: 批处理大小
        """
        print("\n" + "=" * 70)
        print("M0基线分析系统 - 完整流程")
        print("=" * 70)
        print(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 步骤1：合并数据
        self.step_merge()
        
        # 步骤2：分析
        analysis_file = self.step_analyze(
            patient_ids=patient_ids,
            batch_size=batch_size
        )
        
        # 步骤3：生成报告
        self.step_report(analysis_file)
        
        print("\n" + "=" * 70)
        print("✓ 全部流程完成！")
        print("=" * 70)


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description='M0基线分析系统',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.main merge                          # 合并原始数据
  python -m src.main batch --count 100 --workers 5  # 批量分析100位患者（推荐）
  python -m src.main batch --count 50 --offset 100  # 从第100位开始分析50位
  python -m src.main analyze --batch 10             # 分析10位患者（旧版）
  python -m src.main report                         # 生成报告
  python -m src.main all --batch 10                 # 执行全部流程
        """
    )
    
    parser.add_argument(
        'command',
        choices=['merge', 'analyze', 'batch', 'report', 'all'],
        help='执行的命令'
    )
    
    # 通用参数
    parser.add_argument(
        '--batch', '-b',
        type=int,
        default=80,
        help='批处理大小（默认80）'
    )
    
    parser.add_argument(
        '--patients', '-p',
        type=str,
        help='指定患者ID（逗号分隔）'
    )
    
    # 批量处理参数
    parser.add_argument(
        '--count', '-n',
        type=int,
        default=100,
        help='处理患者数量（batch命令，默认100）'
    )
    
    parser.add_argument(
        '--offset', '-o',
        type=int,
        default=0,
        help='起始偏移量（batch命令，默认0）'
    )
    
    parser.add_argument(
        '--workers', '-w',
        type=int,
        default=5,
        help='并发数（batch命令，默认5）'
    )
    
    parser.add_argument(
        '--source', '-s',
        type=str,
        choices=['HIS系统', '手动处理', 'all'],
        default='HIS系统',
        help='数据来源过滤（默认HIS系统）'
    )
    
    # 旧版analyze参数
    parser.add_argument(
        '--min-visits',
        type=int,
        default=2,
        help='最少就诊次数（analyze命令，默认2）'
    )
    
    parser.add_argument(
        '--max-visits',
        type=int,
        default=50,
        help='最多就诊次数（analyze命令，默认50）'
    )
    
    args = parser.parse_args()
    
    # 解析患者ID
    patient_ids = None
    if args.patients:
        patient_ids = [p.strip() for p in args.patients.split(',')]
    
    # 初始化流水线
    pipeline = M0Pipeline()
    
    # 执行命令
    if args.command == 'merge':
        pipeline.step_merge()
    
    elif args.command == 'batch':
        # 增强版批量分析（推荐）
        pipeline.step_batch(
            count=args.count,
            offset=args.offset,
            workers=args.workers,
            data_source=args.source
        )
        
    elif args.command == 'analyze':
        # 旧版分析（兼容）
        pipeline.step_analyze(
            patient_ids=patient_ids,
            batch_size=args.batch,
            min_visits=args.min_visits,
            max_visits=args.max_visits,
            data_source=args.source
        )
        
    elif args.command == 'report':
        pipeline.step_report()
        
    elif args.command == 'all':
        pipeline.run_all(
            patient_ids=patient_ids,
            batch_size=args.batch
        )


if __name__ == '__main__':
    main()

