# 🚀 患者旅程渐进式分析 - 快速开始

## 📌 核心改进

### 传统方式的问题
```
❌ 所有病历 → 一次性LLM分析 → 结果

问题：
- 信息量大，容易遗漏
- 难以追踪用药变化
- M0判断不够准确
- 临床信息提取不完整
```

### 新的渐进式方式
```
✅ 第1次就诊 → 分析 → 结果1
   第2次就诊 + 结果1 → 分析 → 结果2
   第3次就诊 + 结果2 → 分析 → 结果3
   ...
   第N次就诊 + 结果(N-1) → 分析 → 最终结果

优势：
✓ 逐步构建，信息完整
✓ 精确追踪用药变化
✓ 动态确定M0基线
✓ 临床信息累积提取
```

## 🎯 分析内容

### 核心判断
1. **患者类型**：初诊 vs 转院（基于外院关键词）
2. **治疗方案**：识别主要药物，创建Segment
3. **M0基线**：首次用药前的基线评估时间
4. **用药变化**：每次就诊的新增/停用/调整

### 临床信息
5. **骨质疏松症状**
   - 骨折（部位、时间、诱因、处理）
   - 身高变矮
   - 驼背
   - 疼痛

6. **合并疾病**
   - 内分泌代谢（糖尿病、甲亢等）
   - 骨骼系统（低磷血症、骨软化等）
   - 肾脏疾病（肾结石、肾功能异常）
   - 心血管、自身免疫等

7. **用药禁忌症**
   - 拔牙史（地舒单抗风险）
   - 肝肾功能
   - 血钙水平
   - 肾结石

8. **生育史**：绝经、产次、哺乳

9. **治疗副作用**：低钙血症、消化道反应等

## 🏃 快速测试（5分钟）

### 步骤1：测试单个患者（快速验证）

```bash
# 进入脚本目录
cd /Users/shen/data_clean/jst-m0/next/script

# 运行测试（自动选择一个有手动标记的患者）
python3 05_test_incremental_analysis.py
```

**或者指定患者ID**：
```bash
python3 05_test_incremental_analysis.py --patient 00074848
```

### 步骤1b：完整验证测试（推荐！10个患者）

**新增功能**：自动选择10个患者（病例数≥5），进行完整的质量验证。

```bash
# 运行完整验证（约5-10分钟）
python3 06_validate_incremental_analysis.py
```

**验证内容**：
1. ✓ JSON结构完整性
2. ✓ 字段类型正确性
3. ✓ 信息连续性（T→T+1是否丢失数据）
4. ✓ 证据质量（是否有佐证/修正标记）
5. ✓ 患者信息一致性

**输出**：
- 详细验证报告（文本格式）
- 完整验证结果（JSON格式）
- 每个患者的分析质量评估

### 步骤2：查看测试结果

测试会：
1. ✓ 显示患者基本信息和就诊次数
2. ✓ 逐条分析前3次就诊（演示增量过程）
3. ✓ 显示每次的关键更新
4. ✓ 保存结果到 `data/test_results/`

**输出示例**：
```
测试患者: 王霞露 (00074848)
就诊次数: 12

【T1】分析第 1 次就诊 (2023-04-04)...
  ✓ 分析成功
    Token使用: 2543
    耗时: 4.2s
  【关键更新】
    患者类型: 我院初诊
    治疗方案数: 1
      - Segment 1: ['地舒单抗']
    更新摘要: 确定患者为我院初诊，识别M0基线...

【T2】分析第 2 次就诊 (2023-05-24)...
  ✓ 分析成功
  ...
```

### 步骤3：检查结果文件

```bash
# 查看测试结果
cat ../data/test_results/test_patient_00074848.json
```

结果包含：
- 患者类型和证据
- 治疗方案（Segment）
- 用药变化记录
- 骨折等症状
- 合并疾病
- 用药禁忌
- 生育史
- 副作用

## 🎯 批量分析（20-30分钟）

### 准备工作

1. **确认API配置**：
```bash
# 检查.env文件
cat /Users/shen/data_clean/jst-m0/.env
```

应包含：
```env
DEEPSEEK_API_KEY=your_api_key_here
DEEPSEEK_API_BASE_URL=https://api.deepseek.com
```

2. **确认数据文件**：
```bash
ls -lh /Users/shen/data_clean/jst-m0/next/data/processed/完整患者就诊信息.parquet
```

### 运行批量分析

```bash
cd /Users/shen/data_clean/jst-m0/next/script
python3 05_incremental_journey_analysis.py
```

### 分析流程

```
[步骤1] 加载患者数据
  ✓ 总记录数: 28,034
  ✓ 总患者数: 12,519

[步骤2] 选择分析患者
  ✓ 已选择 80 位患者
    · 有手动标记: 80 位（优先）
    · 就诊3次以上: 80 位

[步骤3] 开始批量渐进式分析
  进度: 1/80
  分析患者: 王霞露 (00074848)
    就诊次数: 12
    分析第 1/12 次就诊...
    ✓ 分析成功
    ...

[步骤4] 保存最终结果
  ✓ JSON结果: analysis_results_20251124_120000.json
  ✓ 摘要报告: summary_report_20251124_120000.txt
  ✓ 所有结果已保存

✓ 分析流程完成！
```

### 输出文件

```
next/data/analysis_results/
├── intermediate/                          # 实时保存（防中断）
│   ├── patient_001_00074848.json
│   ├── patient_002_00123456.json
│   └── ... (共80个)
├── analysis_results_20251124_120000.json  # 完整结果
└── summary_report_20251124_120000.txt     # 摘要报告
```

## 📊 结果查看

### 1. 查看摘要报告

```bash
cat ../data/analysis_results/summary_report_*.txt
```

**报告内容**：
```
================================================================================
患者旅程渐进式分析摘要报告
================================================================================
生成时间: 2025-11-24 12:00:00
分析患者数: 80

【患者类型分布】
  我院初诊: 75 位
  转院患者: 5 位

【治疗方案统计】
  平均Segment数: 1.2
  最多Segment: 3
  无Segment患者: 10

【临床信息统计】
  有骨折记录的患者: 45
  骨折记录总数: 52
```

### 2. 查看单个患者详细结果

```bash
# 使用jq格式化JSON（如果已安装）
cat ../data/analysis_results/analysis_results_*.json | jq '.[0]'

# 或直接查看
head -100 ../data/analysis_results/analysis_results_*.json
```

### 3. 统计分析

```python
import json
import pandas as pd

# 加载结果
with open('analysis_results_20251124_120000.json') as f:
    results = json.load(f)

# 转换为DataFrame
df = pd.DataFrame(results)

# 统计患者类型
print(df['患者类型'].value_counts())

# 统计Segment数量
df['Segment数'] = df['治疗方案'].apply(len)
print(df['Segment数'].describe())

# 统计骨折情况
df['有骨折'] = df['骨质疏松症状'].apply(
    lambda x: len(x.get('骨折', [])) > 0
)
print(df['有骨折'].value_counts())
```

## ⚙️ 参数调整

### 修改患者数量

编辑 `05_incremental_journey_analysis.py`：

```python
analyzer = IncrementalJourneyAnalyzer(
    data_file=str(data_file),
    prompt_file=str(prompt_file),
    output_dir=str(output_dir),
    batch_size=10  # 改为10个患者（测试用）
)
```

### 修改患者选择策略

在 `select_patients()` 方法中修改选择逻辑：

```python
# 示例：只选择就诊次数最多的患者
patients_sorted = sorted(
    patient_visit_counts.items(),
    key=lambda x: x[1],
    reverse=True
)
selected = [p[0] for p in patients_sorted[:self.batch_size]]
```

## 💡 使用技巧

### 1. 先测试，再批量

建议流程：
1. ✅ 先运行测试脚本，验证分析质量
2. ✅ 调整患者数量为小批次（如10个）
3. ✅ 验证通过后，再运行完整的80个

### 2. 中断恢复

如果批量分析中断：
```bash
# 检查已完成的患者
ls ../data/analysis_results/intermediate/ | wc -l

# 查看已完成的患者结果
cat ../data/analysis_results/intermediate/patient_*.json
```

### 3. 成本控制

- 测试单个患者：约¥0.02
- 小批次（10个）：约¥0.2
- 完整批次（80个）：约¥1.6

### 4. 时间管理

- 单个患者：15-25秒
- 10个患者：3-5分钟
- 80个患者：20-30分钟

可以在非工作时间运行大批次。

## 🐛 常见问题

### Q1: API调用失败

**检查**：
```bash
# 检查API配置
cat /Users/shen/data_clean/jst-m0/.env

# 测试API连接
python3 -c "from src.llm.deepseek_client import DeepseekClient; client = DeepseekClient(); print('OK')"
```

### Q2: JSON解析失败

**解决**：
- 检查LLM返回内容（在日志中）
- 确认prompt格式正确
- 降低温度参数（已设为0.1）

### Q3: 内存不足

**解决**：
- 减少batch_size
- 关闭其他占用内存的程序

### Q4: 分析质量不佳

**优化**：
- 调整prompt（`prompts/incremental_analysis_prompt.txt`）
- 增加示例和规则说明
- 提高温度参数（0.1 → 0.2）

## 📚 进阶阅读

- **完整使用指南**：`next/渐进式分析使用指南.md`
- **系统Prompt v4**：`prompts/system_prompt_v4.txt`
- **增量分析Prompt**：`prompts/incremental_analysis_prompt.txt`
- **数据处理原则**：`next/数据处理原则.md`
- **更新日志**：`next/CHANGELOG.md`

## ✅ 检查清单

在运行批量分析前，确认：

- [ ] API密钥已配置（`.env`文件）
- [ ] 数据文件存在（`完整患者就诊信息.parquet`）
- [ ] 虚拟环境已激活
- [ ] 测试脚本运行成功
- [ ] 了解预估成本和时间
- [ ] 输出目录有足够空间

全部确认后，开始批量分析！

---

**版本**：v2.0.0  
**日期**：2025-11-24  
**团队**：Data Clean Team

🎉 祝分析顺利！

