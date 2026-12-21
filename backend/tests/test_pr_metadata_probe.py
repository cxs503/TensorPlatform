import ast, re
from pathlib import Path
from types import SimpleNamespace
import pytest
SOURCE=Path(__file__).resolve().parents[2]/'ops/taskplane/merge_governor.py'
SHA='a'*40
BASE='b'*40

def run(first=None, last=None, *, mergeable=True, mode='active', omit_state_at=None):
    calls=[]; events=[]; checks=[]; reads=0
    head={'ref':'agent/m1','sha':SHA,'repo':{'full_name':'cxs503/R'}}
    base={'ref':'main','sha':BASE,'repo':{'full_name':'cxs503/R'}}
    def api(url,method='GET',body=None):
        nonlocal reads
        if method=='PUT':
            calls.append(body); return 200,{'merged':True}
        if '?state=open' in url: return 200,[{'number':7,'head':head}]
        reads+=1
        data={'state':'open','draft':False,'mergeable':mergeable,'mergeable_state':'clean','head':head,'base':base}
        data.update((first if reads==1 else last) or {})
        if reads == omit_state_at:
            data.pop('mergeable_state', None)
        return 200,data
    def check(*args): checks.append(args[1]);return True,'ok'
    ns=dict(api=api,main_green=lambda r,expected_sha=None:(True,'ok'),log=lambda m:None,record=lambda s,**kw:events.append(kw),pr_checks_green=check,pr_artifact_bytes=lambda *a:(0,[]),RE_PUSH=re.compile(r'^agent/m(\d+)$'),re=re,time=SimpleNamespace(sleep=lambda s:None))
    node=next(n for n in ast.parse(SOURCE.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=="one_repo")
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(SOURCE),'exec'),ns)
    ns['one_repo']({'mode':mode,'merge_method':'merge','repos':{'R':{}}},{},'R',{'1':'PR https://github.com/cxs503/R/pull/7'})
    return calls,events,checks

BAD=[{'draft':True},{'draft':None},{'state':'closed'},{'base':{'ref':'release','sha':BASE,'repo':{'full_name':'cxs503/R'}}},{'base':None},{'head':{'ref':'agent/m2','sha':SHA,'repo':{'full_name':'cxs503/R'}}}]
@pytest.mark.parametrize('bad',BAD)
def test_first(bad):
    calls,events,checks=run(first=bad)
    assert not calls and not checks and events[-1]['action']=='pr_identity_hold'
@pytest.mark.parametrize('bad',BAD+[{'base':{'ref':'main','sha':'c'*40,'repo':{'full_name':'cxs503/R'}}}])
def test_last(bad):
    calls,events,checks=run(last=bad)
    assert not calls and checks==[SHA] and events[-1]['action']=='pr_identity_hold'
@pytest.mark.parametrize('mode', ['active', 'shadow'])
def test_positive_records_advisory_candidate_only(mode):
    calls,events,checks=run(mode=mode)
    assert not calls, 'legacy governor must never submit a merge PUT'
    assert checks==[SHA]
    assert events[-1]['action']=='merge_master_candidate'
    assert events[-1]['head_sha']==SHA
    assert events[-1]['base_sha']==BASE
    assert events[-1]['pr']==7 and events[-1]['mid']==1
    assert events[-1]['mode']==mode
    assert not any(event.get('action')=='merged' for event in events)
def test_draft_dirty():
    calls,events,checks=run(first={'draft':True},mergeable=False)
    assert not calls and not checks and events[-1]['action']=='pr_identity_hold'


@pytest.mark.parametrize("state", ["blocked", "unstable", "behind", "draft", "unknown", "has_hooks", "", None, "future_state"])
def test_non_clean_mergeability_holds_at_both_reads(state):
    calls, events, checks = run(first={"mergeable_state": state})
    assert not calls and not checks
    assert events[-1]["action"] == "head_or_mergeability_hold"
    calls, events, checks = run(last={"mergeable_state": state})
    assert not calls and checks == [SHA]
    assert events[-1]["action"] == "pr_identity_hold"

@pytest.mark.parametrize("read", [1, 2])
def test_mergeability_state_missing_is_not_clean(read):
    calls, events, checks = run(omit_state_at=read)
    assert not calls
    assert checks == ([] if read == 1 else [SHA])
    assert events[-1]["action"] == ("head_or_mergeability_hold" if read == 1 else "pr_identity_hold")
