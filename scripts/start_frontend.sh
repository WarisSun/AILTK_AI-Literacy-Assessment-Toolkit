#!/usr/bin/env bash
# 启动 AILTK 前端（开发模式）
set -e
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR/frontend"

# 使用项目内便携版 Node.js（避免系统未安装 node 的问题）
if [ -d "$ROOT_DIR/.tools/node/bin" ]; then
  export PATH="$ROOT_DIR/.tools/node/bin:$PATH"
  export HOME="$ROOT_DIR/.tools"
  echo "[info] 使用便携版 Node.js: $(node -v)"
fi

# macOS 沙箱下文件监听易耗尽 fd，改用轮询模式
export WATCHPACK_POLLING=true
export CHOKIDAR_USEPOLLING=true

if [ ! -d "node_modules" ]; then
  echo "[1/2] 安装前端依赖（已配置淘宝镜像 .npmrc，约 1–3 分钟）..."
  npm install --no-audit --no-fund
fi

echo "[2/2] 启动 Next.js 开发服务 http://localhost:3000 ..."
npm run dev
