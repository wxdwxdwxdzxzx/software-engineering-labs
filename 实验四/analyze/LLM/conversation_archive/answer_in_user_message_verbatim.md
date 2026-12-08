已实际读取附件，并在隔离临时数据库中完成最小复现，形成 **4 项有证据支持的缺陷候选**。它们仍是待复核记录，不直接作为实验最终的 true positive 分类。



**1. 输入范围和架构概括**



收到并成功解压 `实验3_241220020_王旭东.zip`，包含：

- 一套项目源码，`pyproject.toml` 标注版本 **0.4.0**；
- `run.py`、README、30 个 `marketplace` Python 模块；
- 4 页实验报告 PDF，以及 12 份 UML 的 `.puml` 源文件；
- Windows 可执行程序及依赖。

以下统一将包内 `code/` 定义为快照 **S1**，路径相对该目录，行号从 1 开始。未发现独立标注的第二套源码；未执行或反编译 exe，不能确认其与源码一致。



原 ZIP 的 SHA-256：
```plaintext
8b3fbf49c8ecf049b2796a40d41fa0180e888862825639493b5db0a5ca8f0e34
```

主要调用关系是：



`run.py → main → Market → 业务服务 → Store`



常见商品命令经过 `Service.execute`，执行鉴权、超时清理、保存点、版本检查及一致性校验；`Service.change`同步商品、预约、通知和审计。地址、交接变更等还有独立事务入口，不能假定全部经过 `execute`。



复现环境为 Python 3.12.16、SQLite 3.53.1、Pillow 13.0.0。全部测试使用临时数据库，没有使用真实业务数据。界面入口通过源码追踪，未进行 Tk 窗口交互实测。



**2. 缺陷候选**



**F01：首次并发启动可能使数据库版本号退回，后续重启持续失败**

- **位置**：S1，`src/marketplace/db.py`，`Store.__init__` 第 86、89–90 行，`SCHEMA` 第 74 行；关联 `_upgrade_v2` 第 185–202 行。CWE-362。
- **关键代码**：
```
version = conn.execute("PRAGMA user_version").fetchone()[0]
# 省略不相关分支
if version == 0:
    conn.executescript(SCHEMA)
```

`SCHEMA` 末尾无条件执行：
```
PRAGMA user_version=1;
```

- **触发条件及路径**：多个客户端同时首次打开同一个空数据库，经 `Market → Store` 初始化。A、B 都读到版本 0；A 完成迁移至 5，B 随后执行初始脚本，将版本重新写成 1。
- **预期与实际**：应只初始化一次，其他实例使用迁移完成的数据库。实测出现：
```plaintext
OperationalError: duplicate column name: review_reason
version_after=1
restart=OperationalError: duplicate column name: review_reason
```

- **根因**：首次版本读取和初始脚本没有统一串行化。迁移内部虽然再次检查版本，但此时版本标记已被重置，无法识别实际已有的 v5 字段。
- **验证方法**：4 个线程同步构造独立 `Market`，每轮使用新临时库，随后单实例重启。归档运行的 30 轮中，24 轮留下重启仍失败的情况；数量受调度影响，不代表稳定发生概率。
- **修复建议**：统一串行化首次建库和升级，取得锁后重新读取版本，禁止初始化脚本重置已有数据库版本。
- **限制**：尚未在 Windows exe 上复现；没有证据表明业务数据已经丢失。

**F02：升级前的待确认预约，升级后无法由卖家同意**

- **位置**：S1，`src/marketplace/bookings.py`，`Bookings.act_reservation` 第 168–171、207–221 行；关联 `migration5.py` 第 58–60 行、`delivery.py` 第 48–63 行、`db.py` 第 319–324 行。CWE：`null`。
- **关键代码**：
```
if delivery and not delivery["legacy"]:
    return Deliveries(self.store, self.auth, self.clock).booking_action(
        token, reservation_id, version, action, reason=reason, agreed_time=agreed_time
    )
```

legacy 分支最后调用：
```
self.change(conn, user["id"], label, item, new_p, now, current, new_r)
```

- **触发条件及路径**：v4 中存在未到期的“待确认”预约 → 当前 `Market` 升级数据库 → 卖家以最新版本调用 `act_reservation(..., "agree")`。
- **预期与实际**：应进入“商品待交易／预约待交易／交付面交中”，并保留 legacy 的旧完成规则。实测抛出：
```plaintext
RuntimeError: fulfillment/reservation invariant violated
```

事务回滚后仍为“已预约／待确认／待卖家确认”。

- **根因**：迁移为旧预约建立了 `legacy=1`、阶段为“待卖家确认”的交付记录；旧同意路径只更新商品和预约。`sync_terminal`只处理终态，不把阶段推进至“面交中”，因此一致性检查阻止提交。
- **验证方法**：使用项目实际 v1–v4 DDL 构造合成历史夹具，再调用真实 `Market` 升级及 `Bookings` 接口。
- **修复建议**：legacy 同意分支在同一事务中同步交付阶段；回归旧预约的同意、拒绝、超时及卖家完成，同时保留新面交的两步确认。
- **限制**：未取得真实旧库或独立 v4 源码；这是符合包内历史结构的合成夹具复现。

**F03：从未提交审核的草稿，编辑保存后无法删除**

- **位置**：S1，`src/marketplace/products.py`，`edit_product` 第 200–208 行、`delete_draft` 第 215–229 行；关联 `base.py` 第 75–82 行、`migration4.py` 第 68–71 行。CWE：`null`。
- **关键代码**：
```
if item["state"] != P.DRAFT or item["submitted"]:
    raise BusinessError("仅从未提交审核的草稿可以彻底删除")
```

随后执行：
```
conn.execute("DELETE FROM products WHERE id=?", (product_id,))
```

通知表中则存在：
```
product_id INTEGER REFERENCES products(id)
```

- **触发条件及路径**：“创建草稿 → 编辑保存一次 → 使用新版本删除”，全程不提交审核。编辑经 `Service.change → notify` 生成关联通知。
- **预期与实际**：满足草稿且 `submitted=0`，应允许删除。实测收到数据库失败的 `BusinessError`，其底层原因为：
```plaintext
IntegrityError('FOREIGN KEY constraint failed')
```

草稿仍然存在。

- **根因**：通知引用商品，但外键没有删除策略，删除路径也没有解除引用。归属、状态和版本检查通过，仍被关联通知阻止。
- **验证方法**：通过真实 `create_draft → edit_product → delete_draft` 复现，并查询确认失败后记录保留。
- **修复建议**：明确通知保留策略；例如在同一事务内将关联通知的 `product_id` 设为 `NULL`，或迁移为 `ON DELETE SET NULL`，同时保留审计历史。
- **限制**：无额外业务前提。这里的 `BusinessError` 是实现冲突的包装，不能视为本应发生的业务拒绝。

**F04：金额在乘法舍入后才检查精度，接受非整分输入**

- **位置**：S1，`src/marketplace/domain.py`，`cents` 第 95、101–106 行；入口为 `Products.create_draft → fields → cents`。CWE-20。
- **关键代码**：
```
scaled = amount * 100
if scaled != scaled.to_integral_value():
    raise BusinessError("金额最多保留两位小数")
result = int(scaled)
```

- **触发输入**：
```plaintext
12.34000000000000000000000000001
```

界面价格字段接收普通字符串，此输入不需要绕过参数类型约定。

- **预期与实际**：该数不是 `0.01` 的整数倍，应拒绝。实测创建成功，保存为 `price_cents=1234`。
- **根因**：`Decimal` 构造保留原值，但默认 28 位有效数字上下文先在乘以 100 时舍入；随后检查的已经是整数 1234。长度、范围和数量级检查无法排除此输入，数据库也只看到合法整数。
- **验证方法**：调用真实 `create_draft`，记录输入与实际保存金额；期望值依据十进制位判断，没有调用被测函数生成。
- **修复建议**：在原始精确表示上检查超出分位的非零位，或使用足够精度的局部上下文并捕获 `Inexact`。验证长尾非零小数被拒绝、`12.3400` 可接受。
- **限制**：本次使用默认 Decimal 上下文；未据此推断存在大额金额损失。

上述脚本已实际执行，命令为：
```
python review_work/run_all.py analysis_input/实验3_241220020_王旭东/code
```

运行器及四个子进程均退出 0，标准错误为空。候选复现脚本会捕获异常以继续记录，因此**退出 0 不表示被测功能正确**。完整命令、输出、异常和退出状态均已归档。



**3. 已排除的疑点**

- **动态 SQL 注入**：搜索排序来自 `SEARCH_ORDERS` 白名单，比较符来自固定集合，用户值单独绑定。没有因 f-string 就认定注入。
- **拒绝请求后仍保留超时清理**：`Service.execute`在保存点前处理到期预约，符合题目约定。实际验证了恰满 24 小时后同意被拒绝，同时原预约合法超时取消。
- **新面交单方完成、提前评价、无关用户读取联系方式**：实际抽查均被拒绝；新面交经卖家发起、买家确认后可以评价。此结果仅覆盖所测路径。

这些不是其他工具的误报清单，也不能证明全部路径均无问题。



**4. 待确认事项**

- **普通下架后的违规结案是否应留下持续禁售限制**：已跑通“举报 → 主动下架 → 核实违规 → 普通重上架并审核通过”。但 UML 举报处理图只写“保留停售状态”，未明确以后是否必须走违规恢复流程。因此确认了行为，尚不能认定偏离明确规格。
- **交接变更是否共用商品版本**：`Handoff.propose/decide`不接收或递增商品版本，与 UML 的统一版本要求存在差异；它们已有事务、参与者、阶段及变更状态检查。目前未证明会造成状态损坏，需补充版本契约和过期页面验证。
- 尚未验证真实历史库、Windows exe、完整 GUI 回归及全部图片和并发边界。

**5. 简明结构化记录**



完整 JSON 包含要求的全部字段；报告保留关键代码、准确行号、前提及修复验证建议：

- review_evidence.zip：复现脚本、原始运行记录、源码哈希及执行说明。

未生成 `true_positive.json`、`false_positive.json` 或工具比较统计。



