#!/bin/bash
# M0基线分析 - 批量运行脚本
# 用法: ./run_batch.sh [count] [offset] [workers]
#
# 示例:
#   ./run_batch.sh              # 默认: 100个患者, offset=0, 5并发
#   ./run_batch.sh 200          # 200个患者
#   ./run_batch.sh 100 100      # 从第100个开始
#   ./run_batch.sh 100 0 3      # 3并发

set -e

# 参数
COUNT=${1:-100}
OFFSET=${2:-0}
WORKERS=${3:-5}
SOURCE=${4:-"HIS系统"}

# 颜色
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# 切换到项目目录
cd "$PROJECT_DIR"

# 创建日志目录
mkdir -p logs

# 日志文件
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="logs/batch_${TIMESTAMP}.log"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - 批量运行${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "配置:"
echo "  患者数量: $COUNT"
echo "  起始偏移: $OFFSET"
echo "  并发数: $WORKERS"
echo "  数据来源: $SOURCE"
echo "  日志文件: $LOG_FILE"
echo ""

# 检查虚拟环境
if [ -d "../venv_new" ]; then
    source ../venv_new/bin/activate
    echo -e "${GREEN}✓ 虚拟环境已激活${NC}"
elif [ -d "venv" ]; then
    source venv/bin/activate
    echo -e "${GREEN}✓ 虚拟环境已激活${NC}"
else
    echo -e "${YELLOW}⚠ 未找到虚拟环境，使用系统Python${NC}"
fi

echo ""
echo -e "${YELLOW}开始运行... (日志输出到 $LOG_FILE)${NC}"
echo ""

# 运行分析
python -m src.main batch \
    --count "$COUNT" \
    --offset "$OFFSET" \
    --workers "$WORKERS" \
    --source "$SOURCE" \
    2>&1 | tee "$LOG_FILE"

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ 运行完成${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "查看结果:"
echo "  分析结果: data/output/analysis_results/"
echo "  统计信息: data/output/analysis_results/m0_stats_*.json"
echo "  日志文件: $LOG_FILE"

