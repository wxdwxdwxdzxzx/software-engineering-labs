# 拾光二手交易系统：实验四大语言模型审查记录

## 1. 输入范围和架构概括

附件已实际读取并解压：`实验3_241220020_王旭东.zip`，21,653,167字节，1068个ZIP条目。
SHA-256：`8b3fbf49c8ecf049b2796a40d41fa0180e888862825639493b5db0a5ca8f0e34`。

本报告将附件中的 `实验3_241220020_王旭东/code/` 定义为快照 **S1**；`pyproject.toml` 标注项目版本0.4.0，当前迁移目标为SQLite schema v5。这两种版本号含义不同。以下路径都相对S1的code目录，行号从1开始。

已阅读30个marketplace Python模块中的业务、公共校验和迁移实现，以及相关界面入口、run.py、pyproject.toml、README；实验报告PDF已用pdftotext成功提取并阅读4页正文；12份UML使用包内对应.puml源码核对。未逐像素核对报告截图或UML PNG。Windows exe及依赖在ZIP中，但未执行或反编译，不能确认它与S1字节对应。没有发现独立标注的第二套项目源码。报告自述Git提交号不作为已核验的源码身份；没有访问远程仓库。

主要调用关系：`run.py → marketplace.__main__.main → Market → 各Service → Store`。`Market`装配Auth、Products、Bookings、Deliveries、Queries、Accounts等服务；常见商品命令经`Service.execute`完成鉴权、账号限制、超时处理、保存点、版本检查和一致性校验。`Store.transaction`使用BEGIN IMMEDIATE；状态变化经`Service.change`写商品/预约、通知及审计；部分唯一索引保障同商品最多一条有效预约。地址、消息、交接变更等也有自己的事务入口，不能假定全部经过execute。

运行环境：Linux，Python 3.12.16、SQLite 3.53.1、Pillow 13.0.0。复现调用真实项目服务，使用TemporaryDirectory中的新建数据库，没有读取或修改真实业务数据库。legacy测试只用项目实际DDL生成合成v4夹具；未提供真实v4数据库或独立v4源码。未进行Tk窗口交互实测，因此界面可达性由按钮及回调源码确认。

## 2. 缺陷候选（4项，不按数量凑满5项）

### F01：并发首次启动可使数据库版本号退回，后续重启持续失败

- **位置与影响**：S1，`src/marketplace/db.py`，`Store.__init__`第86、89–90行；`SCHEMA`第74行；`_upgrade_v2`第185–202行。影响同一空库的并发首次启动，实测不仅有竞争实例启动失败，还会留下版本标记与实际结构不匹配的数据库。CWE-362。
- **关键代码**：

```python
# db.py:86、89–90（中间省略不相关分支）
version = conn.execute("PRAGMA user_version").fetchone()[0]
if version == 0:
    conn.executescript(SCHEMA)
# SCHEMA的末尾，db.py:74
PRAGMA user_version=1;
```

- **触发条件及入口**：`main`第37行调用`Market(database)`，进而创建Store；多个实例指向同一个尚未初始化的路径。A、B均读到版本0；A先迁移到5，B随后执行首次SCHEMA，把版本重写为1，再尝试添加已有字段。
- **预期与实际**：应串行完成一次初始化并让后续实例使用v5。实测出现`OperationalError: duplicate column name: review_reason`；失败样例的`user_version=1`，随后单独`Market(path)`仍抛相同异常。仅`database is locked`且重启成功的样例不作为“版本退回”的证据。
- **为什么未阻止**：迁移内部虽再次读版本，但首次SCHEMA已经把真实v5结构错误标成v1；CREATE TABLE IF NOT EXISTS不验证已有字段，且不阻止尾部PRAGMA回写。单项迁移的写锁不覆盖首次版本读取和SCHEMA。
- **验证方法**：`probe_startup_state.py`以4线程同步调用真实Market，各自拥有独立连接；每轮新建空库，并检查单实例重启。归档的最终30轮运行中25轮至少一个启动异常，其中24轮后续重启失败；这是本环境的调度结果，不是稳定复现概率或工具比较统计。源码支持的最小竞争条件是两个实例，但本次实际测试使用4个。
- **修复建议**：将建库、版本判断及迁移统一串行化，锁内重新读取版本，确保首次脚本不能重置已有数据库版本。回归并发空库启动、正常既有库启动及竞争失败后重启。
- **未确认前提**：未在Windows exe上复现，未主张所有并发调度都会失败；未声称业务表数据已丢失。

### F02：legacy待确认预约升级后不能同意

- **位置与影响**：S1，`src/marketplace/bookings.py`，`Bookings.act_reservation`第168–171、207–221行；关联`migration5.py`第58–60行、`delivery.py`第48–63行、`db.py`第319–324行。影响升级前尚未超时的待确认预约；CWE为null。
- **关键代码**：

```python
# migration5.py:58–60中的迁移查询
SELECT id,'面交',CASE state WHEN '待确认' THEN '待卖家确认'
WHEN '待交易' THEN '面交中' ELSE state END,1,snapshot_price_cents FROM reservations
# bookings.py:168–171：只有非legacy走新履约路径
if delivery and not delivery["legacy"]:
    return Deliveries(...).booking_action(...)
# bookings.py:221：旧分支只调用通用状态变更
self.change(conn, user["id"], label, item, new_p, now, current, new_r)
```

代码片段的`...`仅表示省略参数，完整代码以附件为准。

- **触发条件与入口**：v4存在商品已预约、预约待确认且未到期的记录→启动当前Market完成迁移→卖家登录→通过“同意预约”或`act_reservation(token,rid,latest_version,"agree")`处理。迁移将其标记legacy=1、phase=待卖家确认。
- **预期与实际**：应进入商品待交易、预约待交易、交付面交中，同时保留legacy旧完成规则。实测抛出`RuntimeError: fulfillment/reservation invariant violated`，回滚后仍为已预约/待确认/待卖家确认。
- **根因及现有检查**：旧分支只设置商品/预约与agreed_time；`change → sync_terminal`只在预约进入终态时改交付阶段，TRADING不是终态。因此`assert_consistent`发现“待交易预约+待卖家确认阶段”并阻止提交。一致性保护避免了脏状态，但没有完成合法转换；该RuntimeError不是正常业务拒绝。
- **验证方法**：`probe_legacy.py`用项目SCHEMA与真实v2/v3/v4迁移函数建立合成v4库，通过SQL只装配历史记录，再调用真实Market升级及Bookings接口。不是把不同版本源码混用，也未假称取得旧版本应用。
- **修复建议**：legacy同意分支在同一事务内同步交付phase=面交中。验证旧待确认同意/拒绝/超时和旧待交易由卖家完成；新面交继续验证卖家发起、买家确认两步。
- **未确认前提**：真实旧库的发生率未知；合成夹具符合包内v4结构及状态约束。

### F03：从未提交的草稿编辑后无法删除

- **位置与影响**：S1，`src/marketplace/products.py`，`edit_product`第200–208行、`delete_draft`第215–229行；关联`base.py`第75–82行、`migration4.py`第68–71行。普通用户可通过正常界面触发；CWE为null。
- **关键代码**：

```python
# products.py:217–218
if item["state"] != P.DRAFT or item["submitted"]:
    raise BusinessError("仅从未提交审核的草稿可以彻底删除")
# products.py:229
conn.execute("DELETE FROM products WHERE id=?", (product_id,))
# migration4.py:70，business_notices结构的一部分
"product_id INTEGER REFERENCES products(id),created_at INTEGER NOT NULL,read_at INTEGER,"
```

- **触发条件与入口**：“我的商品”创建草稿→编辑保存一次→使用最新版本“删除草稿”。调用链为`ProductEditor.save → edit_product → Service.change → notify`，随后`delete_draft`；对应界面在`ui.py`第257–278、807–826行。
- **预期与实际**：从未submit且submitted=0，应允许删除。实测返回`BusinessError: 数据库操作失败，本次修改未保存，请稍后重试`，其cause为`IntegrityError('FOREIGN KEY constraint failed')`，草稿仍存在。
- **根因及现有检查**：编辑保存生成引用商品的business_notices；外键未配置ON DELETE策略，删除路径也未解绑。数据库确实正确阻止悬空外键，但应用的合法删除功能因此不可用。草稿状态/归属/版本检查都已通过，protect_product_delete触发器允许删除不能覆盖外键限制。这里BusinessError包装的是实现冲突，不是业务上应该拒绝。
- **验证方法**：`probe.py`通过真实create_draft、edit_product、delete_draft复现；查询确认失败后草稿保留。
- **修复建议**：先明确通知是否保留；若保留，在删除合法草稿的同一事务里将通知product_id设NULL，或迁移外键为ON DELETE SET NULL。保留审计记录，验证已提交商品仍不可删除。
- **未确认前提**：无额外业务前提；界面显示效果未实测。没有把回滚成功误称数据损坏。

### F04：金额校验在乘法舍入后进行，接受非整分输入

- **位置与影响**：S1，`src/marketplace/domain.py`，`cents`第95、101–106行；调用方`products.py`第25–30、62行。用户输入不符合“最多两位小数、禁止静默舍入”的规则却可保存；CWE-20。未据此声称出现大额损失。
- **关键代码**：

```python
# domain.py:103–106
scaled = amount * 100
if scaled != scaled.to_integral_value():
    raise BusinessError("金额最多保留两位小数")
result = int(scaled)
```

- **触发条件与入口**：商品价格输入字符串`12.34000000000000000000000000001`，调用`Products.create_draft`。界面价格字段为普通文本，保存回调把字符串传入服务；无需传错参数类型。
- **预期与实际**：该值不是0.01的整数倍，应拒绝并且不新增商品。实测新增成功且price_cents=1234。
- **根因及现有检查**：Decimal构造保留原值，但默认28位有效数字上下文在`amount*100`时先舍入，整分判断看到的已是1234。128字符长度与金额范围检查均放行；adjusted()检查数量级，不能识别此类非零小数尾数；数据库只看到合法整数1234。
- **验证方法**：`probe.py`调用真实Products接口输出原输入及落库金额。此输入是否整分可按十进制位直接判断，不使用被测cents生成期望值。
- **修复建议**：在原始Decimal精确表示上检查超出分位的非零位，或使用足够精度的局部上下文并捕获Inexact，再转整数。验证长尾非零小数拒绝、12.3400允许，以及NaN、Infinity、范围边界。
- **未确认前提**：本次使用Python默认Decimal上下文；原项目未见修改该上下文。

### 运行命令、输出与退出状态

在已解压的源码所在目录外执行，参数是含src的code目录：

```bash
python review_work/run_all.py analysis_input/实验3_241220020_王旭东/code
```

该命令已实际执行，退出0。运行器依次运行`probe.py`、`probe_legacy.py`、`probe_startup_state.py`、`verify_guards.py`；四个子进程均退出0、stderr为空。前三个脚本会捕获候选异常后继续记录，**退出0不表示被测功能正确**；第四个脚本用独立业务断言检查已有防护。

关键实测输出摘录：

```text
F01: OperationalError: duplicate column name: review_reason
     version_after=1; restart=OperationalError: duplicate column name: review_reason
F02: RuntimeError: fulfillment/reservation invariant violated
     after_upgrade_version=5; product_state=已预约; reservation_state=待确认;
     delivery={mode:面交,phase:待卖家确认,legacy:1}
F03: IntegrityError('FOREIGN KEY constraint failed'); still_present=true
F04: input=12.34000000000000000000000000001; stored_cents=1234
```

这些是实际日志的字段摘录，不是伪造的完整终端原文。完整stdout、stderr、执行参数和退出状态在`run_log.json`；每个文件的SHA-256在`source_manifest.json`。所有复现脚本、日志和说明打包于`review_evidence.zip`。

## 3. 已排除的疑点

1. **动态SQL不等于注入**：`queries.py`第21–25、164–166行的排序来自SEARCH_ORDERS白名单；第187–200行价格比较符来自固定二元表，用户值单独绑定。未据f-string认定SQL注入。此项为源码检查，未做全量注入测试。
2. **拒绝当前请求后仍发生超时取消**：`base.py`第137–153行在保存点前执行合法到期清理，符合本题约定。实际在预约恰满24小时后尝试同意，当前请求被拒绝，但商品已发布、原预约超时取消。不是事务回滚缺陷。
3. **新面交可被卖家直接完成、未完成即可评价、任意用户读取联系方式**：新预约经`Bookings.act_reservation`转到`Deliveries.booking_action`，complete分支明确拒绝；`Reviews.submit`检查已完成与参与者；`Bookings.handoff`限制当前待交易双方。`verify_guards.py`实际验证这些拒绝，以及新面交两步完成后可评价。该结果仅覆盖所列路径，不能推广为全部权限安全。

这些排除例子不是其他工具的误报清单，也不表示系统其余路径均无问题。

## 4. 待确认事项

- **已主动下架商品的违规结案能否仍走普通重上架？** 已实测：商品发布→举报待处理→卖家主动下架→管理员核实违规，得到已下架、listing_blocked=0；随后relist与普通审核通过可恢复公开。位置为`reports.py`第10–11、116–139行及`products.py`第298–309行。UML举报处理图第29–30行明确“保留停售状态”，却未规定今后是否必须经违规恢复流程；商品状态图也未画该分支。因此这里只确认行为，不能直接断言偏离明确规格。需课程业务约定决定核实禁售是否必须留持久标记/进入违规恢复流程，再生成期望断言。
- **交接变更是否应共用商品版本？** `handoff.py`的propose/decide接口不收version，也不递增商品version；UML交易状态图第37行及面交履约状态图第34行的文字要求更强。它们已有事务、当前参与者、阶段、变更ID和待确认检查，不能仅因没收version就声称越权或状态损坏。需确认是否把所有交接约定变更纳入商品乐观版本控制，并补过期页面场景验证。
- **覆盖边界**：真实历史库、Windows exe与S1的对应关系及Windows并发复现尚未验证；未执行完整GUI回归、图片格式边界集或所有并发交错。没有发现问题不构成不存在问题的证明。

## 5. 简明结构化记录

以下与独立文件`review_records.json`内容一致。Line列出主文件的关键行，其他证据位置在正文和reason中；At保存关键语句或现场说明。CWE为null表示未作可靠归类。

```json
[
  {
    "id": "F01",
    "snapshot": "S1: ZIP内code/，项目版本0.4.0",
    "File": "src/marketplace/db.py",
    "function": "Store.__init__ / Store._upgrade_v2",
    "Line": [
      74,
      86,
      89,
      90,
      185,
      202
    ],
    "At": "SCHEMA: PRAGMA user_version=1; __init__: if version == 0: conn.executescript(SCHEMA)",
    "name": "首次并发初始化可将已升级数据库的版本号退回，导致后续启动失败",
    "CWE": "CWE-362",
    "trigger": "同一空数据库同时构造多个Market；两个实例在首次建表前均读到user_version=0，较晚实例在其他实例完成迁移后执行SCHEMA。",
    "expected": "初始化串行化；所有实例最终使用完整v5结构，版本标记保持5，后续重启成功。",
    "observed_or_inferred": "实测出现duplicate column name: review_reason；失败后user_version=1，随后单实例Market(path)仍报相同异常。",
    "reason": "版本读取与执行初始SCHEMA不在同一互斥初始化事务；SCHEMA无条件写user_version=1。升级函数内部重查版本无法辨别已存在的v5结构被错误标记为v1。",
    "validation_status": "已复现：4线程独立Market和连接、临时空库；竞态依赖调度；见probe_startup_state.py及run_log.json。",
    "fix_suggestion": "串行化整个首次建库/迁移流程，锁内重读版本；已有结构不得被初始化脚本重置版本。验证并发冷启动和失败后重启。"
  },
  {
    "id": "F02",
    "snapshot": "S1: ZIP内code/，项目版本0.4.0",
    "File": "src/marketplace/bookings.py",
    "function": "Bookings.act_reservation 的legacy agree分支",
    "Line": [
      168,
      207,
      221
    ],
    "At": "if delivery and not delivery[\"legacy\"]: ...; legacy agree最终只调用self.change(...)，未把delivery_orders.phase改成面交中。",
    "name": "升级前待确认预约在升级后无法同意",
    "CWE": null,
    "trigger": "v4数据库有未到期的待确认预约；经当前Market升级至v5后，由卖家以最新商品版本调用act_reservation(...,\"agree\")。",
    "expected": "保留旧面交规则；同意后商品/预约进入待交易、交付阶段进入面交中。",
    "observed_or_inferred": "在合成v4夹具上实测抛出RuntimeError: fulfillment/reservation invariant violated；事务回滚后仍为已预约/待确认/待卖家确认。",
    "reason": "migration5.py:58-60建立legacy=1关联且phase=待卖家确认；旧业务路径只改商品/预约。base.change调用的sync_terminal只处理终态，db.assert_consistent:319-324因阶段不符中止。",
    "validation_status": "已复现：按项目真实v1-v4迁移DDL构造历史数据夹具，再调用Market和真实Bookings接口；未取得真实旧库或独立v4源码。",
    "fix_suggestion": "在legacy同意分支的同一事务内同步phase=面交中；保留legacy卖家完成例外。验证旧待确认同意、拒绝、超时及旧待交易完成。"
  },
  {
    "id": "F03",
    "snapshot": "S1: ZIP内code/，项目版本0.4.0",
    "File": "src/marketplace/products.py",
    "function": "Products.edit_product / Products.delete_draft",
    "Line": [
      200,
      215,
      217,
      229
    ],
    "At": "DELETE FROM products WHERE id=?；编辑草稿经Service.change写入仍引用products.id的business_notices。",
    "name": "从未提交的草稿编辑后无法删除",
    "CWE": null,
    "trigger": "正常卖家create_draft→edit_product保存一次→使用新版本delete_draft；从未submit。",
    "expected": "符合草稿且submitted=0条件，可删除商品及图片，并按既定策略保留或解绑通知/日志。",
    "observed_or_inferred": "实测收到BusinessError: 数据库操作失败，本次修改未保存，请稍后重试；其cause为IntegrityError(FOREIGN KEY constraint failed)，草稿仍存在。",
    "reason": "base.py:75-82每次编辑生成通知；migration4.py:68-71的business_notices.product_id外键没有ON DELETE策略；删除路径没有解绑，草稿删除触发器的允许条件不能覆盖外键限制。",
    "validation_status": "已复现：真实Products接口、临时新库；见probe.py。BusinessError是数据库约束冲突被包装后的结果，不是按业务规则应拒绝删除。",
    "fix_suggestion": "明确通知历史保留策略；删除合法草稿前同事务将关联通知product_id设NULL，或迁移为ON DELETE SET NULL。保留审计日志。验证编辑、改图后删除及已提交商品仍不可删除。"
  },
  {
    "id": "F04",
    "snapshot": "S1: ZIP内code/，项目版本0.4.0",
    "File": "src/marketplace/domain.py",
    "function": "cents",
    "Line": [
      95,
      101,
      103,
      104,
      106
    ],
    "At": "scaled = amount * 100; if scaled != scaled.to_integral_value(): ...",
    "name": "金额在乘法舍入后才校验精度，接受非整分输入",
    "CWE": "CWE-20",
    "trigger": "通过create_draft的price提交字符串12.34000000000000000000000000001（小于128字符）。",
    "expected": "该值不是0.01元的整数倍，应以BusinessError拒绝，不保存商品。",
    "observed_or_inferred": "实测create_draft成功，price_cents=1234。",
    "reason": "Decimal构造精确保留输入，但默认28位有效数字上下文先在amount*100中舍入；后续整分判断只检查已经舍入的值。adjusted()检查数量级，不能识别一般金额的超长小数尾数。",
    "validation_status": "已复现：真实Products.create_draft→Products.fields→domain.cents；Python 3.12.16，默认Decimal上下文；见probe.py。",
    "fix_suggestion": "在精确输入上检查非零的小数位是否超出分位，或用足够精度的局部Decimal上下文且捕获Inexact，再转整数。验证长尾非零小数被拒绝、12.3400允许、NaN及超限金额被拒绝。"
  }
]
```

本输出是待复核审查记录。未生成true_positive.json、false_positive.json或工具比较统计；候选的最终实验归类应结合独立复现与统一判定规则。
