from pathlib import Path
import json
from docx import Document
from docx.shared import Mm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
root=Path(__file__).resolve().parent
out=root/'report_output';out.mkdir(exist_ok=True)
d=Document();sec=d.sections[0]
sec.page_width=Mm(210);sec.page_height=Mm(297)
sec.top_margin=Mm(21);sec.bottom_margin=Mm(21);sec.left_margin=Mm(22);sec.right_margin=Mm(22)
for name,size in [('Normal',11.5),('Title',17),('Heading 1',14),('Heading 2',12)]:
 s=d.styles[name];s.font.name='Times New Roman';s.font.size=Pt(size);s.font.color.rgb=RGBColor(0,0,0)
 s.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'宋体' if name=='Normal' else '黑体')
 s.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.LEFT
 s.paragraph_format.space_after=Pt(6);s.paragraph_format.line_spacing=1.18
 s.paragraph_format.widow_control=True
code=d.styles.add_style('Code',1);code.font.name='Consolas';code.font.size=Pt(9.5)
code.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'宋体')
code.paragraph_format.line_spacing=1;code.paragraph_format.space_after=Pt(0)
for x in d.styles['Title'].element.xpath('./w:pPr/w:pBdr'):x.getparent().remove(x)
f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');sec.footer.paragraphs[0]._p.append(f)
sec.footer.paragraphs[0].alignment=WD_ALIGN_PARAGRAPH.CENTER
def p(s):return d.add_paragraph(s)
def h(s,l=1):d.add_heading(s,l)
def figure(name,caption):
 path=root/'test/ci'/name
 if path.exists():
  x=p('');x.paragraph_format.keep_with_next=True;x.add_run().add_picture(str(path),width=Mm(155))
  p(caption)
d.add_paragraph('实验四  软件分析、测试与修复','Title')
p('拾光二手交易系统　王旭东　241220020')
h('一、实验对象与安排')
p('本实验在实验三的桌面二手交易系统上进行分析、测试与修复。界面接收输入，服务层判断权限与业务状态，Store 负责事务。普通用户可以同时买卖商品，商品、预约和交付阶段分别记录。系统采用 Python 3.12、Tkinter、SQLite 和 Pillow，不接入在线支付或实时物流。')
p('材料保留原始版 baseline、主动植入版 injected 和修复版 project。原始金额精度缺陷标为 BASE-01，三个植入缺陷分别涉及异常链、包邮条件和到期等号。本轮模型分析又补充了启动、迁移和草稿生命周期问题，新增回归与原有证据分开保存。')
h('二、软件分析')
h('2.1.1 静态分析',2)
p('Bandit 对三个版本分别输出17条 B608 告警。从中选取三个不同来源复核：auth.py 的列名只在 username 和 phone 中选择，身份值通过参数绑定；queries.py 的排序字段来自白名单，搜索值另行绑定；reviews.py 的条件片段来自固定分支，用户编号作为参数传入。这三处具有动态 SQL 形态，但输入没有进入查询结构，均判为 FP。')
p('补充使用 Pylint 检出植入版 E0602：异常链引用了未定义的 error。另两条选定报告分别为 E1101 和 E0203。前者未识别 Desktop → FeatureViews → DeliveryViews 的组合关系，root 实际由 Desktop 初始化；后者怀疑 poll_token 定义顺序，但读取路径要求 poll_future 已建立，而创建 future 前已先保存 token，属于不同原因的误报。')
h('2.1.2 大模型分析',2)
p('本次接入用户提供的 GPT-6.1 原始回答及复现材料。模型分析的是实验三原始源码 S1，对应 baseline 和 snapshot_A；模型名称依据用户说明记录，原始回答 code_review.md 原样保存。模型沿权限、状态和事务调用链提出四项报告，并排除了动态SQL、合法到期清理和新面交完成规则等疑点。')
p('F01 指出首次并发建库可能让迟到的初始脚本把版本写回1，导致重复添加 review_reason 字段并使重启失败。F02 指出旧待确认预约迁移后，同意操作只更新商品与预约，交付阶段仍停在待卖家确认；一致性断言因此拒绝提交。F03 指出编辑草稿生成的通知引用商品，使合法删除触发外键错误。F04 指出长小数在整分校验前先被舍入，与已有 BASE-01 是同一根因。')
p('复核使用临时数据库、真实服务接口及项目实际v1～v4迁移代码构造的合成历史记录。原始版四项均有触发证据，归为4 TP、0 FP；修复状态另行记录。原始探针在 Windows 下还出现清理目录时文件被占用的错误，该退出状态与其已输出的业务结果分别保存；新增pytest回归再检查修复后的行为。')
p('本次原始回答未分析 snapshot_B，因此三个植入缺陷的模型检测状态为“未评估”。违规下架后的恢复规则和 Handoff 版本约定保留为需求待确认，未计入 TP/FP。原始回答已经接入，不再把整个大模型分析环节写成待补。')
h('2.1.3 形式化验证与工具配合',2)
p('局部形式化验证选取两个已有业务条件。目标A从 delivery.prepare_order 的AST提取实际运费表达式，规格为邮寄且非包邮保存约定运费，其余为0。目标B从 Service._expire 提取预约存在性、状态、deadline、now及only_id条件，规格为待确认预约在截止前不到期、截止时及之后到期。实现中的 not 和比较等号均来自相应快照。')
p('ESBMC 实际检查三个版本：原始版和修复版的两个目标通过，植入版均得到反例。邮寄非包邮、运费32,891,136分时，植入版保存0；now恰好等于deadline时，植入预约仍未取消。共9次真实服务回放验证了这两类反例。输入域、64位整数范围、10个可达性模型、源码哈希和完整日志集中保存在 analyze/ESBMC。')
p('已确认抽样的误报占比按 FP/(TP+FP) 计算：Bandit为3/3，GPT-6.1为0/4，ESBMC为0/2，Pylint为2/3。它们检查范围不同。Bandit提示需要跟踪的SQL结构，模型发现跨模块操作问题，ESBMC检查预先选定的运费和到期性质，原服务回放把逻辑反例接到实际业务。')
h('三、软件测试')
h('3.1 金额单元与覆盖率',2)
p('我将 cents 作为最小模块，因为价格和运费都会经过这个入口。37条用例检查合法上下界、零值规则、空白和科学计数形式、非法类型、NaN及Infinity、长度边界和长尾小数，同时检查低精度上下文。Decimal精确保留输入，不代表后续乘法不会舍入；普通上下界输入没有覆盖这种运算环境差异。')
p('单独运行金额用例后，函数语句覆盖23/24=95.83%，分支覆盖11/12=91.67%，综合覆盖34/36=94.44%。domain.py整个模块语句覆盖63/97=64.95%，与函数覆盖分母不同。实际返回值、异常类型、测试ID和上下文精度由测试执行记录。')
h('3.2 集成与新增回归',2)
p('I01 通过 Products、Addresses、Bookings、Deliveries、Queries、Messaging、Reviews 七模块完成邮寄交易，从发布审核、预约、卖家同意到发货收货与评价，核对价格、运费、三类状态、消息及地址快照。其他原有场景检查幂等、权限、旧版本、超时清理、回滚、竞争预约和在途协商。')
p('新增15条回归覆盖四线程与四独立进程冷启动、现有库重开、迁移失败恢复、旧预约同意/拒绝/超时/完成、三类草稿删除、非法删除和两个地区长度。它们涉及服务与数据库，计入集成测试。修复版共61条通过，其中37条单元和24条集成。')
p('原始版与植入版仅排除两个依赖调度的冷启动用例，其余59条分别得到50通过/9失败、35通过/24失败。启动竞态另用保存的探针记录，不把偶然没有竞争失败解释为正确。逐项验证器核对完整失败名称集合，并拒绝收集错误、skip、xfail和额外失败。')
h('3.3 模糊测试与持续集成',2)
p('Atheris 使用 Latin-1 将字节输入传给真实 cents；接受时，整数分值须与原始Decimal输入精确相等。历史33字节输入及其30字节最小样本触发金额规格 AssertionError，植入版空输入触发未捕获 NameError。8次保存输入回放中，修复版正常业务拒绝，原始与植入版表现与各自故障一致。新增运行使用未占用目录，日志核对实际执行次数。')
ci=root/'test/ci/current_run.json'
if ci.exists():
 run=json.loads(ci.read_text(encoding='utf8'))
 p('本轮推送运行的测试、形式化与Atheris任务状态见同次CI证据。各任务的原始产物分别保存；测试任务内的摘要对形式化结果明确标为检入的本地参考，不将其当作并行任务的最新汇总。')
 figure('current_summary.jpg','图1  本轮工作流总览')
 figure('current_steps.jpg','图2  同次运行的测试任务步骤')
else:p('本轮CI配置已更新，远程运行及截图状态见外部修改记录；此前运行的截图按历史证据保存。')
p('工作流部署在多实验仓库根目录 .github/workflows/ci.yml，各任务工作目录为“实验四”。完整配置见附录A。')
h('四、缺陷修复')
p('BASE-01/F04：长分数分在乘100后才检查，默认精度已把非零尾数舍去。修复以输入有效数字数量设置足够大的局部上下文，保留调用方环境；长非法尾数拒绝，合法尾零继续接受。')
p('INJ-01～03：分别恢复异常链绑定名exc、邮寄且非包邮的运费条件和包含等号的到期判断。三个根因分别由U20、I05、I06复核。到期清理仍在业务保存点之前，当前请求失败只回滚自身业务步骤。')
p('F01：业务事务的 BEGIN IMMEDIATE 没有覆盖初次版本读取和建库脚本。修复使用同数据库路径的跨进程锁文件，取得锁后才重新读取版本，并保护建表及所有迁移。锁覆盖各迁移内部的提交边界，进程退出由操作系统释放，稳定锁文件保留。迁移失败回滚当前步骤，重启从已提交版本继续；没有直接抬高损坏数据库的版本号。备份连接显式关闭，避免Windows文件句柄阻止清理。')
p('F02：一致性断言正确挡住了不完整状态，但合法同意仍无法完成。修复在旧预约同意的同一事务内将交付阶段推进至“面交中”，保留断言。合成历史夹具验证旧同意、拒绝、超时及卖家完成；原有新面交继续由卖家发起、买家确认。')
p('F03：编辑产生的通知参与了草稿生命周期。删除合法草稿时先在同一事务中将通知product_id置空，保留通知内容和审计历史，再删除商品与图片。新建即删除、编辑后删除和含图片删除通过，已提交商品和他人删除仍拒绝，外键检查无悬空引用。')
p('地区长度问题来自本轮补充审查，不归于GPT-6.1四条报告。地点允许城市、区县各40字，合并区域最多85字，商品编辑原先只接受40字。修复把商品组合区域上限统一为85字，45字与81字区域均可创建后再改标题，86字拒绝；界面文本输入沿用服务校验，未截断已有内容。')
h('五、实验体会与模型使用')
p('原有37条金额测试回答输入转换是否正确，七模块邮寄交易回答常用交易链能否继续执行。新问题发生在首次启动、历史升级和先编辑再删除的操作顺序，说明测试设计还需要覆盖数据和对象的整个生命周期。数据库约束能防止错误写入，也可能揭示合法操作缺少同步步骤，修复时应补齐流程。')
p('本轮用代码助手协助复核候选、补充回归、实现修复和整理报告。GPT-6.1提供的跨模块线索经实际服务调用核查后纳入分析；模型原始输出与本轮复测分开保存。植入版评估需要补充真实回答，输入材料已单独准备，后续据实际发现更新比较。')
h('附录A  完整CI配置')
p('以下配置与仓库根目录部署副本一致。精确工具版本、命令及日志定位见复现说明。')
yaml=(root/'.github/workflows/ci.yml').read_text(encoding='utf8')
for line in yaml.splitlines():d.add_paragraph(line,'Code')
d.save(out/'实验报告_草稿.docx')
(out/'yaml_expected.txt').write_text(yaml,encoding='utf8')
print(out/'实验报告_草稿.docx')
