#!/bin/bash
# deploy_to_project.sh — 在单个项目目录内部署训练追踪工作流
# 把本脚本 + parse_log.py + wrap_train.py 放在一起
# 用法: bash deploy_to_project.sh /path/to/project
#
# 示例:
#   cd ~/workflow_tools
#   bash deploy_to_project.sh ~/grapes
#   bash deploy_to_project.sh ~/cldas
#   bash deploy_to_project.sh ~/modelcompare

set -e

PROJ_DIR="${1:-$(pwd)}"

if [ ! -d "$PROJ_DIR" ]; then
    echo "错误: 目录不存在: $PROJ_DIR"
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPTS_DST="$PROJ_DIR/scripts"
RUNS_DST="$PROJ_DIR/runs"

echo "部署训练追踪到: $PROJ_DIR"
echo ""

# 1. 复制核心脚本
echo "[1/3] 复制 parse_log.py + wrap_train.py..."
mkdir -p "$SCRIPTS_DST"
cp "$SCRIPT_DIR/parse_log.py" "$SCRIPTS_DST/"
cp "$SCRIPT_DIR/wrap_train.py" "$SCRIPTS_DST/"
echo "  ✓ $SCRIPTS_DST/parse_log.py"
echo "  ✓ $SCRIPTS_DST/wrap_train.py"

# 2. 创建 runs 目录 + .gitkeep
echo "[2/3] 创建 runs/ 目录..."
mkdir -p "$RUNS_DST"
touch "$RUNS_DST/.gitkeep"

# 3. 生成 run_with_tracking.sh
echo "[3/3] 生成 run_with_tracking.sh..."
cat > "$SCRIPTS_DST/run_with_tracking.sh" << 'INNER_EOF'
#!/bin/bash
# 训练追踪入口 — 从项目根目录调用
# 用法:
#   bash scripts/run_with_tracking.sh \
#       "python main.py --cfg_path configs/xxx.yaml --save_dir save_dir/test" \
#       --name exp_name --tags grapes,t2m --note "备注"

PROJ_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT_DIR="$PROJ_ROOT/scripts"
RUNS_DIR="$PROJ_ROOT/runs"

echo "[track] 项目目录: $PROJ_ROOT"
echo "[track] runs 目录: $RUNS_DIR"

python3 "$SCRIPT_DIR/wrap_train.py" \
    "$@" \
    --runs-dir "$RUNS_DIR"

# 提示 git 操作
echo ""
echo "训练结束后提交实验数据:"
echo "  cd $PROJ_ROOT"
echo "  git add runs/"
echo "  git commit -m \"exp: <实验名>\""
echo "  git push"
INNER_EOF
chmod +x "$SCRIPTS_DST/run_with_tracking.sh"
echo "  ✓ $SCRIPTS_DST/run_with_tracking.sh"

# 4. 更新 .gitignore
GITIGNORE="$PROJ_DIR/.gitignore"
if ! grep -q "runs/\*\.log" "$GITIGNORE" 2>/dev/null; then
    echo "" >> "$GITIGNORE"
    echo "# 训练日志（大文件），仅保留结构化 experiment.json" >> "$GITIGNORE"
    echo "runs/*.log" >> "$GITIGNORE"
    echo "  ✓ 已更新 .gitignore"
fi

echo ""
echo "========================================="
echo "  部署完成"
echo "========================================="
echo ""
echo "  使用方法:"
echo "    cd $PROJ_DIR"
echo "    bash scripts/run_with_tracking.sh \\"
echo "        \"python main.py --cfg_path configs/xxx.yaml --save_dir save_dir/test\" \\"
echo "        --name exp_name --tags grapes,t2m"
echo ""
echo "  手动 parse 已有日志:"
echo "    python3 $SCRIPTS_DST/parse_log.py logfile --name exp --tags xxx --plot"
echo ""
echo "  Git 同步:"
echo "    cd $PROJ_DIR"
echo "    git add scripts/ runs/"
echo "    git commit -m \"chore: 部署训练追踪工具\""
echo "    git push"
echo ""
