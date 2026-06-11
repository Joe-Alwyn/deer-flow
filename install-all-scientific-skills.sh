#!/bin/bash
# ============================================================
# scientific-agent-skills 批量安装脚本
# 仓库: https://github.com/K-Dense-AI/scientific-agent-skills
# 用法: bash install-all-scientific-skills.sh
# ============================================================

set -e

REPO="K-Dense-AI/scientific-agent-skills"

# 从 GitHub API 获取所有技能名称
echo "🔍 正在从 GitHub 获取完整技能列表..."
SKILLS=$(curl -s "https://api.github.com/repos/${REPO}/contents/skills" | grep '"name"' | sed 's/.*"name": *"\([^"]*\)".*/\1/')

TOTAL=$(echo "$SKILLS" | wc -l)
echo "📦 共找到 ${TOTAL} 个技能，开始安装..."
echo ""

SUCCESS=0
FAIL=0
FAILED_LIST=""

for skill in $SKILLS; do
  echo -n "  ⏳ 安装 ${skill}... "
  if npx skills add "${REPO}@${skill}" -g -y > /dev/null 2>&1; then
    echo "✅"
    SUCCESS=$((SUCCESS + 1))
  else
    echo "❌"
    FAIL=$((FAIL + 1))
    FAILED_LIST="${FAILED_LIST}  - ${skill}\n"
  fi
done

echo ""
echo "=========================================="
echo "  安装完成！"
echo "  ✅ 成功: ${SUCCESS}"
echo "  ❌ 失败: ${FAIL}"
echo "  📊 总计: ${TOTAL}"
echo "=========================================="

if [ $FAIL -gt 0 ]; then
  echo ""
  echo "失败的技能:"
  echo -e "$FAILED_LIST"
  echo "你可以手动重试，例如:"
  echo "  npx skills add ${REPO}@<skill-name> -g -y"
fi

# 链接到 DeerFlow 项目
echo ""
echo "🔗 正在链接技能到 DeerFlow 项目..."

# 查找项目根目录
find_project_root() {
  local dir="$PWD"
  while [[ "$dir" != "/" ]]; do
    if [[ -f "$dir/deer-flow.code-workspace" ]]; then
      echo "$dir"
      return 0
    fi
    dir="$(dirname "$dir")"
  done
  echo ""
  return 1
}

PROJECT_ROOT=$(find_project_root)

if [[ -z "$PROJECT_ROOT" ]]; then
  echo "⚠️  未找到 DeerFlow 项目根目录 (deer-flow.code-workspace)"
  echo "   请 cd 到 DeerFlow 项目目录后重新运行此脚本"
  echo "   或者手动创建链接:"
  echo "   ln -sf ~/.agents/skills/<skill-name> <your-deerflow-path>/skills/custom/"
else
  SKILL_TARGET="$PROJECT_ROOT/skills/custom"
  mkdir -p "$SKILL_TARGET"
  
  LINKED=0
  for skill in $SKILLS; do
    SOURCE="$HOME/.agents/skills/${skill}"
    if [[ -d "$SOURCE" ]]; then
      ln -sf "$SOURCE" "$SKILL_TARGET/"
      LINKED=$((LINKED + 1))
    fi
  done
  
  echo "✅ 已链接 ${LINKED} 个技能到 ${SKILL_TARGET}"
fi

echo ""
echo "🎉 全部完成！重启 DeerFlow 后即可使用新技能。"
