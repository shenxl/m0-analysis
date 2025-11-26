# M0基线分析系统 - 服务器部署指南

## 目录

1. [快速开始 (Docker)](#1-快速开始-docker)
2. [Docker部署详解](#2-docker部署详解)
3. [传统部署方式](#3-传统部署方式)
4. [配置说明](#4-配置说明)
5. [运行命令](#5-运行命令)
6. [生产环境运行](#6-生产环境运行)
7. [监控与日志](#7-监控与日志)
8. [常见问题](#8-常见问题)

---

## 1. 快速开始 (Docker)

### 前置要求

- Docker 20.10+
- Docker Compose 2.0+

### 一键部署

```bash
# 1. 上传项目（排除数据和输出目录）
# 方式A: 使用 rsync（推荐）
rsync -avz --progress \
    --exclude 'data/output/' \
    --exclude 'data/processed/' \
    --exclude 'data_bk/' \
    --exclude 'script/' \
    --exclude 'logs/' \
    --exclude 'venv*/' \
    --exclude '__pycache__/' \
    --exclude '*.pyc' \
    --exclude '.git/' \
    next/ user@server:/opt/m0-analysis/

# 方式B: 打包后上传（适合网络不稳定的情况）
cd /path/to/jst-m0
tar -czvf m0-analysis.tar.gz \
    --exclude='next/data/output' \
    --exclude='next/data/processed' \
    --exclude='next/data_bk' \
    --exclude='next/script' \
    --exclude='next/logs' \
    --exclude='next/venv*' \
    --exclude='next/__pycache__' \
    --exclude='.git' \
    next/

scp m0-analysis.tar.gz user@server:/opt/
ssh user@server "cd /opt && tar -xzvf m0-analysis.tar.gz && mv next m0-analysis"

# 2. 在服务器上配置
ssh user@server
cd /opt/m0-analysis

# 配置API密钥
cp docker/env.example .env
vim .env  # 填写 DEEPSEEK_API_KEY

# 3. 上传原始数据文件
# 在本地执行：
scp data/手动处理样本.xlsx user@server:/opt/m0-analysis/data/
scp data/His系统导出数据.xlsx user@server:/opt/m0-analysis/data/

# 4. 构建并运行
chmod +x docker/*.sh
./docker/build.sh

# 5. 执行分析
./docker/run.sh merge                    # 合并数据
./docker/run.sh batch -n 100 -w 5        # 批量分析
./docker/run.sh report                   # 生成报告
```

---

## 2. Docker部署详解

### 2.1 项目结构

```
m0-analysis/
├── Dockerfile              # Docker镜像定义
├── docker-compose.yml      # Docker Compose配置
├── docker/                 # Docker脚本
│   ├── build.sh           # 构建脚本
│   ├── run.sh             # 运行脚本
│   └── env.example        # 环境变量模板
├── src/                    # 源代码
├── data/                   # 数据目录 (volume)
│   ├── 手动处理样本.xlsx
│   ├── His系统导出数据.xlsx
│   ├── processed/         # 处理后数据
│   └── output/            # 输出结果
├── logs/                   # 日志目录 (volume)
├── requirements.txt        # Python依赖
└── .env                    # 环境变量 (需创建)
```

### 2.2 构建镜像

```bash
# 方式1: 使用脚本构建
./docker/build.sh

# 方式2: 使用docker build
docker build -t m0-analysis:latest .

# 方式3: 使用docker-compose
docker-compose build

# 查看构建结果
docker images m0-analysis
```

### 2.3 配置环境变量

```bash
# 复制模板
cp docker/env.example .env

# 编辑配置
vim .env
```

**.env 文件内容:**

```bash
# 必填 - 从 https://platform.deepseek.com/ 获取
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx

# 可选配置
DEEPSEEK_API_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_TEMPERATURE=0.1
DEEPSEEK_TIMEOUT=120
DEEPSEEK_MAX_RETRIES=3
```

### 2.4 运行容器

**使用 docker-compose (推荐):**

```bash
# 查看帮助
docker-compose run --rm m0 --help

# 合并数据
docker-compose run --rm m0 merge

# 批量分析
docker-compose run --rm m0 batch --count 100 --workers 5

# 生成报告
docker-compose run --rm m0 report

# 指定数据来源
docker-compose run --rm m0 batch -n 100 -w 5 -s HIS系统
```

**使用 docker run:**

```bash
docker run --rm \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  --env-file .env \
  m0-analysis:latest \
  batch --count 100 --workers 5
```

### 2.5 后台运行

```bash
# 使用 docker-compose 后台运行
docker-compose run -d m0 batch --count 1000 --workers 5

# 查看运行状态
docker ps

# 查看日志
docker logs -f m0-analysis

# 停止运行
docker stop m0-analysis
```

### 2.6 镜像导出与分发

```bash
# 导出镜像
docker save m0-analysis:latest | gzip > m0-analysis-latest.tar.gz

# 在目标服务器导入
gunzip -c m0-analysis-latest.tar.gz | docker load

# 验证
docker images m0-analysis
```

---

## 3. 传统部署方式

如果不使用Docker，可以采用传统Python部署：

### 3.1 系统要求

| 配置项 | 最低要求 | 推荐配置 |
|--------|----------|----------|
| CPU | 2核 | 4核+ |
| 内存 | 4GB | 8GB+ |
| 磁盘 | 10GB | 50GB+ |
| Python | 3.9+ | 3.11 |

### 3.2 安装步骤

```bash
# 创建目录
sudo mkdir -p /opt/m0-analysis
cd /opt/m0-analysis

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp docker/env.example .env
vim .env

# 测试运行
python -m src.main --help
```

---

## 4. 配置说明

### 4.1 API配置

| 环境变量 | 说明 | 默认值 |
|----------|------|--------|
| `DEEPSEEK_API_KEY` | API密钥（必填） | - |
| `DEEPSEEK_API_BASE_URL` | API地址 | https://api.deepseek.com |
| `DEEPSEEK_MODEL` | 模型名称 | deepseek-chat |
| `DEEPSEEK_TEMPERATURE` | 温度参数 | 0.1 |
| `DEEPSEEK_TIMEOUT` | 超时时间（秒） | 120 |
| `DEEPSEEK_MAX_RETRIES` | 最大重试次数 | 3 |

### 4.2 并发配置建议

| 场景 | 并发数 | Docker资源限制 |
|------|--------|----------------|
| 低配服务器 | 2-3 | cpus: 2, memory: 4G |
| 标准服务器 | 5 | cpus: 4, memory: 8G |
| 高配服务器 | 8-10 | cpus: 8, memory: 16G |

---

## 5. 运行命令

### 5.1 数据准备

```bash
# Docker方式
./docker/run.sh merge

# 传统方式
python -m src.main merge
```

### 5.2 批量分析

```bash
# Docker方式
./docker/run.sh batch --count 100 --workers 5

# 分批处理
./docker/run.sh batch -n 100 -o 0 -w 5     # 第1批
./docker/run.sh batch -n 100 -o 100 -w 5   # 第2批
./docker/run.sh batch -n 100 -o 200 -w 5   # 第3批
```

### 5.3 生成报告

```bash
# Docker方式
./docker/run.sh report
```

### 5.4 命令参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--count, -n` | 处理患者数量 | 100 |
| `--offset, -o` | 起始偏移量 | 0 |
| `--workers, -w` | 并发数 | 5 |
| `--source, -s` | 数据来源 | HIS系统 |

---

## 6. 生产环境运行

### 6.1 Docker后台运行

```bash
# 创建运行脚本
cat > run_production.sh << 'EOF'
#!/bin/bash
cd /opt/m0-analysis

# 日志文件
LOG_FILE="logs/production_$(date +%Y%m%d_%H%M%S).log"
mkdir -p logs

echo "开始时间: $(date)" | tee $LOG_FILE

# 后台运行
docker-compose run -d --name m0-batch m0 batch \
    --count 1000 \
    --workers 5 \
    --source HIS系统

# 等待完成并保存日志
docker logs -f m0-batch 2>&1 | tee -a $LOG_FILE

echo "结束时间: $(date)" | tee -a $LOG_FILE
EOF

chmod +x run_production.sh
nohup ./run_production.sh &
```

### 6.2 使用 Cron 定时任务

```bash
# 创建定时脚本
cat > /opt/m0-analysis/cron_daily.sh << 'EOF'
#!/bin/bash
cd /opt/m0-analysis

LOG_FILE="logs/cron_$(date +%Y%m%d).log"
mkdir -p logs

echo "========== $(date) ==========" >> $LOG_FILE

# 合并数据
docker-compose run --rm m0 merge >> $LOG_FILE 2>&1

# 批量分析
docker-compose run --rm m0 batch -n 200 -w 5 >> $LOG_FILE 2>&1

# 生成报告
docker-compose run --rm m0 report >> $LOG_FILE 2>&1

echo "========== 完成 ==========" >> $LOG_FILE
EOF

chmod +x /opt/m0-analysis/cron_daily.sh

# 添加定时任务（每天凌晨2点）
crontab -e
# 0 2 * * * /opt/m0-analysis/cron_daily.sh
```

### 6.3 使用 Docker Swarm/Kubernetes

**docker-compose.prod.yml:**

```yaml
version: '3.8'

services:
  m0:
    image: m0-analysis:latest
    deploy:
      replicas: 1
      resources:
        limits:
          cpus: '4'
          memory: 8G
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 3
    environment:
      - DEEPSEEK_API_KEY=${DEEPSEEK_API_KEY}
    volumes:
      - m0-data:/app/data
      - m0-logs:/app/logs

volumes:
  m0-data:
  m0-logs:
```

---

## 7. 监控与日志

### 7.1 日志位置

| 日志类型 | Docker路径 | 说明 |
|----------|------------|------|
| 分析结果 | `/app/data/output/analysis_results/` | JSON格式 |
| 统计信息 | `/app/data/output/analysis_results/m0_stats_*.json` | 执行统计 |
| 运行日志 | `/app/logs/` | 控制台输出 |

### 7.2 查看日志

```bash
# 查看容器日志
docker logs m0-analysis
docker logs -f m0-analysis  # 实时跟踪

# 查看统计信息
docker-compose run --rm m0 \
  python -c "
import json
from pathlib import Path
stats = list(Path('/app/data/output/analysis_results').glob('m0_stats_*.json'))
if stats:
    s = json.load(open(max(stats, key=lambda x: x.stat().st_mtime)))
    print(f'患者数: {s[\"total_patients\"]}')
    print(f'成功率: {s[\"success_patients\"]}/{s[\"total_patients\"]}')
    print(f'Token: {s[\"total_tokens\"]:,}')
    print(f'成本: {s[\"estimated_cost_yuan\"]:.2f}元')
"
```

### 7.3 监控脚本

```bash
# 创建监控脚本
cat > /opt/m0-analysis/monitor.sh << 'EOF'
#!/bin/bash

echo "===== M0分析系统监控 ====="
echo "时间: $(date)"
echo ""

# 检查容器状态
echo "容器状态:"
docker ps -a --filter "name=m0" --format "table {{.Names}}\t{{.Status}}\t{{.RunningFor}}"
echo ""

# 检查数据卷
echo "数据大小:"
du -sh /opt/m0-analysis/data/* 2>/dev/null
echo ""

# 最新统计
STATS=$(ls -t /opt/m0-analysis/data/output/analysis_results/m0_stats_*.json 2>/dev/null | head -1)
if [ -n "$STATS" ]; then
    echo "最新统计:"
    python3 -c "
import json
s = json.load(open('$STATS'))
print(f'  患者数: {s[\"total_patients\"]}')
print(f'  成功: {s[\"success_patients\"]}')
print(f'  Token: {s[\"total_tokens\"]:,}')
print(f'  成本: {s[\"estimated_cost_yuan\"]:.2f}元')
"
fi
EOF

chmod +x /opt/m0-analysis/monitor.sh
```

---

## 8. 常见问题

### Q1: Docker构建失败

```
错误: failed to solve: python:3.11-slim: pull access denied
```

**解决方案:**
```bash
# 配置Docker镜像加速
# 编辑 /etc/docker/daemon.json
{
  "registry-mirrors": ["https://mirror.ccs.tencentyun.com"]
}
sudo systemctl restart docker
```

### Q2: API调用超时

```
错误: Connection timeout
```

**解决方案:**
```bash
# 修改 .env 文件
DEEPSEEK_TIMEOUT=180
DEEPSEEK_MAX_RETRIES=5

# 降低并发
./docker/run.sh batch -n 100 -w 3
```

### Q3: 容器内存不足

```
错误: Container killed due to OOM
```

**解决方案:**
```bash
# 修改 docker-compose.yml 资源限制
deploy:
  resources:
    limits:
      memory: 16G
```

### Q4: 数据文件找不到

```
错误: FileNotFoundError: 手动处理样本.xlsx
```

**解决方案:**
```bash
# 确认数据文件存在
ls -la data/
# 应包含:
#   手动处理样本.xlsx
#   His系统导出数据.xlsx
```

### Q5: 断点续传

```bash
# 查看已处理的患者数
docker-compose run --rm m0 python -c "
import json
from pathlib import Path
p = Path('/app/data/output/analysis_results/checkpoint_latest.json')
if p.exists():
    data = json.load(open(p))
    print(f'已处理: {len(data)}个患者')
"

# 从断点继续
./docker/run.sh batch -n 100 -o 100 -w 5
```

### Q6: 清理Docker资源

```bash
# 清理停止的容器
docker container prune

# 清理未使用的镜像
docker image prune

# 清理所有未使用资源
docker system prune
```

---

## 快速检查清单

### Docker部署
- [ ] Docker 20.10+ 已安装
- [ ] Docker Compose 2.0+ 已安装
- [ ] `.env` 文件已配置（含API密钥）
- [ ] 数据文件已放置到 `data/` 目录
- [ ] 镜像已构建 (`./docker/build.sh`)
- [ ] 测试运行成功 (`./docker/run.sh batch -n 5 -w 2`)

### 传统部署
- [ ] Python 3.9+ 已安装
- [ ] 虚拟环境已创建并激活
- [ ] 依赖已安装
- [ ] `.env` 文件已配置
- [ ] 数据文件已就位
- [ ] 测试运行成功

---

## 成本预估

基于DeepSeek定价 (deepseek-chat):

| 项目 | 价格 |
|------|------|
| 输入 (缓存命中) | 0.2元/百万tokens |
| 输入 (缓存未命中) | 2元/百万tokens |
| 输出 | 3元/百万tokens |

**预估 (100患者):**
- Token消耗: ~1.6M tokens
- 预估成本: ~2.5元（50%缓存命中）

**预估 (全量12,519患者):**
- Token消耗: ~155M tokens
- 预估成本: ~180-350元

---

*文档版本: v2.0 | 更新时间: 2025-11-26*
