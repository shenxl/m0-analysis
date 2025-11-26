# M0基线分析系统 Docker镜像
# 基于Python 3.11 slim版本

FROM python:3.11-slim

# 设置环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 【新增】主要就是加这一行，把国外源换成阿里云源
RUN sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list.d/debian.sources
RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/


# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制源代码
COPY src/ ./src/

# 创建数据目录
RUN mkdir -p /app/data/processed \
    /app/data/output/analysis_results \
    /app/data/output/m0_reports \
    /app/logs

# 设置数据卷
VOLUME ["/app/data", "/app/logs"]

# 不使用ENTRYPOINT，使用CMD以便灵活运行其他命令
# 用法:
#   docker-compose run --rm m0 batch -n 100        # 运行分析
#   docker-compose run --rm m0 python -c "..."     # 运行Python命令
CMD ["python", "-m", "src.main", "--help"]

