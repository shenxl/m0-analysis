#!/bin/bash
# M0基线分析系统 - 数据下载脚本
#
# 用法: ./docker/download.sh <user@server> [远程路径] [本地路径]
# 示例:
#   ./docker/download.sh root@192.168.1.100
#   ./docker/download.sh root@192.168.1.100 /opt/m0-analysis ./downloads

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
    echo "用法: $0 <user@server> [远程路径] [本地路径]"
    echo ""
    echo "示例:"
    echo "  $0 root@192.168.1.100"
    echo "  $0 root@192.168.1.100 /opt/m0-analysis"
    echo "  $0 root@192.168.1.100 /opt/m0-analysis ./downloads"
    echo ""
    echo "下载内容:"
    echo "  - data/output/analysis_results/*.json  (分析结果)"
    echo "  - data/output/m0_reports/*.xlsx        (Excel报告)"
    echo "  - data/output/m0_reports/*.docx        (Word报告)"
    echo "  - data/processed/*.xlsx                (处理后数据)"
    exit 1
fi

SERVER=$1
REMOTE_PATH=${2:-/opt/m0-analysis}
LOCAL_PATH=${3:-./downloads}

# 获取时间戳
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
DOWNLOAD_DIR="${LOCAL_PATH}/${TIMESTAMP}"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - 数据下载${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "服务器: $SERVER"
echo "远程路径: $REMOTE_PATH"
echo "本地路径: $DOWNLOAD_DIR"
echo ""

# 创建本地目录
mkdir -p "$DOWNLOAD_DIR/analysis_results"
mkdir -p "$DOWNLOAD_DIR/m0_reports"
mkdir -p "$DOWNLOAD_DIR/processed"

# 下载分析结果
echo -e "${YELLOW}[1/4] 下载分析结果 (JSON)...${NC}"
rsync -avz --progress \
    "$SERVER:$REMOTE_PATH/data/output/analysis_results/*.json" \
    "$DOWNLOAD_DIR/analysis_results/" 2>/dev/null || echo "  (无文件或目录不存在)"

# 下载Excel报告
echo ""
echo -e "${YELLOW}[2/4] 下载Excel报告...${NC}"
rsync -avz --progress \
    "$SERVER:$REMOTE_PATH/data/output/m0_reports/*.xlsx" \
    "$DOWNLOAD_DIR/m0_reports/" 2>/dev/null || echo "  (无文件或目录不存在)"

# 下载Word报告
echo ""
echo -e "${YELLOW}[3/4] 下载Word报告...${NC}"
rsync -avz --progress \
    "$SERVER:$REMOTE_PATH/data/output/m0_reports/*.docx" \
    "$DOWNLOAD_DIR/m0_reports/" 2>/dev/null || echo "  (无文件或目录不存在)"

# 下载处理后数据
echo ""
echo -e "${YELLOW}[4/4] 下载处理后数据...${NC}"
rsync -avz --progress \
    "$SERVER:$REMOTE_PATH/data/processed/*.xlsx" \
    "$DOWNLOAD_DIR/processed/" 2>/dev/null || echo "  (无文件或目录不存在)"
rsync -avz --progress \
    "$SERVER:$REMOTE_PATH/data/processed/*.parquet" \
    "$DOWNLOAD_DIR/processed/" 2>/dev/null || echo "  (无文件或目录不存在)"

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✓ 下载完成${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "下载位置: $DOWNLOAD_DIR"
echo ""
echo "文件统计:"
echo "  分析结果: $(ls -1 $DOWNLOAD_DIR/analysis_results/*.json 2>/dev/null | wc -l | tr -d ' ') 个JSON文件"
echo "  Excel报告: $(ls -1 $DOWNLOAD_DIR/m0_reports/*.xlsx 2>/dev/null | wc -l | tr -d ' ') 个文件"
echo "  Word报告: $(ls -1 $DOWNLOAD_DIR/m0_reports/*.docx 2>/dev/null | wc -l | tr -d ' ') 个文件"
echo "  处理数据: $(ls -1 $DOWNLOAD_DIR/processed/* 2>/dev/null | wc -l | tr -d ' ') 个文件"
echo ""
echo "总大小: $(du -sh $DOWNLOAD_DIR | cut -f1)"

# 创建最新下载的软链接
ln -sfn "$TIMESTAMP" "${LOCAL_PATH}/latest"
echo ""
echo "快捷访问: ${LOCAL_PATH}/latest"

