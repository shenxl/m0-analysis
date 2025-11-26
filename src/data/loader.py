"""
数据加载模块

负责从Excel、CSV、Parquet等格式加载数据
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional, List, Dict, Any
from ..config import get_settings


class DataLoader:
    """数据加载器"""
    
    def __init__(self, settings=None):
        self.settings = settings or get_settings()
    
    def load_manual_data(self, file_path: Optional[Path] = None) -> pd.DataFrame:
        """
        加载手动处理样本数据
        
        Args:
            file_path: 文件路径，如果不提供则使用配置中的默认路径
        
        Returns:
            处理后的DataFrame
        """
        if file_path is None:
            file_path = self.settings.data.raw_data_dir / self.settings.data.manual_file
        
        print(f"[DataLoader] 加载手动处理样本: {file_path}")
        
        df = pd.read_excel(file_path)
        print(f"  - 原始数据: {len(df)} 行, {len(df.columns)} 列")
        
        # 需要的列
        needed_cols = [
            '访次', '随诊时间', '就诊日期', '登记号', '姓名', 
            '性别', '出生日期', '年龄', '诊断', '用药', '说明', '初诊复诊'
        ]
        
        # 检查列是否存在
        missing_cols = [col for col in needed_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"手动处理样本缺少列: {missing_cols}")
        
        # 提取需要的列
        df_manual = df[needed_cols].copy()
        
        # 添加数据来源标记
        df_manual['数据来源'] = '手动处理'
        
        # 标准化列名
        df_manual = df_manual.rename(columns={
            '就诊日期': '就诊时间',
            '年龄': '就诊年龄'
        })
        
        # 手动处理的数据没有原始病历
        df_manual['病历原文'] = np.nan
        
        print(f"  - 提取数据: {len(df_manual)} 行")
        print(f"  - 唯一患者数: {df_manual['登记号'].nunique()} 个")
        
        return df_manual
    
    def load_his_data(self, file_path: Optional[Path] = None) -> pd.DataFrame:
        """
        加载HIS系统导出数据
        
        Args:
            file_path: 文件路径，如果不提供则使用配置中的默认路径
        
        Returns:
            处理后的DataFrame
        """
        if file_path is None:
            file_path = self.settings.data.raw_data_dir / self.settings.data.his_file
        
        print(f"[DataLoader] 加载HIS系统数据: {file_path}")
        
        # 使用第1行作为列名
        df = pd.read_excel(file_path, header=1)
        
        # 删除英文字段名行
        df = df[df['患者姓名'] != 'patientBasicInfoPatientUserName']
        
        print(f"  - 原始数据: {len(df)} 行, {len(df.columns)} 列")
        
        # 需要的列
        needed_cols = [
            '患者姓名', '性别', '出生日期', '登记号', '就诊年龄(岁)', 
            '主诉', '脆性骨折病程', '门(急)诊诊断', '疼痛部位', '出院诊断', '就诊日期'
        ]
        
        # 检查列是否存在
        missing_cols = [col for col in needed_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"HIS系统数据缺少列: {missing_cols}")
        
        # 提取需要的列
        df_his = df[needed_cols].copy()
        
        # 添加数据来源标记
        df_his['数据来源'] = 'HIS系统'
        
        # 标准化列名
        df_his = df_his.rename(columns={
            '患者姓名': '姓名',
            '就诊年龄(岁)': '就诊年龄',
            '门(急)诊诊断': '诊断',
            '就诊日期': '就诊时间'
        })
        
        # 处理就诊时间格式
        df_his['就诊时间'] = pd.to_datetime(df_his['就诊时间'], errors='coerce').dt.date
        df_his['就诊时间'] = df_his['就诊时间'].astype(str)
        df_his.loc[df_his['就诊时间'] == 'None', '就诊时间'] = np.nan
        
        # 添加空列
        df_his['访次'] = np.nan
        df_his['随诊时间'] = np.nan
        df_his['用药'] = np.nan
        df_his['说明'] = np.nan
        df_his['初诊复诊'] = np.nan
        
        # 保留原始病历
        df_his['病历原文'] = df_his['出院诊断']
        
        print(f"  - 提取数据: {len(df_his)} 行")
        print(f"  - 唯一患者数: {df_his['登记号'].nunique()} 个")
        
        return df_his
    
    def load_processed_data(self, file_path: Optional[Path] = None) -> pd.DataFrame:
        """
        加载已处理的数据（Parquet格式）
        
        Args:
            file_path: 文件路径，如果不提供则使用配置中的默认路径
        
        Returns:
            DataFrame
        """
        if file_path is None:
            file_path = self.settings.data.processed_data_dir / f"{self.settings.data.merged_file}.parquet"
        
        print(f"[DataLoader] 加载处理后数据: {file_path}")
        
        df = pd.read_parquet(file_path)
        
        print(f"  - 总记录: {len(df):,}")
        print(f"  - 唯一患者: {df['登记号'].nunique():,}")
        
        return df
    
    def get_patient_data(self, df: pd.DataFrame, patient_id: str) -> pd.DataFrame:
        """
        获取单个患者的数据
        
        Args:
            df: 完整数据DataFrame
            patient_id: 患者登记号
        
        Returns:
            该患者的所有记录
        """
        patient_df = df[df['登记号'] == patient_id].sort_values('就诊时间')
        return patient_df
    
    def get_patient_list(self, df: pd.DataFrame, 
                         min_visits: int = 1, 
                         max_visits: int = 100,
                         data_source: Optional[str] = None) -> List[str]:
        """
        获取符合条件的患者列表
        
        Args:
            df: 完整数据DataFrame
            min_visits: 最少就诊次数
            max_visits: 最多就诊次数
            data_source: 数据来源过滤（None表示不过滤）
        
        Returns:
            患者登记号列表
        """
        # 按数据来源过滤
        if data_source:
            df = df[df['数据来源'] == data_source]
        
        # 统计每个患者的就诊次数
        visit_counts = df.groupby('登记号').size()
        
        # 筛选符合条件的患者
        eligible = visit_counts[(visit_counts >= min_visits) & (visit_counts <= max_visits)]
        
        return eligible.index.tolist()

