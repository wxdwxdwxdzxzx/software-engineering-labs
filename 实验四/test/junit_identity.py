"""Use pytest module/class and full parametrized name as the case identity."""
import xml.etree.ElementTree as ET

def node_identity(nodeid):
    path,*parts=nodeid.split('::')
    module=path.removesuffix('.py').replace('\\','/').replace('/','.')
    return module+'.'+'.'.join(parts[:-1])+'::'+parts[-1] if len(parts)>1 else module+'::'+parts[-1]

def read_cases(path):
    root=ET.parse(path).getroot()
    assert not list(root.iter('error')), f'collection/setup/runtime error: {path}'
    assert not list(root.iter('skipped')), f'skip/xfail: {path}'
    assert not any(p.attrib.get('name')=='lab4_xfail_marker' for p in root.iter('property')), 'xfail marker'
    result={}
    for case in root.iter('testcase'):
        assert case.attrib.get('classname') and case.attrib.get('name'), 'missing case identity'
        key=case.attrib['classname']+'::'+case.attrib['name']
        assert key not in result, f'duplicate test identity: {key}'
        result[key]=case
    assert result, f'no collected cases: {path}'
    return result
