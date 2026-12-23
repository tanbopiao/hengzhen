# Agent 自装手册 — hengzhen

## 1. 环境确认

```bash
python3 --version
```

## 2. 安装

```bash
hengzhen detect <data_dir>    # 识别数据格式并打印适配留底
hengzhen check <data_dir>     # 体检：四查 + 五闸（四查有命中退出码 1，全净输出 CLEAN）
hengzhen inject <data_dir> -d D1时间戳非单调 -r 0.1   # 反路注入评估
```

## 3. 验证

```bash
python3 -m pytest tests/ -q
```

自检通过即安装成功。

## 4. 首次调用自检

按 README 的快速开始/最小用法跑一遍，输出与 README 预期一致即接入完成。

## 5. 常见问题

- **安装失败**：确认 Python 版本与网络可达；纯标准库实现无需额外系统依赖。
- **自检不过**：先确认在仓库根目录或包已正确安装；再对照 README 的边界说明节。
