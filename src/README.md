# M0基线分析系统

> 骨质疏松患者M0基线和首次用药时间自动识别系统

## 版本

- **版本**: 1.0.0-beta
- **日期**: 2025-11-26

## 功能概述

1. **数据合并**: 合并手动处理样本和HIS系统导出数据
2. **M0分析**: 基于LLM识别首次用药时间和M0基线
3. **报告生成**: 生成Word格式的分析报告

## 目录结构

```
src/
├── __init__.py           # 包初始化
├── main.py               # 主入口和CLI工具
├── config/               # 配置模块
│   ├── __init__.py
│   └── settings.py       # 配置管理
├── data/                 # 数据处理模块
│   ├── __init__.py
│   ├── loader.py         # 数据加载
│   ├── merger.py         # 数据合并
│   └── validator.py      # 数据验证
├── analysis/             # 分析模块
│   ├── __init__.py
│   └── m0_analyzer.py    # M0基线分析器
├── llm/                  # LLM模块
│   ├── __init__.py
│   └── client.py         # LLM API客户端
├── report/               # 报告模块
│   ├── __init__.py
│   └── m0_report.py      # 报告生成器
└── prompts/              # 提示词目录
    ├── extract_visit.txt # 就诊信息提取
    └── determine_m0.txt  # M0基线确定
```

## 快速开始

### 1. 环境配置

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 安装依赖
pip install -r requirements.txt

# 配置API密钥
export DEEPSEEK_API_KEY="your-api-key"
```

### 2. 准备数据

将原始数据文件放入 `data/` 目录：
- `手动处理样本.xlsx`
- `His系统导出数据.xlsx`

### 3. 运行分析

```bash
# 进入项目目录
cd /path/to/jst-m0/next

# 执行全部流程
python -m src.main all --batch 10

# 或分步执行
python -m src.main merge      # 步骤1：合并数据
python -m src.main analyze    # 步骤2：分析M0
python -m src.main report     # 步骤3：生成报告
```

## 命令行参数

```bash
python -m src.main <command> [options]

命令:
  merge     合并原始数据
  analyze   分析M0基线
  report    生成报告
  all       执行全部流程

选项:
  --batch, -b        批处理大小（默认80）
  --patients, -p     指定患者ID（逗号分隔）
  --min-visits       最少就诊次数（默认2）
  --max-visits       最多就诊次数（默认50）
  --source           数据来源过滤（HIS系统/手动处理/手动/HIS合并）
```

## 示例

```bash
# 分析10位患者
python -m src.main analyze --batch 10

# 分析指定患者
python -m src.main analyze --patients 00066633,00003898

# 只分析HIS系统数据的患者
python -m src.main analyze --source HIS系统 --batch 20

# 完整流程，批量10位
python -m src.main all --batch 10
```

## 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `DEEPSEEK_API_KEY` | Deepseek API密钥 | （必填） |
| `DEEPSEEK_BASE_URL` | API基础URL | https://api.deepseek.com |
| `DEEPSEEK_MODEL` | 模型名称 | deepseek-chat |

## 输出文件

分析完成后，生成以下文件：

```
data/
├── processed/
│   ├── 完整患者就诊信息.xlsx
│   ├── 完整患者就诊信息.csv
│   └── 完整患者就诊信息.parquet
└── output/
    ├── analysis_results/
    │   └── m0_analysis_*.json
    └── m0_reports/
        ├── M0报告_*.docx
        └── M0基线汇总_*.docx
```

## API说明

### M0Analyzer

```python
from src.analysis import M0Analyzer
from src.data import DataLoader

# 初始化
loader = DataLoader()
analyzer = M0Analyzer()

# 加载数据
df = loader.load_processed_data()

# 分析患者
results = analyzer.analyze_batch(
    df, 
    patient_ids=['00066633', '00003898'],
    output_file='results.json'
)
```

### M0ReportGenerator

```python
from src.report import M0ReportGenerator
import json

# 加载分析结果
with open('results.json', 'r') as f:
    results = json.load(f)

# 生成报告
generator = M0ReportGenerator()
generator.generate_reports(results, output_dir='reports/')
```

## 部署说明

### Docker部署

```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY . .

RUN pip install -r requirements.txt

ENV DEEPSEEK_API_KEY=""

CMD ["python", "-m", "src.main", "all"]
```

### 服务器部署

1. 克隆项目
2. 安装依赖
3. 配置环境变量
4. 设置定时任务（可选）

```bash
# crontab示例：每天凌晨2点运行
0 2 * * * cd /path/to/project && /path/to/venv/bin/python -m src.main all --batch 100
```

## 更新日志

### v1.0.0-beta (2025-11-26)

- 初始版本
- 支持数据合并、M0分析、报告生成
- 支持批量处理和并发
- 支持CLI命令行工具

