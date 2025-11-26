#!/bin/bash
# M0基线分析系统 - Docker运行脚本
#
# 用法: 
#   ./docker/run.sh merge                    # 合并数据
#   ./docker/run.sh batch -n 100 -w 5        # 批量分析100患者
#   ./docker/run.sh batch -n 100 -o 100      # 从第100个开始
#   ./docker/run.sh report                   # 生成报告
#   ./docker/run.sh                          # 显示帮助

set -e

# 颜色
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

# 检查.env文件
if [ ! -f ".env" ]; then
    echo -e "${RED}错误: 未找到 .env 文件${NC}"
    echo ""
    echo "请创建 .env 文件并配置API密钥:"
    echo "  echo 'DEEPSEEK_API_KEY=your_key_here' > .env"
    exit 1
fi

# 检查API密钥
source .env
if [ -z "$DEEPSEEK_API_KEY" ] || [ "$DEEPSEEK_API_KEY" = "your_api_key_here" ]; then
    echo -e "${RED}错误: 请在 .env 文件中配置有效的 DEEPSEEK_API_KEY${NC}"
    exit 1
fi

# 创建必要目录
mkdir -p data/processed data/output/analysis_results data/output/m0_reports logs

# 检查镜像是否存在
if ! docker images m0-analysis:latest --format "{{.Repository}}" | grep -q "m0-analysis"; then
    echo -e "${YELLOW}镜像不存在，开始构建...${NC}"
    ./docker/build.sh
fi

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - Docker运行${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "命令: $@"
echo ""

# 运行容器
# 如果没有参数，显示帮助；否则传递给 src.main
if [ $# -eq 0 ]; then
    docker-compose run --rm m0 python -m src.main --help
else
    docker-compose run --rm m0 python -m src.main "$@"
fi

