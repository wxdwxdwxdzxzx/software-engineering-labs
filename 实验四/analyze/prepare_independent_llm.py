"""Generate neutral source-only inputs for a separate, still pending model exchange."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"analyze/LLM"
PROMPT="""请独立审查附件中的拾光二手交易系统源码，只依据本次提供的快照和业务约定分析。
每次仅分析一个快照，不推测另一个版本的实验安排，也不假定一定存在缺陷。
项目使用 Python/Tkinter/SQLite/Pillow，服务层处理商品、预约、交付、地址和评价。
业务约定：商品价格、运费以整数分保存；金额须有限、符合范围和分的精度，价格为0.01至999999.99元，运费可为0；兼容原程序允许的合法文本形式。
预约等待卖家确认满24小时应超时取消；业务失败不能撤销已合法完成的到期清理。商品、预约、交付状态应一致。
邮寄按商品约定收取运费，包邮和面交的运费为0；订单保存约定价格、运费和地址。不同用户只能访问其有权限的私密资料。旧面交兼容路径须结合实际调用判断。
输入文本给出文件路径、原文件SHA-256和原始行号；另附同一份源码文件，未混入其他工具结论。
请沿实际调用链核查，最多选择5项最值得复核的候选。每项注明快照、文件路径、行号、代码片段、触发条件、预期/实际行为、可执行复现方法和你的不确定性。
不要将个人风格建议当成业务缺陷，不要声称已经执行未实际执行的测试。对暂不能确认的条目说明所缺证据。
最后概述本次审查范围与限制，并说明哪些结论需要运行程序复核。
"""
FILL="""继续完成实验四的大模型交流回填。我将提供此前阶段ZIP、所用模型名称与版本、交互日期/方式、发送的具体快照、完整提问和完整真实回答。
先核对输入快照和SHA-256，保留原始完整对话；缺少必要信息时标为待确认。
逐项核查模型报告的路径、原始行号和源码版本，在隔离数据库/明确快照上执行可复现用例；不得照抄模型自己的TP/FP或效果评价。
最多选5条，给出实际行为、规格、复现日志、真实TP/FP/待确认。没有发现也如实记录，不补造报告。
agent自审归档不计入本次交流。未确认项不计TP/FP分母；误报占比为已确认FP/(TP+FP)，分母为0时显示—。
同步更新analyze/LLM原始对话、status.json、true_positive.json、false_positive.json、evaluation.json、detection_matrix.json和再生摘要。
回填报告2.1.2四处：模型与交互方式；主要提问及真实回答摘要；选定发现的逐项复核；交流后的判断与体会。再更新比较表和第五节交流心得。
保留此前真实静态/形式化/测试结果，若新证据需要代码修复，重跑相关测试、覆盖率、逐项修复验证和CI并更新同一run截图。
沿用A4黑白、标题靠左、全框线表格，生成可编辑DOCX和同版PDF；渲染检查每页，校对PDF代码ASCII连字符。只有实际交流已完成并复核完毕，才取消待补标记。
最终进行干净解压复验、JSON一致性和ZIP校验，不代交课程平台。
"""


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"input").mkdir(exist_ok=True)
    manifest={}
    # No planted IDs, expected answers, patches or tool reports are included.
    for neutral,snapshot in [("snapshot_A","baseline"),("snapshot_B","injected")]:
        src=ROOT/"analyze/fixtures"/snapshot/"src/marketplace"
        directory=OUT/"input"/neutral
        directory.mkdir(exist_ok=True)
        chunks=[]
        hashes={}
        for p in sorted(src.glob("*.py")):
            raw=p.read_bytes()
            text=raw.decode("utf8")
            (directory/p.name).write_bytes(raw)
            digest=hashlib.sha256(raw).hexdigest()
            hashes["src/marketplace/"+p.name]=digest
            chunks.append(f"FILE src/marketplace/{p.name}\nSHA256 {digest}\n"+
                "\n".join(f"{i:04d} {line}" for i,line in enumerate(text.splitlines(),1)))
        (OUT/"input"/(neutral+".txt")).write_text("\n\n".join(chunks),encoding="utf8")
        manifest[neutral]=dict(files=hashes,description="Original source; line prefixes map directly to original lines.")
    (OUT/"input/manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    (OUT/"独立大模型分析提示词.txt").write_text(PROMPT,encoding="utf8")
    (OUT/"回填与复核提示词.txt").write_text(FILL,encoding="utf8")
    (OUT/"status.json").write_text(json.dumps(dict(status="pending",reason="未回填用户另行大模型交流",
        selected=None,true_positive=None,false_positive=None,statistics_assessed=False,
        snapshot_mapping={"snapshot_A":"baseline","snapshot_B":"injected"},
        prior_review="../previous_agent_review; shared implementation context, excluded"),
        ensure_ascii=False,indent=2),encoding="utf8")
    for name in ["true_positive","false_positive"]:
        (OUT/(name+".json")).write_text("{}\n",encoding="utf8")
    (ROOT/"analyze/previous_agent_review/归档说明.txt").write_text(
        "本目录保留此前执行agent的自审原始记录。它与实现共享上下文，不计作本轮用户另行与模型交流的结果，也不进入当前LLM统计。\n",
        encoding="utf8")
    print("Independent source inputs prepared; active LLM status pending.")


if __name__=="__main__":
    main()
