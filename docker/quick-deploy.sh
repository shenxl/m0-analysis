#!/bin/bash
# M0基线分析系统 - 快速部署脚本
#
# 用法: ./docker/quick-deploy.sh <user@server> [远程路径]
# 示例:
#   ./docker/quick-deploy.sh root@192.168.1.100
#   ./docker/quick-deploy.sh root@192.168.1.100 /opt/m0-analysis

set -e

# 颜色
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# 参数检查
if [ -z "$1" ]; then
    echo -e "${RED}错误: 请提供服务器地址${NC}"
    echo ""
    echo "用法: $0 <user@server> [远程路径]"
    echo ""
    echo "示例:"
    echo "  $0 root@192.168.1.100"
    echo "  $0 root@192.168.1.100 /opt/m0-analysis"
    exit 1
fi

SERVER=$1
REMOTE_PATH=${2:-/opt/m0-analysis}

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - 快速部署${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "本地路径: $PROJECT_ROOT"
echo "服务器: $SERVER"
echo "远程路径: $REMOTE_PATH"
echo ""

# 检查是否有未提交的更改
if [ -d .git ]; then
    if [ -n "$(git status --porcelain)" ]; then
        echo -e "${YELLOW}警告: 存在未提交的更改${NC}"
        echo ""
        git status --short
        echo ""
        read -p "是否继续部署? (y/N) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            echo "部署取消"
            exit 0
        fi
    fi
fi

# 步骤1: 同步代码
echo -e "${YELLOW}[1/3] 同步代码到服务器...${NC}"
rsync -avz --delete --progress \
    --exclude '.git/' \
    --exclude '__pycache__/' \
    --exclude 'venv*/' \
    --exclude 'data/processed/' \
    --exclude 'data/output/' \
    --exclude 'logs/' \
    --exclude '.env' \
    --exclude 'downloads/' \
    --exclude '*.pyc' \
    --exclude '.DS_Store' \
    ./ "$SERVER:$REMOTE_PATH/"

echo ""
echo -e "${YELLOW}[2/3] 构建Docker镜像...${NC}"
ssh "$SERVER" << ENDSSH
cd $REMOTE_PATH

# 确保.env存在
if [ ! -f .env ]; then
    if [ -f docker/env.example ]; then
        cp docker/env.example .env
        echo "  已创建.env文件，请配置DEEPSEEK_API_KEY"
    fi
fi

# 设置脚本权限
chmod +x docker/*.sh

# 构建镜像
docker build -t m0-analysis:latest .

echo ""
echo "✓ 镜像构建完成"
ENDSSH

echo ""
echo -e "${YELLOW}[3/3] 验证部署...${NC}"
ssh "$SERVER" << ENDSSH
cd $REMOTE_PATH

# 检查镜像
if docker images m0-analysis:latest --format "{{.Repository}}" | grep -q "m0-analysis"; then
    echo "  ✓ Docker镜像: m0-analysis:latest"
else
    echo "  ✗ Docker镜像构建失败"
    exit 1
fi

# 检查.env
if [ -f .env ] && grep -q "DEEPSEEK_API_KEY=sk-" .env; then
    echo "  ✓ API密钥已配置"
else
    echo "  ⚠ 请配置.env中的DEEPSEEK_API_KEY"
fi

# 显示数据文件
echo ""
echo "数据文件:"
if [ -f data/手动处理样本.xlsx ]; then
    echo "  ✓ data/手动处理样本.xlsx"
else
    echo "  ⚠ 缺少 data/手动处理样本.xlsx"
fi

if [ -f data/His系统导出数据.xlsx ]; then
    echo "  ✓ data/His系统导出数据.xlsx"
else
    echo "  ⚠ 缺少 data/His系统导出数据.xlsx"
fi
ENDSSH

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ 部署完成${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "后续操作:"
echo ""
echo "1. SSH登录服务器:"
echo "   ssh $SERVER"
echo "   cd $REMOTE_PATH"
echo ""
echo "2. 配置API密钥 (如果尚未配置):"
echo "   vim .env"
echo ""
echo "3. 运行分析:"
echo "   ./docker/run.sh merge                    # 合并数据"
echo "   ./docker/run.sh batch -n 100 -w 5        # 分析100个患者"
echo "   ./docker/run.sh report                   # 生成报告"
echo ""
echo "4. 下载结果到本地:"
echo "   ./docker/download.sh $SERVER $REMOTE_PATH"

