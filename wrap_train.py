#!/usr/bin/env python3
"""
wrap_train.py - 在 Linux 上运行训练并自动记录实验

用法:
    python wrap_train.py "python train.py --config config.yaml" \
        --name grapes_tp_v2.1 --project grapes

它会:
  1. 创建 runs/<name>/ 目录
  2. tee 训练输出到 training.log
  3. 训练结束后自动调 parse_log.py 生成 experiment.json + loss 曲线 PNG
  4. 写入 COMPLETED/FAILED flag 文件
  5. 复制 config 文件到 runs/<name>/
"""

import subprocess
import os
import shutil
import argparse
from datetime import datetime

# 本脚本所在目录，用于定位 parse_log.py
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def main():
    parser = argparse.ArgumentParser(description="一键启动训练 + 自动记录")
    parser.add_argument("cmd", help="训练命令（用引号包裹）")
    parser.add_argument("--name", required=True, help="实验名称")
    parser.add_argument("--project", default="default", help="项目名")
    parser.add_argument("--config", default=None, help="配置文件路径（自动复制）")
    parser.add_argument("--runs-dir", default="runs", help="实验记录根目录（建议用绝对路径或相对于 RE 根目录）")
    parser.add_argument("--note", default="", help="备注")
    parser.add_argument("--tags", default="", help="标签")
    args = parser.parse_args()

    # 创建实验目录
    run_dir = os.path.join(args.runs_dir, args.name)
    os.makedirs(run_dir, exist_ok=True)

    log_path = os.path.join(run_dir, "training.log")

    print(f"[wrap] 实验目录: {run_dir}")
    print(f"[wrap] 日志文件: {log_path}")
    print(f"[wrap] 训练命令: {args.cmd}")
    print(f"[wrap] 开始时间: {datetime.now()}")
    print("=" * 60)

    # 复制配置文件
    if args.config:
        config_dst = os.path.join(run_dir, os.path.basename(args.config))
        shutil.copy2(args.config, config_dst)
        print(f"[wrap] 已复制配置: {config_dst}")

    # 执行训练（tee 到日志文件）
    cmd_str = f"{args.cmd} 2>&1 | tee {log_path}"
    ret = subprocess.run(cmd_str, shell=True, executable="/bin/bash")

    print(f"\n[wrap] 结束时间: {datetime.now()}")
    print(f"[wrap] 训练退出码: {ret.returncode}")

    # 自动运行 parse_log（含 loss 曲线生成）
    parse_log_path = os.path.join(SCRIPT_DIR, "parse_log.py")
    parse_cmd = f"python {parse_log_path} {log_path} --name {args.name} --plot"
    if args.note:
        parse_cmd += f" --note '{args.note}'"
    if args.tags:
        parse_cmd += f" --tags '{args.tags}'"
    if ret.returncode != 0:
        parse_cmd += " --status failed"

    print(f"[wrap] 自动运行: {parse_cmd}")
    subprocess.run(parse_cmd, shell=True)

    # 写入 flag 文件（供外部脚本检测训练状态）
    flag_name = "COMPLETED" if ret.returncode == 0 else "FAILED"
    flag_path = os.path.join(run_dir, flag_name)
    with open(flag_path, "w") as f:
        f.write(f"exit_code={ret.returncode}\n")
    print(f"[wrap] 状态标记: {flag_path}")
    print("[wrap] 完成！请用 git 提交 experiment.json 回本地。")