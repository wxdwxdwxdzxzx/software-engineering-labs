from pathlib import Path
import shutil
root=Path(__file__).resolve().parent
repo=Path('E:/CodexHome/worktrees/lab4-20261208/repo')
def ignore(directory,names):
 return [n for n in names if n in ['__pycache__','.local','.pytest_cache','build','dist'] or n.endswith('.egg-info') or n.startswith('.coverage')]
shutil.copytree(root,repo/'实验四',dirs_exist_ok=True,ignore=ignore)
shutil.copy2(root/'.github/workflows/ci.yml',repo/'.github/workflows/ci.yml')
old=Path('E:/软件工程实验/_lab4_formal_support_20261207/github_ci.py').read_text(encoding='utf8')
old=old.replace("Path(r'E:\\软件工程实验\\_lab4_formal_revision_20261207')","Path(r'E:\\CodexHome\\worktrees\\lab4-20261208\\repo')")
(root/'github_ci.py').write_text(old,encoding='utf8')
