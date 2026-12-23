---
name: hengzhen
description: 衡真·具身智能数据验真模块：给具身数据装一把可复算的尺子——数据集适配器（LeRobot v2.x/v3.0）、出生留底、物理一致性四查、五道闸、可信度 A/B/C/D 分级、GB/Z 218.1 条款检查组、反路注入 D1–D8。需要验真具身数据集时使用。
---

# hengzhen

具身智能数据验真模块——给具身数据装一把可复算的尺子。来源：《具身智能数据可信度评估方法》。

## 何时使用

- 需要识别并适配 LeRobot v2.x/v3.0 具身数据集
- 需要跑物理一致性四查与五道闸体检
- 需要做反路注入评估（拦截率与归因）与可信度分级

## 最小用法

```bash
hengzhen detect <data_dir>    # 识别数据格式并打印适配留底
hengzhen check <data_dir>     # 体检：四查 + 五闸（四查有命中退出码 1，全净输出 CLEAN）
hengzhen inject <data_dir> -d D1时间戳非单调 -r 0.1   # 反路注入评估
```

## 自检

```bash
python3 -m pytest tests/ -q
```
