#!/bin/bash
# M0基线分析系统 - 运行脚本

# 设置环境变量（如果没有.env文件）
# export DEEPSEEK_API_KEY="your-api-key"

# 进入项目目录
cd "$(dirname "$0")"

# 激活虚拟环境（如果存在）
if [ -d "../venv_new" ]; then
    source ../venv_new/bin/activate
elif [ -d "venv" ]; then
    source venv/bin/activate
fi

# 检查参数
if [ $# -eq 0 ]; then
    echo "用法: ./run.sh <command> [options]"
    echo ""
    echo "命令:"
    echo "  merge     合并原始数据"
    echo "  analyze   分析M0基线"
    echo "  report    生成报告"
    echo "  all       执行全部流程"
    echo ""
    echo "示例:"
    echo "  ./run.sh all --batch 10"
    echo "  ./run.sh analyze --patients 00066633,00003898"
    exit 0
fi

# 运行程序
python -m src.main "$@"

