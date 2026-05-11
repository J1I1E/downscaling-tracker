# 训练追踪工具

parse_log + wrap_train 一键训练追踪，适用于 GRAPES/CLDAS 降尺度项目。

## 文件

| 文件 | 用途 |
|------|------|
| `parse_log.py` | 解析训练日志，生成 experiment.json |
| `wrap_train.py` | 训练包装器，自动记录并调用 parse_log |
| `deploy_to_project.sh` | 一键部署到项目目录 |

## 快速开始

```bash
git clone https://github.com/1710945166/downscaling-tracker.git
cd downscaling-tracker

# 部署到项目
bash deploy_to_project.sh ~/grapes
bash deploy_to_project.sh ~/cldas
```

## 每日使用

```bash
# 在项目目录下
bash scripts/run_with_tracking.sh \
    "python main.py --cfg_path configs/xxx.yaml --save_dir save_dir/test" \
    --name exp_name --tags grapes,t2m

# 手动解析已有日志
python3 scripts/parse_log.py logfile --name exp --tags xxx --plot

# 训练完成提交
git add runs/ && git commit -m "exp: xxx" && git push
```

## 依赖

所有脚本仅使用 Python 标准库，无额外 pip 依赖。
`parse_log.py --plot` 需要 matplotlib。
