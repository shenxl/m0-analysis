#!/bin/bash
# M0基线分析系统 - Docker调试脚本
#
# 用法: ./docker/debug.sh
# 用于诊断Docker环境中API调用失败的问题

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

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}M0基线分析系统 - Docker诊断${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# 1. 检查.env文件
echo -e "${YELLOW}[1/5] 检查.env文件...${NC}"
if [ -f ".env" ]; then
    echo "  ✓ .env文件存在"
    
    # 检查API_KEY
    if grep -q "DEEPSEEK_API_KEY=sk-" .env; then
        API_KEY=$(grep "DEEPSEEK_API_KEY" .env | cut -d'=' -f2)
        echo "  ✓ API_KEY已配置: ${API_KEY:0:20}..."
    else
        echo -e "  ${RED}✗ API_KEY未配置或格式错误${NC}"
        echo "    请在.env文件中设置: DEEPSEEK_API_KEY=sk-xxxxxx"
    fi
else
    echo -e "  ${RED}✗ .env文件不存在${NC}"
    echo "    请执行: cp docker/env.example .env && vim .env"
    exit 1
fi
echo ""

# 2. 检查Docker镜像
echo -e "${YELLOW}[2/5] 检查Docker镜像...${NC}"
if docker images m0-analysis:latest --format "{{.Repository}}" | grep -q "m0-analysis"; then
    echo "  ✓ m0-analysis:latest 镜像存在"
else
    echo -e "  ${YELLOW}⚠ 镜像不存在，开始构建...${NC}"
    ./docker/build.sh
fi
echo ""

# 3. 测试环境变量传递
echo -e "${YELLOW}[3/5] 测试环境变量传递...${NC}"
docker-compose run --rm m0 python -c "
import os
api_key = os.environ.get('DEEPSEEK_API_KEY', '')
if api_key and api_key.startswith('sk-'):
    print(f'  ✓ 环境变量正确传递: {api_key[:20]}...')
else:
    print('  ✗ 环境变量未传递或格式错误')
    print(f'    实际值: {api_key[:20] if api_key else \"(空)\"}...')
"
echo ""

# 4. 测试网络连通性
echo -e "${YELLOW}[4/5] 测试网络连通性...${NC}"
docker-compose run --rm m0 python -c "
import requests
import os

base_url = os.environ.get('DEEPSEEK_API_BASE_URL', 'https://api.deepseek.com')
try:
    resp = requests.get(base_url, timeout=10)
    print(f'  ✓ 可以访问 {base_url} (状态码: {resp.status_code})')
except Exception as e:
    print(f'  ✗ 无法访问 {base_url}')
    print(f'    错误: {e}')
"
echo ""

# 5. 测试API调用
echo -e "${YELLOW}[5/5] 测试API调用...${NC}"
docker-compose run --rm m0 python -c "
from src.config import get_settings
from src.llm import LLMClient

settings = get_settings()
print(f'  API Key: {settings.llm.api_key[:20]}...' if settings.llm.api_key else '  API Key: NOT SET')
print(f'  Base URL: {settings.llm.base_url}')
print(f'  Model: {settings.llm.model}')

try:
    client = LLMClient(settings)
    result = client.chat([{'role': 'user', 'content': '你好，请回复OK'}])
    content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
    print(f'  ✓ API调用成功')
    print(f'    响应: {content[:50]}')
except Exception as e:
    print(f'  ✗ API调用失败')
    print(f'    错误: {e}')
"
echo ""

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}诊断完成${NC}"
echo -e "${GREEN}========================================${NC}"

