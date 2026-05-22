#!/usr/bin/env bash
# 启动 AILTK 后端（开发模式）
set -e
cd "$(dirname "$0")/../backend"

if [ ! -d ".venv" ]; then
  echo "[1/3] 创建 Python 虚拟环境 .venv ..."
  python3 -m venv .venv
fi

source .venv/bin/activate

echo "[2/3] 安装依赖 ..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo "[3/3] 启动 FastAPI 开发服务 http://localhost:8000 ..."
uvicorn app.main:app --reload --port 8000
