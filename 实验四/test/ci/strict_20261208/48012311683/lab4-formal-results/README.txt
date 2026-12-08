局部形式化验证（ESBMC 8.8.0，Z3）

运行（在提交包根目录，先配置 Python 3.12 与测试依赖）：
python analyze/ESBMC/generate_models.py
python analyze/ESBMC/run_verification.py --esbmc <ESBMC可执行文件完整路径>
python analyze/ESBMC/replay_counterexamples.py

安装与接口依据：
https://esbmc.github.io/docs/python/usage/
https://github.com/esbmc/esbmc/releases/tag/v8.8
使用官方发布包的内置Z3，不将运行时pytest断言充当形式化证明。

实现与规格分离：
generate_models.py 从每份实际源码的AST提取目标表达式，保留 not 与无not、<= 与 <。
source_mapping.json 保存原文件、函数、代码段、行号、原SHA-256、投影后表达式及模型SHA-256。
A将合法交付方式映射成布尔邮寄标志，free_shipping映射成布尔值，运费为0..99,999,999整数分。
假定地址与交付方式已通过prepare_order前部校验。规格另行表达“邮寄且非包邮保存运费，其余为0”。
B保留current存在性、6种预约状态（0为WAITING）、deadline、now和only_id限制。
真实数据库正ID映射到1..1,000,000；0仅作为None哨兵；正ID间的相等/不等关系不变。
created_at范围0..MAX-DAY_MS，now为0..MAX，MAX=4,102,444,800,000，DAY_MS=86,400,000。
ESBMC将整数编码为64位位向量，上述加法与比较不溢出，等于deadline的输入未排除。
查询active_reservation的结果抽象为输入；状态修改抽象为expired布尔决定，不证明数据库事务或消息副作用。
真实有效预约只会处于活动状态，模型额外保留非WAITING状态检查不误到期；这扩大检查域，不据此宣称所有抽象状态都在数据库中可达。

前提可满足与关键分支可达：
10个独立reachability输入检查邮寄收费/包邮/面交/零运费，以及到期前/恰好到期/到期后/非待确认/无current/only_id不匹配。
本版本将__ESBMC_cover(True)降为恒假断言，因此SAT反例与退出码1在这些单独harness里表示覆盖目标可达。
这些结果标为reachable，不计作项目缺陷。待证明性质未写入assume，也未用覆盖结果冒充性质通过。

结果与反例：
baseline和fixed两项目标均verified；injected两项目标均counterexample，详见runs/revision_20261207。
回放只选可在服务层重现的收费邮寄反例：32891136分运费被保存为0。
到期反例created_at=1923736239121，now=deadline=1923822639121；用ManualClock和真实预约建立对应场景。
私有_expire(None)保留求解输入；另用公共expire_reservation生成的真实ID验证同一边界。
两类反例均在baseline/fixed成立、在injected违反业务规格；9次隔离服务回放保存于counterexample_replay.json。
同一根因多条断言只计1条TP。INJ-01和金额Decimal修复不在本模型范围。
这里只证明给定域、给定投影和性质，不证明GUI、SQLite全系统或任意外部库。

2026-12-08续测：本地结果见runs/revision_20261208，CI结果见test/ci/revision_20261208的同次产物。原位置为历史记录。运行器默认拒绝已有输出目录，重跑请显式传 --output analyze/ESBMC/runs/新的英文标签，回放时传对应 --results 参数。
