"""
数据合并模块

负责合并多数据源、去重、排序
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional, List
from datetime import datetime
from ..config import get_settings


class DataMerger:
    """数据合并器"""
    
    def __init__(self, settings=None):
        self.settings = settings or get_settings()
    
    def merge(self, df_manual: pd.DataFrame, df_his: pd.DataFrame) -> pd.DataFrame:
        """
        合并手动处理数据和HIS系统数据
        
        Args:
            df_manual: 手动处理样本数据
            df_his: HIS系统数据
        
        Returns:
            合并后的DataFrame
        """
        print("[DataMerger] 合并数据...")
        
        # 统一列的顺序
        common_cols = [
            '登记号', '姓名', '性别', '出生日期', '就诊年龄',
            '就诊时间', '访次', '随诊时间', 
            '诊断', '用药', '说明', '初诊复诊',
            '数据来源', '病历原文'
        ]
        
        # HIS系统数据特有的列
        his_specific_cols = ['主诉', '脆性骨折病程', '疼痛部位', '出院诊断']
        
        # 为手动处理数据添加HIS系统特有的列
        for col in his_specific_cols:
            if col not in df_manual.columns:
                df_manual[col] = np.nan
        
        # 确保列顺序一致
        all_cols = common_cols + his_specific_cols
        df_manual = df_manual[all_cols]
        df_his = df_his[all_cols]
        
        # 合并数据
        df_merged = pd.concat([df_manual, df_his], ignore_index=True)
        
        print(f"  - 合并后总行数: {len(df_merged)}")
        print(f"  - 手动处理: {len(df_manual)} 行")
        print(f"  - HIS系统: {len(df_his)} 行")
        
        return df_merged
    
    def clean_and_sort(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        清洗和排序数据
        
        Args:
            df: 合并后的DataFrame
        
        Returns:
            清洗排序后的DataFrame
        """
        print("[DataMerger] 清洗和排序数据...")
        
        # 1. 标准化登记号为8位字符串
        df['登记号'] = df['登记号'].astype(str).str.replace(r'\.0$', '', regex=True)
        df['登记号'] = df['登记号'].str.zfill(8)
        print(f"  - 标准化登记号为8位字符串")
        
        # 2. 统一转换就诊时间
        df['就诊时间'] = pd.to_datetime(df['就诊时间'], errors='coerce').dt.date
        valid_count = pd.Series(df['就诊时间']).notna().sum()
        print(f"  - 有效就诊时间: {valid_count}/{len(df)}")
        
        # 3. 清洗就诊年龄字段
        if '就诊年龄' in df.columns:
            df['就诊年龄'] = df['就诊年龄'].astype(str).str.extract(r'(\d+)', expand=False)
            df['就诊年龄'] = pd.to_numeric(df['就诊年龄'], errors='coerce')
        
        # 4. 删除登记号为空的记录
        before_count = len(df)
        df = df[df['登记号'].notna() & (df['登记号'] != 'nan')]
        after_count = len(df)
        if before_count != after_count:
            print(f"  - 删除无效记录: {before_count - after_count} 行")
        
        # 5. 合并重复记录
        df = self._merge_duplicates(df)
        
        # 6. 排序
        df = self._sort_data(df)
        
        # 7. 重置索引
        df = df.reset_index(drop=True)
        
        print(f"  - 最终记录数: {len(df)}")
        print(f"  - 唯一患者数: {df['登记号'].nunique()}")
        
        return df
    
    def _merge_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        """合并同一患者同一天的重复记录"""
        print("  - 合并重复记录...")
        
        before_count = len(df)
        
        df_grouped = df.groupby(['登记号', '就诊时间'])
        
        merged_records = []
        
        for (patient_id, visit_date), group in df_grouped:
            sources = group['数据来源'].unique()
            
            if len(sources) > 1 and '手动处理' in sources and 'HIS系统' in sources:
                # 需要合并
                manual_record = group[group['数据来源'] == '手动处理'].iloc[0]
                his_record = group[group['数据来源'] == 'HIS系统'].iloc[0]
                
                merged_record = manual_record.copy()
                merged_record['数据来源'] = '手动/HIS合并'
                
                # 补充HIS系统字段
                his_fields = ['主诉', '脆性骨折病程', '疼痛部位', '出院诊断']
                for field in his_fields:
                    if pd.isna(merged_record[field]) and pd.notna(his_record[field]):
                        merged_record[field] = his_record[field]
                
                merged_records.append(merged_record)
            else:
                for idx, record in group.iterrows():
                    merged_records.append(record)
        
        df = pd.DataFrame(merged_records)
        
        after_count = len(df)
        if before_count != after_count:
            print(f"    · 合并了 {before_count - after_count} 条重复记录")
        
        return df
    
    def _sort_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """排序数据：有手动数据的患者优先"""
        print("  - 排序（有手动数据的患者优先）...")
        
        # 标记有手动数据的患者
        patients_with_manual = df[df['数据来源'].isin(['手动处理', '手动/HIS合并'])]['登记号'].unique()
        df['有手动数据'] = df['登记号'].isin(patients_with_manual)
        
        # 排序
        df = df.sort_values(
            ['有手动数据', '登记号', '就诊时间'], 
            ascending=[False, True, True]
        )
        
        # 删除临时列
        df = df.drop(columns=['有手动数据'])
        
        return df
    
    def save(self, df: pd.DataFrame, output_dir: Optional[Path] = None) -> None:
        """
        保存处理后的数据
        
        Args:
            df: 处理后的DataFrame
            output_dir: 输出目录
        """
        if output_dir is None:
            output_dir = self.settings.data.processed_data_dir
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        base_name = self.settings.data.merged_file
        
        # Excel
        excel_file = output_dir / f'{base_name}.xlsx'
        df.to_excel(excel_file, index=False, engine='openpyxl')
        print(f"  ✓ Excel: {excel_file}")
        
        # CSV
        csv_file = output_dir / f'{base_name}.csv'
        df.to_csv(csv_file, index=False, encoding='utf-8-sig')
        print(f"  ✓ CSV: {csv_file}")
        
        # Parquet
        parquet_file = output_dir / f'{base_name}.parquet'
        df.to_parquet(parquet_file, index=False, engine='pyarrow')
        print(f"  ✓ Parquet: {parquet_file}")

