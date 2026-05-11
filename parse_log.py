#!/usr/bin/env python3
"""
parse_log.py - 从训练日志文件中提取结构化实验数据
支持 DiC-main / DiC-SR / CLDAS RESSHIFT 三种日志格式

用法:
    python parse_log.py training.log --name "实验名"
    python parse_log.py runs/tp_v2.1/training.log --name tp_v2.1
"""

import re
import json
import os
import argparse
from datetime import datetime


# ── 聚合计算 ────────────────────────────────────────────

def compute_aggregate(values):
    """从数值列表计算聚合统计（兼容 gen_overall_summary / dashboard）"""
    if not values:
        return None

    first = values[0]
    last = values[-1]

    if last < first:
        trend = "decreasing"
    elif last > first:
        trend = "increasing"
    else:
        trend = "stable"

    return {
        "count": len(values),
        "first": round(first, 6),
        "last": round(last, 6),
        "min": round(min(values), 6),
        "max": round(max(values), 6),
        "mean": round(sum(values) / len(values), 6),
        "trend": trend,
    }


# ── 基础解析器 ────────────────────────────────────────────

def parse_generic(log_path):
    """通用解析：从日志中提取 loss 曲线、验证指标和 epoch 信息"""
    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    loss_curve = []
    final_metrics = {}
    max_epoch = None

    for line in lines:
        # ── Loss 提取 ──────────────────────────────────────

        # DiC-main: (step=0000100) Train Loss: 0.1234, Train Steps/Sec: 12.34
        m = re.search(r"\(step=(\d+)\)\s+Train Loss:\s*([\d.e+\-]+)", line)
        if m:
            loss_curve.append({"step": int(m.group(1)), "loss": round(float(m.group(2)), 6)})

        # DiC-SR / 通用: Epoch 5 Step 250 Loss 0.123456
        m = re.search(r"Epoch\s+(\d+)\s+Step\s+(\d+)\s+Loss\s+([\d.e+\-]+)", line)
        if m:
            epoch_num = int(m.group(1))
            if max_epoch is None or epoch_num > max_epoch:
                max_epoch = epoch_num
            loss_curve.append({"step": int(m.group(2)), "loss": round(float(m.group(3)), 6)})

        # Epoch X completed | loss=... trend=...
        m = re.search(r"Epoch\s+(\d+)\s+completed.*loss=([\d.e+\-]+)", line)
        if m:
            epoch_num = int(m.group(1))
            if max_epoch is None or epoch_num > max_epoch:
                max_epoch = epoch_num
            loss_curve.append({"step": None, "loss": round(float(m.group(2)), 6)})

        # CLDAS RESSHIFT: Train: 000250/400000, Loss/MSE: t(1):3.3e-01/3.3e-01, ...
        m = re.search(r"Train:\s*(\d+)/\d+,\s*Loss/MSE:.*?t\(\d+\):([\d.e+\-]+)/", line)
        if m:
            loss_curve.append({"step": int(m.group(1)), "loss": round(float(m.group(2)), 6)})

        # ── 验证指标提取 ───────────────────────────────────

        # 完整指标行: PSNR=27.77, LPIPS=0.4137, SSIM=0.9992, MAE=0.0978, RMSE=0.1412, CC=0.5077, Bias=0.0229, R²=-7.3308
        metrics_in_line = {
            "psnr":    r"PSNR=([\d.e+\-]+)",
            "lpips":   r"LPIPS=([\d.e+\-]+)",
            "ssim":    r"SSIM=([\d.e+\-]+)",
            "mae":     r"MAE=([\d.e+\-]+)",
            "rmse":    r"RMSE=([\d.e+\-]+)",
            "cc":      r"CC=([\d.e+\-]+)",
            "bias":    r"Bias=([\d.e+\-]+)",
            "r2":      r"R²=([\d.e+\-]+)",
        }
        for key, pattern in metrics_in_line.items():
            m = re.search(pattern, line)
            if m:
                try:
                    final_metrics[key] = round(float(m.group(1)), 4)
                except ValueError:
                    final_metrics[key] = float(m.group(1))

    # 按 step 排序
    loss_curve.sort(key=lambda x: x["step"] if x["step"] is not None else 0)

    return loss_curve, final_metrics, max_epoch


def read_config(log_path):
    """尝试从日志同目录读取 yaml/json 配置文件"""
    log_dir = os.path.dirname(os.path.abspath(log_path))
    config = {}
    for fname in os.listdir(log_dir):
        if fname.endswith((".yaml", ".yml", ".json")):
            try:
                with open(os.path.join(log_dir, fname), "r") as f:
                    if fname.endswith(".json"):
                        config = json.load(f)
                    else:
                        config["_config_file"] = fname
            except Exception:
                pass
    return config


def compute_duration(log_path):
    """估算训练时长（从首条到最后一条日志的时间差）"""
    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    first_ts = last_ts = None
    # 匹配常见时间戳格式: [2024-01-01 12:00:00] 或 2024-01-01 12:00:00
    ts_pattern = re.compile(r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})")
    for line in lines:
        m = ts_pattern.search(line)
        if m:
            if first_ts is None:
                first_ts = m.group(1)
            last_ts = m.group(1)
    if first_ts and last_ts:
        try:
            t1 = datetime.strptime(first_ts, "%Y-%m-%d %H:%M:%S")
            t2 = datetime.strptime(last_ts, "%Y-%m-%d %H:%M:%S")
            return round((t2 - t1).total_seconds() / 60, 1)
        except Exception:
            pass
    return None


def inject(config_params):
    """如果日志中出现 --lr 1e-4 等命令行参数，自动注入到 config"""
    # 稍后可以通过解析日志实现
    pass


# ── Loss 曲线可视化 ───────────────────────────────────────

def plot_loss_curve(loss_curve, title, out_path):
    """生成 loss 曲线 PNG 图片（需要 matplotlib）"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("[WARN] matplotlib 未安装，跳过 loss 曲线图生成")
        return

    steps = []
    values = []
    for pt in loss_curve:
        s = pt.get("step")
        v = pt.get("loss")
        if v is not None:
            steps.append(s if s is not None else len(steps) + 1)
            values.append(v)

    if not values:
        return

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(steps, values, linewidth=0.5, alpha=0.8)
    ax.set_xlabel("Step")
    ax.set_ylabel("Loss")
    ax.set_title(title or "Training Loss Curve")
    ax.grid(True, alpha=0.3)

    # 平滑移动平均线
    if len(values) > 50:
        try:
            import numpy as np
        except ImportError:
            pass
        else:
            window = max(len(values) // 50, 5)
            smoothed = np.convolve(values, np.ones(window) / window, mode="valid")
            smooth_steps = steps[:len(smoothed)]
            ax.plot(smooth_steps, smoothed, linewidth=1.5, color="red", alpha=0.9, label=f"SMA({window})")
            ax.legend()

    fig.tight_layout()
    fig.savefig(out_path, dpi=100)
    plt.close(fig)
    print(f"[OK]  Loss 曲线图已保存: {out_path}")

# ── 主入口 ────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="从训练日志提取结构化实验数据")
    parser.add_argument("log_file", help="训练日志文件路径")
    parser.add_argument("--name", required=True, help="实验名称（如 grapes_tp_v2.1）")
    parser.add_argument("--note", default="", help="额外备注")
    parser.add_argument("--tags", default="", help="标签，逗号分隔（如 grapes,tp）")
    parser.add_argument(
        "--out",
        default=None,
        help="输出 JSON 路径（默认: 日志同目录的 experiment.json）",
    )
    parser.add_argument("--status", default=None, help="手动指定状态: completed/failed/running")
    parser.add_argument("--plot", action="store_true", help="自动生成 loss 曲线 PNG（需要 matplotlib）")
    args = parser.parse_args()

    log_path = os.path.abspath(args.log_file)
    if not os.path.exists(log_path):
        print(f"[ERROR] 日志文件不存在: {log_path}")
        return

    print(f"[INFO] 解析日志: {log_path}")

    # 1. 解析核心数据
    loss_curve, final_metrics, max_epoch = parse_generic(log_path)

    # 2. 读取配置（如果有）
    config_params = read_config(log_path)

    # 3. 估算训练时长
    duration = compute_duration(log_path)

    # 4. 计算聚合统计（兼容 gen_overall_summary.py / dashboard.py）
    loss_values = [pt["loss"] for pt in loss_curve]
    loss_aggregate = compute_aggregate(loss_values)

    # 如果 final_metrics 中有 PSNR，生成单项聚合
    psnr_aggregate = None
    if "psnr" in final_metrics:
        psnr_aggregate = {
            "count": 1,
            "first": final_metrics["psnr"],
            "last": final_metrics["psnr"],
            "min": final_metrics["psnr"],
            "max": final_metrics["psnr"],
            "mean": final_metrics["psnr"],
            "trend": "stable",
        }

    # 5. 组装实验记录（同时兼容新旧两种消费端）
    experiment = {
        "name": args.name,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "log_file": log_path,
        "loss_curve": loss_curve,          # 供 dashboard --verbose 使用
        "final_metrics": final_metrics,     # 供人工查看
        "loss": loss_aggregate,            # 供 gen_overall_summary / dashboard 总览
        "psnr": psnr_aggregate,            # 供 gen_overall_summary / dashboard 总览
        "epochs": max_epoch,               # 供 gen_overall_summary
        "max_epoch": max_epoch,            # 兼容旧格式
        "config_params": config_params,
        "duration_min": duration,
        "status": args.status or ("completed" if final_metrics else "unknown"),
        "tags": [t.strip() for t in args.tags.split(",") if t.strip()],
        "note": args.note,
    }

    # 6. 写入文件
    out_path = args.out or os.path.join(
        os.path.dirname(log_path), "experiment.json"
    )
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(experiment, f, indent=2, ensure_ascii=False)

    # 6.5. 生成 loss 曲线图（可选）
    if args.plot and loss_curve:
        plot_path = os.path.join(
            os.path.dirname(log_path), "loss_curve.png"
        )
        plot_loss_curve(loss_curve, args.name, plot_path)

    # 7. 打印摘要
    print(f"\n{'='*50}")
    print(f"  实验: {args.name}")
    print(f"  状态: {experiment['status']}")
    print(f"  记录到: {out_path}")
    if duration:
        print(f"  训练时长: {duration} min")
    if max_epoch is not None:
        print(f"  最大 Epoch: {max_epoch}")
    print(f"  Loss 记录数: {len(loss_curve)} 个数据点")
    if loss_aggregate:
        print(f"  Loss: {loss_aggregate['first']:.6f} → {loss_aggregate['last']:.6f} (avg {loss_aggregate['mean']:.6f}, {loss_aggregate['trend']})")
    if psnr_aggregate:
        print(f"  PSNR: {psnr_aggregate['mean']:.2f}")
    if final_metrics:
        print(f"  {'='*50}")
        for k, v in final_metrics.items():
            print(f"  {k.upper():>6}: {v}")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
