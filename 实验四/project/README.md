# 拾光二手交易系统

Python 3.12+、Tkinter/ttk、SQLite 与 Pillow 的本地桌面应用。商品、预约及交付阶段分别保存；Market 组合服务，Store 管理连接和事务。

从提交目录安装并运行：

```bash
python -m pip install ./project
python project/run.py --help
python project/run.py
```

运行参数以 `--help` 为准；演示与测试使用独立临时目录，不打开真实业务数据库。GUI 需要可用的 Tk 环境。详细实验命令见顶层复现说明；`requirements-test.txt` 为 pytest/coverage，`requirements-analysis.txt` 为静态工具，运行依赖声明在 pyproject.toml。
