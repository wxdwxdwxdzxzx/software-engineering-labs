"""Project two source expressions into typed ESBMC Python harnesses."""
import ast
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MAX_TIME=4_102_444_800_000
DAY_MS=86_400_000


class Projection(ast.NodeTransformer):
    def visit_Subscript(self,node):
        if isinstance(node.value,ast.Name) and isinstance(node.slice,ast.Constant):
            pair=(node.value.id,node.slice.value)
            mapped={('item','freight_cents'):'freight_cents',('item','free_shipping'):'free_shipping',
                    ('current','state'):'state_code',('current','deadline'):'deadline',
                    ('current','id'):'current_id'}
            if pair in mapped:
                return ast.Name(id=mapped[pair],ctx=ast.Load())
        raise ValueError('Unsupported source subscript: '+ast.unparse(node))

    def visit_Attribute(self,node):
        if isinstance(node.value,ast.Name) and node.value.id=='R' and node.attr=='WAITING':
            return ast.Constant(value=0)
        raise ValueError('Unsupported source attribute: '+ast.unparse(node))

    def visit_Name(self,node):
        if node.id=='current':
            return ast.Name(id='has_current',ctx=ast.Load())
        return node

    def visit_Compare(self,node):
        if (isinstance(node.left,ast.Name) and node.left.id=='mode'
            and len(node.ops)==1 and isinstance(node.ops[0],ast.Eq)
            and isinstance(node.comparators[0],ast.Constant)
            and node.comparators[0].value=='邮寄'):
            return ast.Name(id='is_postal',ctx=ast.Load())
        if (isinstance(node.left,ast.Name) and node.left.id=='only_id'
            and len(node.ops)==1 and isinstance(node.ops[0],ast.IsNot)
            and isinstance(node.comparators[0],ast.Constant) and node.comparators[0].value is None):
            return ast.Compare(left=ast.Name(id='only_id',ctx=ast.Load()),
                               ops=[ast.NotEq()],comparators=[ast.Constant(value=0)])
        return self.generic_visit(node)


def project(node):
    node=Projection().visit(ast.fix_missing_locations(ast.parse(ast.unparse(node),mode='eval').body))
    return ast.unparse(ast.fix_missing_locations(node))


A_INPUTS='''mode_code: int = __VERIFIER_nondet_int()
free_flag: int = __VERIFIER_nondet_int()
freight_cents: int = __VERIFIER_nondet_int()
__ESBMC_assume(0 <= mode_code and mode_code <= 1)
__ESBMC_assume(0 <= free_flag and free_flag <= 1)
__ESBMC_assume(0 <= freight_cents and freight_cents <= 99999999)
is_postal: bool = mode_code == 1
free_shipping: bool = free_flag == 1
'''
B_INPUTS=f'''current_flag: int = __VERIFIER_nondet_int()
state_code: int = __VERIFIER_nondet_int()
current_id: int = __VERIFIER_nondet_int()
only_id: int = __VERIFIER_nondet_int()
created_at: int = __VERIFIER_nondet_int()
now: int = __VERIFIER_nondet_int()
__ESBMC_assume(0 <= current_flag and current_flag <= 1)
__ESBMC_assume(0 <= state_code and state_code <= 5)
__ESBMC_assume(1 <= current_id and current_id <= 1000000)
__ESBMC_assume(0 <= only_id and only_id <= 1000000)
__ESBMC_assume(0 <= created_at and created_at <= {MAX_TIME-DAY_MS})
__ESBMC_assume(0 <= now and now <= {MAX_TIME})
has_current: bool = current_flag == 1
deadline: int = created_at + {DAY_MS}
'''


def write_model(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text,encoding='utf8',newline='\n')
    return dict(path=path.relative_to(HERE).as_posix(),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                assertions=[dict(line=i,expression=line.strip())
                            for i,line in enumerate(text.splitlines(),1) if line.strip().startswith('assert ')])


def main():
    mapping={}
    for version in ['baseline','injected','fixed']:
        base=ROOT/('project' if version=='fixed' else 'analyze/fixtures/'+version)
        delivery=base/'src/marketplace/delivery.py'
        service=base/'src/marketplace/base.py'
        atext=delivery.read_text(encoding='utf8')
        btext=service.read_text(encoding='utf8')
        fn=next(n for n in ast.parse(atext).body if isinstance(n,ast.FunctionDef) and n.name=='prepare_order')
        assign=next(n for n in fn.body if isinstance(n,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=='freight' for t in n.targets))
        assert isinstance(assign.value,ast.IfExp)
        cls=next(n for n in ast.parse(btext).body if isinstance(n,ast.ClassDef) and n.name=='Service')
        expiry=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='_expire')
        condition=next(n for n in expiry.body if isinstance(n,ast.If))
        guard=next(n for n in condition.body if isinstance(n,ast.If))
        a_impl=project(assign.value)
        b_impl=project(condition.test)
        b_guard=project(guard.test)
        a_model=A_INPUTS+f'\nactual: int = {a_impl}\n'+'''
assert actual >= 0
if is_postal and not free_shipping:
    assert actual == freight_cents
else:
    assert actual == 0
'''
        b_model=B_INPUTS+f'''
expired: bool = False
if {b_impl}:
    if {b_guard}:
        expired = False
    else:
        expired = True
eligible: bool = has_current and state_code == 0 and (only_id == 0 or only_id == current_id)
if not eligible:
    assert not expired
elif now < deadline:
    assert not expired
else:
    assert expired
'''
        mapping[version]=dict(
            freight=dict(file='src/marketplace/delivery.py',function='prepare_order',
                source_sha256=hashlib.sha256(delivery.read_bytes()).hexdigest(),line=assign.lineno,
                source=ast.get_source_segment(atext,assign),projection=a_impl,
                model=write_model(HERE/f'models/{version}_freight.py',a_model)),
            expiry=dict(file='src/marketplace/base.py',function='Service._expire',
                source_sha256=hashlib.sha256(service.read_bytes()).hexdigest(),line=condition.lineno,
                source=ast.get_source_segment(btext,condition),projection=b_impl,
                only_id_source=ast.unparse(guard.test),only_id_projection=b_guard,
                model=write_model(HERE/f'models/{version}_expiry.py',b_model)))
    reach_goals={
        'A_postal_paid':('A', 'is_postal and not free_shipping and freight_cents > 0'),
        'A_postal_free':('A', 'is_postal and free_shipping'),
        'A_face_to_face':('A', 'not is_postal'),
        'A_zero_fee':('A', 'freight_cents == 0'),
        'B_before':('B', 'has_current and state_code == 0 and only_id == current_id and now < deadline'),
        'B_equal':('B', 'has_current and state_code == 0 and only_id == current_id and now == deadline'),
        'B_after':('B', 'has_current and state_code == 0 and only_id == current_id and now > deadline'),
        'B_other_state':('B', 'has_current and state_code != 0'),
        'B_no_current':('B', 'not has_current'),
        'B_only_id_mismatch':('B', 'has_current and state_code == 0 and only_id != 0 and only_id != current_id'),
    }
    reach={}
    for name,(kind,goal) in reach_goals.items():
        text=(A_INPUTS if kind=='A' else B_INPUTS)+f'\nif {goal}:\n    __ESBMC_cover(True)\n'
        reach[name]=dict(goal=goal,model=write_model(HERE/f'models/reach_{name}.py',text))
    data=dict(versions=mapping,reachability=reach,domains=dict(
        freight=dict(mode_code={'0':'面交','1':'邮寄'},free_flag=[0,1],freight_cents=[0,99_999_999]),
        expiry=dict(current_flag=[0,1],state_code={'0':'待确认','1..5':'其他五种预约状态'},
            current_id=[1,1_000_000],only_id=[0,1_000_000],only_id_zero='None sentinel',
            created_at=[0,MAX_TIME-DAY_MS],deadline='created_at + 86400000',now=[0,MAX_TIME])),
        abstractions=[
            '运费模型从验证通过的 prepare_order 计算点开始，地址读取与方式校验已完成；整数分保持原义。',
            'expiry 只投影本次调用是否执行 change 并返回 True；SQLite、审计、通知和一致性断言由服务回放补充检查。',
            'current_flag 表示当前有效预约存在；状态枚举按相等关系映射，only_id=0 仅表示原 None。',
            '所有符号整数限制在上述非负范围，deadline 加法在64位内，不排除 now==deadline。',
        ],boundary='局部、有限整数域内的无循环路径验证；不是 GUI、并发或整个数据库系统的证明。')
    (HERE/'source_mapping.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print('Generated 6 source-derived property harnesses and 10 independent reachability harnesses.')


if __name__=='__main__':
    main()
