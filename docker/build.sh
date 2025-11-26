#!/bin/bash
# M0基线分析系统 - Docker构建脚本
#
# 用法: ./docker/build.sh [tag]
# 示例: ./docker/build.sh v1.0

set -e

# 颜色
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 参数
TAG=${1:-latest}
IMAGE_NAME="m0-analysis"

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - Docker构建${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "镜像名称: ${IMAGE_NAME}:${TAG}"
echo "构建目录: ${PROJECT_DIR}"
echo ""

# 构建镜像
echo -e "${YELLOW}开始构建...${NC}"
docker build -t ${IMAGE_NAME}:${TAG} .

# 同时打latest标签
if [ "$TAG" != "latest" ]; then
    docker tag ${IMAGE_NAME}:${TAG} ${IMAGE_NAME}:latest
fi

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ 构建完成${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "镜像信息:"
docker images ${IMAGE_NAME}
echo ""
echo "使用方法:"
echo "  docker run --rm ${IMAGE_NAME}:${TAG} --help"
echo "  docker-compose run --rm m0 batch -n 100 -w 5"

