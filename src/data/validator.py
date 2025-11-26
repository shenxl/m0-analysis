"""
数据验证模块

负责数据质量检查
"""

import pandas as pd
from typing import Dict, List, Any
from dataclasses import dataclass


@dataclass
class ValidationResult:
    """验证结果"""
    passed: bool
    total_checks: int
    passed_checks: int
    failed_checks: int
    details: List[Dict[str, Any]]


class DataValidator:
    """数据验证器"""
    
    def __init__(self):
        self.results = []
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        """
        执行全部验证
        
        Args:
            df: 待验证的DataFrame
        
        Returns:
            验证结果
        """
        print("[DataValidator] 开始数据验证...")
        
        self.results = []
        
        # 执行各项验证
        self._check_registration_number(df)
        self._check_visit_time(df)
        self._check_essential_columns(df)
        self._check_duplicates(df)
        self._check_data_source(df)
        
        # 汇总结果
        passed_checks = sum(1 for r in self.results if r['status'] == 'PASS')
        failed_checks = sum(1 for r in self.results if r['status'] == 'FAIL')
        
        result = ValidationResult(
            passed=failed_checks == 0,
            total_checks=len(self.results),
            passed_checks=passed_checks,
            failed_checks=failed_checks,
            details=self.results
        )
        
        # 打印结果
        self._print_results(result)
        
        return result
    
    def _check_registration_number(self, df: pd.DataFrame):
        """验证登记号格式"""
        # 检查是否为8位
        invalid_format = df[~df['登记号'].str.match(r'^\d{8}$', na=False)]
        
        if len(invalid_format) == 0:
            self.results.append({
                'check': '登记号格式',
                'status': 'PASS',
                'message': '所有登记号均为8位数字'
            })
        else:
            self.results.append({
                'check': '登记号格式',
                'status': 'FAIL',
                'message': f'{len(invalid_format)} 条记录登记号格式异常',
                'samples': invalid_format['登记号'].head(5).tolist()
            })
    
    def _check_visit_time(self, df: pd.DataFrame):
        """验证就诊时间"""
        # 检查是否为空
        missing = df['就诊时间'].isna().sum()
        
        if missing == 0:
            self.results.append({
                'check': '就诊时间完整性',
                'status': 'PASS',
                'message': '所有记录均有就诊时间'
            })
        else:
            percentage = missing / len(df) * 100
            status = 'WARN' if percentage < 5 else 'FAIL'
            self.results.append({
                'check': '就诊时间完整性',
                'status': status,
                'message': f'{missing} 条记录缺少就诊时间 ({percentage:.2f}%)'
            })
    
    def _check_essential_columns(self, df: pd.DataFrame):
        """验证必要列"""
        essential = ['登记号', '姓名', '性别', '就诊时间', '数据来源']
        
        missing_cols = [col for col in essential if col not in df.columns]
        
        if not missing_cols:
            self.results.append({
                'check': '必要列存在',
                'status': 'PASS',
                'message': '所有必要列均存在'
            })
        else:
            self.results.append({
                'check': '必要列存在',
                'status': 'FAIL',
                'message': f'缺少列: {missing_cols}'
            })
    
    def _check_duplicates(self, df: pd.DataFrame):
        """检查重复记录"""
        # 同一患者同一天不应有完全相同的记录
        duplicates = df.duplicated(subset=['登记号', '就诊时间', '数据来源'], keep=False)
        dup_count = duplicates.sum()
        
        if dup_count == 0:
            self.results.append({
                'check': '重复记录',
                'status': 'PASS',
                'message': '无完全重复的记录'
            })
        else:
            self.results.append({
                'check': '重复记录',
                'status': 'WARN',
                'message': f'{dup_count} 条可能重复的记录'
            })
    
    def _check_data_source(self, df: pd.DataFrame):
        """检查数据来源"""
        valid_sources = ['手动处理', 'HIS系统', '手动/HIS合并']
        invalid = df[~df['数据来源'].isin(valid_sources)]
        
        if len(invalid) == 0:
            self.results.append({
                'check': '数据来源',
                'status': 'PASS',
                'message': '所有数据来源均有效'
            })
        else:
            self.results.append({
                'check': '数据来源',
                'status': 'FAIL',
                'message': f'{len(invalid)} 条记录数据来源异常'
            })
    
    def _print_results(self, result: ValidationResult):
        """打印验证结果"""
        print("\n" + "=" * 50)
        print("数据验证结果")
        print("=" * 50)
        
        for check in self.results:
            status_icon = {
                'PASS': '✓',
                'WARN': '⚠',
                'FAIL': '✗'
            }.get(check['status'], '?')
            
            print(f"  {status_icon} {check['check']}: {check['message']}")
        
        print("-" * 50)
        print(f"通过: {result.passed_checks}/{result.total_checks}")
        
        if result.passed:
            print("✓ 数据验证通过")
        else:
            print("✗ 数据验证失败")

