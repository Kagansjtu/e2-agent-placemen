#!/usr/bin/env bash
# sync.sh — 一条命令完成「提交 + 推送」到 GitHub
#
#   用法：
#     ./scripts/sync.sh "改动说明"
#     ./scripts/sync.sh                # 不带说明时自动生成时间戳
#
# 作用：把工作区的改动 git add -> git commit -> git push 到 origin/main。
# 带敏感文件拦截：.env、*.pem、私钥文件一旦出现在待提交列表，直接中止。
set -euo pipefail
cd "$(dirname "$0")/.."

msg="${1:-update: $(date '+%Y-%m-%d %H:%M:%S')}"

# 1) 敏感文件拦截（.env 与私钥绝不入库）
if git status --porcelain | grep -qE '(^|/)\.env$|\.pem$|id_ed25519$|id_rsa$'; then
  echo "!! 检测到敏感文件在待提交列表中，已中止。请检查 .gitignore。" >&2
  git status --porcelain >&2
  exit 1
fi

# 2) 暂存、提交
git add -A
if git diff --cached --quiet; then
  echo "工作区干净，没有需要提交的改动。"
  exit 0
fi
git commit -m "$msg"

# 3) 推送
git push -u origin main
echo "已同步到 GitHub：$(git remote get-url origin)"
