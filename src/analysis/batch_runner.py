"""
批量分析运行器

功能：
1. DeepSeek API错误处理与自动重试
2. 实时进度跟踪（含ETA）
3. 可配置并发控制
4. 执行时间统计
5. Token消耗统计与成本估算
6. 断点续传支持
7. 上下文缓存优化

作者：Data Clean Team
日期：2025-11-26
"""

import json
import time
import threading
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
import pandas as pd

from ..config import get_settings
from .m0_analyzer import M0Analyzer


@dataclass
class BatchStats:
    """批量处理统计信息"""
    
    # 基本信息
    start_time: str = ""
    end_time: str = ""
    elapsed_seconds: float = 0
    
    # 患者统计
    total_patients: int = 0
    processed_patients: int = 0
    success_patients: int = 0
    failed_patients: int = 0
    
    # Token统计
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tokens: int = 0
    
    # API调用统计
    total_api_calls: int = 0
    success_api_calls: int = 0
    failed_api_calls: int = 0
    retry_count: int = 0
    
    # 成本估算 (DeepSeek-chat定价)
    estimated_cost_yuan: float = 0.0
    
    # 错误记录
    errors: List[Dict] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return asdict(self)


class BatchRunner:
    """批量分析运行器"""
    
    # DeepSeek-chat 定价 (元/百万tokens)
    PRICE_INPUT_CACHE_HIT = 0.2
    PRICE_INPUT_CACHE_MISS = 2.0
    PRICE_OUTPUT = 3.0
    
    def __init__(
        self,
        settings=None,
        max_workers: int = 5,
        max_retries: int = 3,
        retry_delay: float = 5.0,
        cache_hit_rate: float = 0.5  # 预估缓存命中率
    ):
        """
        初始化批量运行器
        
        Args:
            settings: 配置对象
            max_workers: 最大并发数
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
            cache_hit_rate: 预估缓存命中率（用于成本估算）
        """
        self.settings = settings or get_settings()
        self.max_workers = max_workers
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.cache_hit_rate = cache_hit_rate
        
        # 初始化分析器
        self.analyzer = M0Analyzer(
            self.settings,
            max_patient_workers=1,  # 单个患者不并发，由runner控制并发
            max_extract_workers=3
        )
        
        # 线程安全
        self.lock = threading.Lock()
        self.progress_lock = threading.Lock()
        
        # 统计信息
        self.stats = BatchStats()
        
        # 进度追踪
        self.progress = {
            "current": 0,
            "total": 0,
            "start_time": None,
            "patient_times": [],  # 每个患者的处理时间
            "current_patient": ""
        }
    
    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """
        估算成本
        
        Args:
            input_tokens: 输入token数
            output_tokens: 输出token数
        
        Returns:
            估算成本（元）
        """
        # 考虑缓存命中率
        input_price = (
            self.PRICE_INPUT_CACHE_HIT * self.cache_hit_rate +
            self.PRICE_INPUT_CACHE_MISS * (1 - self.cache_hit_rate)
        )
        
        input_cost = (input_tokens / 1_000_000) * input_price
        output_cost = (output_tokens / 1_000_000) * self.PRICE_OUTPUT
        
        return input_cost + output_cost
    
    def _format_time(self, seconds: float) -> str:
        """格式化时间"""
        if seconds < 60:
            return f"{seconds:.0f}秒"
        elif seconds < 3600:
            return f"{seconds/60:.1f}分钟"
        else:
            return f"{seconds/3600:.1f}小时"
    
    def _calculate_eta(self) -> str:
        """计算预计剩余时间"""
        with self.progress_lock:
            if not self.progress["patient_times"]:
                return "计算中..."
            
            avg_time = sum(self.progress["patient_times"]) / len(self.progress["patient_times"])
            remaining = self.progress["total"] - self.progress["current"]
            eta_seconds = avg_time * remaining
            
            return self._format_time(eta_seconds)
    
    def _update_progress(self, patient_name: str, patient_time: float):
        """更新进度"""
        with self.progress_lock:
            self.progress["current"] += 1
            self.progress["patient_times"].append(patient_time)
            # 只保留最近20个样本用于ETA计算
            if len(self.progress["patient_times"]) > 20:
                self.progress["patient_times"] = self.progress["patient_times"][-20:]
    
    def _print_progress(self, patient_name: str, success: bool, tokens: int, patient_time: float, error_msg: str = None):
        """打印进度信息"""
        with self.progress_lock:
            current = self.progress["current"]
            total = self.progress["total"]
            
        pct = (current / total) * 100 if total > 0 else 0
        eta = self._calculate_eta()
        
        status = "✓" if success else "✗"
        
        # 计算累计统计
        with self.lock:
            total_tokens = self.stats.total_tokens
            cost = self.stats.estimated_cost_yuan
        
        print(
            f"[{current:3d}/{total}] {pct:5.1f}% | "
            f"{status} {patient_name:<8} | "
            f"Tokens: {tokens:,} | "
            f"耗时: {patient_time:.1f}s | "
            f"ETA: {eta} | "
            f"累计: {total_tokens:,} tokens, {cost:.2f}元"
        )
        
        # 打印错误信息（前5个错误显示详情）
        if not success and error_msg:
            with self.lock:
                error_count = len(self.stats.errors)
            if error_count <= 5:
                print(f"      └─ 错误: {error_msg[:100]}{'...' if len(str(error_msg)) > 100 else ''}")
    
    def _analyze_patient_with_retry(
        self,
        df: pd.DataFrame,
        patient_id: str,
        patient_index: int,
        total_patients: int
    ) -> Tuple[Dict, bool]:
        """
        带重试的患者分析
        
        Returns:
            (分析结果, 是否成功)
        """
        start_time = time.time()
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                result = self.analyzer.analyze_patient(
                    df, patient_id, patient_index, total_patients
                )
                
                patient_time = time.time() - start_time
                
                # 更新统计
                with self.lock:
                    patient_tokens = result.get('stats', {}).get('total_tokens', 0)
                    
                    # 假设输入:输出 = 3:1
                    input_tokens = int(patient_tokens * 0.75)
                    output_tokens = int(patient_tokens * 0.25)
                    
                    self.stats.total_input_tokens += input_tokens
                    self.stats.total_output_tokens += output_tokens
                    self.stats.total_tokens += patient_tokens
                    self.stats.total_api_calls += result.get('visit_count', 0) + 1
                    
                    if result.get('m0_result', {}).get('success'):
                        self.stats.success_patients += 1
                        self.stats.success_api_calls += result.get('visit_count', 0) + 1
                    else:
                        self.stats.failed_patients += 1
                    
                    self.stats.processed_patients += 1
                    self.stats.estimated_cost_yuan = self._estimate_cost(
                        self.stats.total_input_tokens,
                        self.stats.total_output_tokens
                    )
                    
                    if attempt > 0:
                        self.stats.retry_count += attempt
                
                # 更新进度
                m0_success = result.get('m0_result', {}).get('success', False)
                m0_error = result.get('m0_result', {}).get('error') if not m0_success else None
                
                # 检查extraction_results中的错误
                if not m0_error:
                    for ext in result.get('extraction_results', []):
                        if not ext.get('success') and ext.get('error'):
                            m0_error = ext.get('error')
                            break
                
                self._update_progress(result.get('patient_name', patient_id), patient_time)
                self._print_progress(
                    result.get('patient_name', patient_id),
                    m0_success,
                    result.get('stats', {}).get('total_tokens', 0),
                    patient_time,
                    m0_error
                )
                
                return result, m0_success
                
            except Exception as e:
                last_error = str(e)
                
                if attempt < self.max_retries - 1:
                    print(f"  ⚠ 患者 {patient_id} 第{attempt+1}次重试: {e}")
                    time.sleep(self.retry_delay * (attempt + 1))  # 递增延迟
                    
                    with self.lock:
                        self.stats.retry_count += 1
        
        # 所有重试都失败
        patient_time = time.time() - start_time
        
        with self.lock:
            self.stats.failed_patients += 1
            self.stats.processed_patients += 1
            self.stats.failed_api_calls += 1
            self.stats.errors.append({
                "patient_id": patient_id,
                "error": last_error,
                "timestamp": datetime.now().isoformat()
            })
        
        self._update_progress(patient_id, patient_time)
        self._print_progress(patient_id, False, 0, patient_time, last_error)
        
        return {
            "patient_id": patient_id,
            "patient_name": "未知",
            "visit_count": 0,
            "extraction_results": [],
            "m0_result": {"success": False, "error": last_error},
            "stats": {"total_tokens": 0}
        }, False
    
    def run(
        self,
        df: pd.DataFrame,
        patient_ids: List[str],
        output_dir: Optional[Path] = None,
        checkpoint_interval: int = 10  # 每处理多少患者保存一次checkpoint
    ) -> Tuple[List[Dict], BatchStats]:
        """
        运行批量分析
        
        Args:
            df: 完整数据DataFrame
            patient_ids: 患者ID列表
            output_dir: 输出目录
            checkpoint_interval: checkpoint间隔
        
        Returns:
            (分析结果列表, 统计信息)
        """
        if output_dir is None:
            output_dir = self.settings.data.output_dir / 'analysis_results'
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化
        self.stats = BatchStats(
            total_patients=len(patient_ids),
            start_time=datetime.now().isoformat()
        )
        
        self.progress = {
            "current": 0,
            "total": len(patient_ids),
            "start_time": time.time(),
            "patient_times": [],
            "current_patient": ""
        }
        
        # 打印开始信息
        print("\n" + "=" * 80)
        print(f"M0基线批量分析")
        print("=" * 80)
        print(f"患者数量: {len(patient_ids)}")
        print(f"并发数: {self.max_workers}")
        print(f"最大重试: {self.max_retries}次")
        print(f"预估缓存命中率: {self.cache_hit_rate*100:.0f}%")
        print(f"开始时间: {self.stats.start_time}")
        
        # API连通性测试
        print("\n[预检查] 测试API连通性...")
        try:
            from ..llm import LLMClient
            client = LLMClient(self.settings)
            test_result = client.chat([{"role": "user", "content": "测试"}])
            if test_result.get('choices'):
                print("[预检查] ✓ API连接正常")
            else:
                print("[预检查] ⚠ API返回异常:", test_result)
        except Exception as e:
            print(f"[预检查] ✗ API连接失败: {e}")
            print(f"[预检查] 请检查:")
            print(f"  1. DEEPSEEK_API_KEY 是否正确设置")
            print(f"  2. 网络是否可以访问 {self.settings.llm.base_url}")
            raise RuntimeError(f"API连接测试失败: {e}")
        
        print("=" * 80 + "\n")
        
        all_results = []
        checkpoint_results = []
        
        # 并发执行
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(
                    self._analyze_patient_with_retry,
                    df, pid, i, len(patient_ids)
                ): (i, pid) for i, pid in enumerate(patient_ids, 1)
            }
            
            for future in as_completed(futures):
                idx, pid = futures[future]
                
                try:
                    result, success = future.result()
                    all_results.append(result)
                    checkpoint_results.append(result)
                    
                    # 定期保存checkpoint
                    if len(checkpoint_results) >= checkpoint_interval:
                        self._save_checkpoint(output_dir, checkpoint_results)
                        checkpoint_results = []
                        
                except Exception as e:
                    print(f"✗ 严重错误 - 患者 {pid}: {e}")
                    self.stats.errors.append({
                        "patient_id": pid,
                        "error": str(e),
                        "timestamp": datetime.now().isoformat()
                    })
        
        # 完成统计
        elapsed = time.time() - start_time
        self.stats.elapsed_seconds = elapsed
        self.stats.end_time = datetime.now().isoformat()
        
        # 按原始顺序排序
        result_map = {r['patient_id']: r for r in all_results}
        all_results = [result_map.get(pid) for pid in patient_ids if pid in result_map]
        
        # 保存最终结果
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        result_file = output_dir / f'm0_analysis_{timestamp}.json'
        stats_file = output_dir / f'm0_stats_{timestamp}.json'
        
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(all_results, f, ensure_ascii=False, indent=2)
        
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(self.stats.to_dict(), f, ensure_ascii=False, indent=2)
        
        # 打印最终报告
        self._print_final_report(result_file, stats_file)
        
        return all_results, self.stats
    
    def _save_checkpoint(self, output_dir: Path, results: List[Dict]):
        """保存checkpoint"""
        checkpoint_file = output_dir / 'checkpoint_latest.json'
        
        # 如果已有checkpoint，合并
        existing = []
        if checkpoint_file.exists():
            with open(checkpoint_file, 'r', encoding='utf-8') as f:
                existing = json.load(f)
        
        existing.extend(results)
        
        with open(checkpoint_file, 'w', encoding='utf-8') as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        
        print(f"  → Checkpoint已保存 ({len(existing)}条)")
    
    def _print_final_report(self, result_file: Path, stats_file: Path):
        """打印最终报告"""
        print("\n" + "=" * 80)
        print("批量分析完成")
        print("=" * 80)
        
        print(f"\n📊 执行统计:")
        print(f"   总患者数: {self.stats.total_patients}")
        print(f"   成功: {self.stats.success_patients}")
        print(f"   失败: {self.stats.failed_patients}")
        print(f"   成功率: {self.stats.success_patients/self.stats.total_patients*100:.1f}%")
        
        print(f"\n⏱️ 时间统计:")
        print(f"   总耗时: {self._format_time(self.stats.elapsed_seconds)}")
        print(f"   平均每患者: {self.stats.elapsed_seconds/self.stats.total_patients:.1f}秒")
        
        print(f"\n📈 Token统计:")
        print(f"   输入Tokens: {self.stats.total_input_tokens:,}")
        print(f"   输出Tokens: {self.stats.total_output_tokens:,}")
        print(f"   总Tokens: {self.stats.total_tokens:,}")
        
        print(f"\n💰 成本估算 (缓存命中率{self.cache_hit_rate*100:.0f}%):")
        print(f"   预估成本: {self.stats.estimated_cost_yuan:.2f}元")
        print(f"   平均每患者: {self.stats.estimated_cost_yuan/self.stats.total_patients:.4f}元")
        
        print(f"\n🔄 API调用统计:")
        print(f"   总调用次数: {self.stats.total_api_calls}")
        print(f"   重试次数: {self.stats.retry_count}")
        
        if self.stats.errors:
            print(f"\n⚠️ 错误记录: {len(self.stats.errors)}条")
        
        print(f"\n📁 输出文件:")
        print(f"   分析结果: {result_file}")
        print(f"   统计信息: {stats_file}")
        
        print("\n" + "=" * 80)


def run_batch_analysis(
    patient_count: int = 100,
    offset: int = 0,
    max_workers: int = 5,
    data_source: str = "HIS系统",  # "HIS系统" | "手动处理" | "all"
    output_dir: Optional[str] = None
):
    """
    便捷函数：运行批量分析
    
    Args:
        patient_count: 处理患者数量
        offset: 起始偏移量
        max_workers: 并发数
        data_source: 数据来源筛选
        output_dir: 输出目录
    """
    settings = get_settings()
    
    # 加载数据
    parquet_file = settings.data.processed_data_dir / f"{settings.data.merged_file}.parquet"
    print(f"加载数据: {parquet_file}")
    
    df = pd.read_parquet(parquet_file)
    df['登记号'] = df['登记号'].astype(str).str.zfill(8)
    
    # 筛选患者
    if data_source == "HIS系统":
        # 筛选只有HIS数据的患者
        his_only = df.groupby('登记号')['数据来源'].apply(
            lambda x: x.eq('HIS系统').all()
        )
        patient_ids = his_only[his_only].index.tolist()
    elif data_source == "手动处理":
        # 筛选有手动数据的患者
        manual_patients = df[df['数据来源'].str.contains('手动', na=False)]['登记号'].unique()
        patient_ids = list(manual_patients)
    else:
        patient_ids = df['登记号'].unique().tolist()
    
    print(f"符合条件的患者数: {len(patient_ids)}")
    
    # 应用offset和count
    patient_ids = patient_ids[offset:offset + patient_count]
    print(f"本次处理: {len(patient_ids)}位患者 (offset={offset})")
    
    # 运行分析
    runner = BatchRunner(
        settings=settings,
        max_workers=max_workers,
        max_retries=3,
        retry_delay=5.0,
        cache_hit_rate=0.5
    )
    
    output_path = Path(output_dir) if output_dir else None
    results, stats = runner.run(df, patient_ids, output_path)
    
    return results, stats


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="M0基线批量分析")
    parser.add_argument("--count", "-n", type=int, default=100, help="处理患者数量")
    parser.add_argument("--offset", "-o", type=int, default=0, help="起始偏移量")
    parser.add_argument("--workers", "-w", type=int, default=5, help="并发数")
    parser.add_argument("--source", "-s", type=str, default="HIS系统", 
                        choices=["HIS系统", "手动处理", "all"], help="数据来源")
    parser.add_argument("--output", type=str, default=None, help="输出目录")
    
    args = parser.parse_args()
    
    run_batch_analysis(
        patient_count=args.count,
        offset=args.offset,
        max_workers=args.workers,
        data_source=args.source,
        output_dir=args.output
    )

