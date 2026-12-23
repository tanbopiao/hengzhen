# EVIDENCE · 声称即对账

## 声称即对账表

| 产品声称 | 证据类型 | 如何复现 | 预期结果 |
| --- | --- | --- | --- |
| LeRobot v2.x/v3.0 自动识别与适配留底（格式/版本/特征映射/关节数/帧数） | 功能实测 | hengzhen detect <data_dir> | 留底字段齐全，与数据实际一致 |
| 四查＋五道闸体检，四查有命中退出码 1，全净输出 CLEAN | 功能实测 | hengzhen check <data_dir> | 退出码与输出语义一致 |
| 反路注入 D1–D8 单类缺陷评估拦截率与归因 | 功能实测 | hengzhen inject <data_dir> -d D1时间戳非单调 -r 0.1 | 输出拦截率与归因报告 |
| GB/Z 218.1 条款检查组与 A/B/C/D 可信度分级 | 功能实测 | 跑 tests/test_grading_gbz.py | 分级与条款检查通过 |

> 定性声称以文档审读与结构核对为准；可跑命令以本机重跑为准。

## 一键复现

```bash
hengzhen detect <data_dir>    # 识别数据格式并打印适配留底
python3 -m pytest tests/ -q
```

## 回链

维护者站点与成果总册：[huodouai.com](https://huodouai.com)
