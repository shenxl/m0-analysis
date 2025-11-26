#!/bin/bash
# M0基线分析系统 - 打包脚本
#
# 用法: ./docker/pack.sh [输出文件名]
# 示例: 
#   ./docker/pack.sh                    # 默认输出 m0-analysis.tar.gz
#   ./docker/pack.sh m0-v1.0.tar.gz     # 指定文件名

set -e

# 颜色
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 参数
OUTPUT_FILE=${1:-m0-analysis.tar.gz}

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PARENT_DIR="$(dirname "$PROJECT_DIR")"

cd "$PARENT_DIR"

# 获取目录名
DIR_NAME=$(basename "$PROJECT_DIR")

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - 打包${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "源目录: $PROJECT_DIR"
echo "输出文件: $PARENT_DIR/$OUTPUT_FILE"
echo ""

echo -e "${YELLOW}打包中...${NC}"

# 排除的目录和文件
tar -czvf "$OUTPUT_FILE" \
    --exclude="$DIR_NAME/data/output" \
    --exclude="$DIR_NAME/data/processed" \
    --exclude="$DIR_NAME/data_bk" \
    --exclude="$DIR_NAME/script" \
    --exclude="$DIR_NAME/logs" \
    --exclude="$DIR_NAME/venv*" \
    --exclude="$DIR_NAME/__pycache__" \
    --exclude="$DIR_NAME/.git" \
    --exclude="$DIR_NAME/.env" \
    --exclude="*.pyc" \
    --exclude="*.pyo" \
    --exclude=".DS_Store" \
    "$DIR_NAME/"

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ 打包完成${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "文件信息:"
ls -lh "$OUTPUT_FILE"
echo ""
echo "包含内容:"
tar -tzvf "$OUTPUT_FILE" | head -20
echo "..."
echo ""
echo "使用方法:"
echo ""
echo "1. 上传到服务器:"
echo "   scp $OUTPUT_FILE user@server:/opt/"
echo ""
echo "2. 在服务器上解压:"
echo "   ssh user@server"
echo "   cd /opt"
echo "   tar -xzvf $OUTPUT_FILE"
echo "   mv $DIR_NAME m0-analysis"
echo ""
echo "3. 配置并运行:"
echo "   cd m0-analysis"
echo "   cp docker/env.example .env"
echo "   vim .env  # 配置API密钥"
echo "   ./docker/build.sh"
echo "   ./docker/run.sh batch -n 100 -w 5"

