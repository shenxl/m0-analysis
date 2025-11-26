#!/bin/bash
# M0基线分析系统 - 部署脚本
#
# 用法: ./docker/deploy.sh <user@server> [远程路径]
# 示例: 
#   ./docker/deploy.sh root@192.168.1.100
#   ./docker/deploy.sh root@192.168.1.100 /data/m0-analysis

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
    echo "示例: $0 root@192.168.1.100"
    echo "      $0 root@192.168.1.100 /data/m0-analysis"
    exit 1
fi

SERVER=$1
REMOTE_PATH=${2:-/opt/m0-analysis}

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - 部署到服务器${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "服务器: $SERVER"
echo "远程路径: $REMOTE_PATH"
echo "本地路径: $PROJECT_DIR"
echo ""

# 确认
read -p "确认部署? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "已取消"
    exit 0
fi

echo ""
echo -e "${YELLOW}[1/4] 创建远程目录...${NC}"
ssh $SERVER "mkdir -p $REMOTE_PATH/data $REMOTE_PATH/logs"

echo ""
echo -e "${YELLOW}[2/4] 同步代码文件...${NC}"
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
    --exclude '.env' \
    ./ $SERVER:$REMOTE_PATH/

echo ""
echo -e "${YELLOW}[3/4] 设置执行权限...${NC}"
ssh $SERVER "chmod +x $REMOTE_PATH/docker/*.sh $REMOTE_PATH/src/*.sh 2>/dev/null || true"

echo ""
echo -e "${YELLOW}[4/4] 检查配置...${NC}"
ssh $SERVER "
    cd $REMOTE_PATH
    
    # 检查.env文件
    if [ ! -f .env ]; then
        echo '创建.env配置文件...'
        cp docker/env.example .env
        echo '⚠️ 请编辑 $REMOTE_PATH/.env 配置API密钥'
    fi
    
    # 检查数据文件
    echo ''
    echo '数据目录:'
    ls -la data/ 2>/dev/null || echo '  (空)'
"

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ 部署完成${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "后续步骤:"
echo ""
echo "1. 配置API密钥:"
echo "   ssh $SERVER 'vim $REMOTE_PATH/.env'"
echo ""
echo "2. 上传数据文件:"
echo "   scp data/手动处理样本.xlsx $SERVER:$REMOTE_PATH/data/"
echo "   scp data/His系统导出数据.xlsx $SERVER:$REMOTE_PATH/data/"
echo ""
echo "3. 构建Docker镜像:"
echo "   ssh $SERVER 'cd $REMOTE_PATH && ./docker/build.sh'"
echo ""
echo "4. 运行分析:"
echo "   ssh $SERVER 'cd $REMOTE_PATH && ./docker/run.sh batch -n 100 -w 5'"

