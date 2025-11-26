"""
配置管理模块

支持从环境变量和配置文件加载配置
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from functools import lru_cache

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class LLMConfig:
    """LLM配置"""
    api_key: str = field(default_factory=lambda: os.getenv('DEEPSEEK_API_KEY', ''))
    base_url: str = field(default_factory=lambda: os.getenv('DEEPSEEK_BASE_URL', 'https://api.deepseek.com'))
    model: str = field(default_factory=lambda: os.getenv('DEEPSEEK_MODEL', 'deepseek-chat'))
    temperature: float = 0.1
    max_tokens: int = 4000
    timeout: int = 120
    max_retries: int = 3
    retry_delay: float = 1.0


@dataclass
class DataConfig:
    """数据配置"""
    raw_data_dir: Path = field(default_factory=lambda: Path('data'))
    processed_data_dir: Path = field(default_factory=lambda: Path('data/processed'))
    output_dir: Path = field(default_factory=lambda: Path('data/output'))
    
    # 输入文件名
    manual_file: str = '手动处理样本.xlsx'
    his_file: str = 'His系统导出数据.xlsx'
    
    # 输出文件名
    merged_file: str = '完整患者就诊信息'


@dataclass
class AnalysisConfig:
    """分析配置"""
    max_patient_workers: int = 5  # 患者级别并发数
    max_extract_workers: int = 3  # 提取级别并发数
    min_visit_count: int = 2      # 最少就诊次数
    max_visit_count: int = 50     # 最多就诊次数
    batch_size: int = 80          # 批处理大小


@dataclass
class ReportConfig:
    """报告配置"""
    font_name: str = "等线"
    font_name_en: str = "Dengxian"
    output_format: str = "docx"


@dataclass
class Settings:
    """全局配置"""
    llm: LLMConfig = field(default_factory=LLMConfig)
    data: DataConfig = field(default_factory=DataConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    report: ReportConfig = field(default_factory=ReportConfig)
    
    # 项目路径
    project_root: Path = field(default_factory=lambda: Path(__file__).parent.parent.parent)
    prompts_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent / 'prompts')
    
    def __post_init__(self):
        """初始化后处理"""
        # 确保路径是绝对路径
        if not self.data.raw_data_dir.is_absolute():
            self.data.raw_data_dir = self.project_root / self.data.raw_data_dir
        if not self.data.processed_data_dir.is_absolute():
            self.data.processed_data_dir = self.project_root / self.data.processed_data_dir
        if not self.data.output_dir.is_absolute():
            self.data.output_dir = self.project_root / self.data.output_dir
        
        # 创建必要的目录
        self.data.processed_data_dir.mkdir(parents=True, exist_ok=True)
        self.data.output_dir.mkdir(parents=True, exist_ok=True)
    
    def validate(self) -> bool:
        """验证配置"""
        errors = []
        
        if not self.llm.api_key:
            errors.append("未设置DEEPSEEK_API_KEY环境变量")
        
        if errors:
            for err in errors:
                print(f"配置错误: {err}")
            return False
        
        return True
    
    @classmethod
    def from_env(cls, base_path: Optional[Path] = None) -> 'Settings':
        """从环境变量创建配置"""
        settings = cls()
        
        if base_path:
            settings.project_root = base_path
            settings.data.raw_data_dir = base_path / 'data'
            settings.data.processed_data_dir = base_path / 'data' / 'processed'
            settings.data.output_dir = base_path / 'data' / 'output'
            settings.prompts_dir = base_path / 'src' / 'prompts'
        
        return settings


@lru_cache()
def get_settings() -> Settings:
    """获取全局配置单例"""
    return Settings()

