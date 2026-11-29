"""Exercise real isolated source execution and evidence invalidation after edits."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import threading
import time

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/factory'))
from research_worker import Workspace, run
from source_write import write_source


def package(root):
    if not shutil.which('bwrap'):pytest.skip('bubblewrap not installed; namespace integration unavailable')
    repo=root/'domain';(repo/'src').mkdir(parents=True);(repo/'tests').mkdir()
    (repo/'src/solver.py').write_text('def solve():\n    return 1\n')
    (repo/'tests/check.py').write_text('from solver import solve\nassert solve()==2\n')
    (repo/'tests/qualify.py').write_text("import json,pathlib\nfrom solver import solve\npathlib.Path('/output/result.json').write_text(json.dumps({'passed':solve()==2}))\n")
    spec={'repository':str(repo),'python':sys.executable,'python_runtime':str(Path(sys.base_prefix).parent),
        'snapshot_paths':['src','tests'],'writable_prefixes':['src/'],'readable_prefixes':['src/','tests/'],
        'max_steps':12,'goal_description':'Fix fixture solver with frozen tests','goal_checks':[{'command':'qualify','pointer':'/passed','equals':True}],
        'commands':{'tests':{'argv':['tests/check.py'],'timeout_seconds':15,'accepted_exit_codes':[0]},
        'qualify':{'argv':['tests/qualify.py'],'timeout_seconds':15,'accepted_exit_codes':[0],'result_path':'result.json'}}}
    return spec


def test_real_source_repair_requires_fresh_tests_and_immutable_evaluator(tmp_path):
    spec=package(tmp_path);w=Workspace(tmp_path,1,spec);w.ensure();cancel=threading.Event();deadline=time.monotonic()+100
    fail=w.run('tests',{},deadline,cancel)
    assert not fail['execution_completed'] and not w.qualified()['goal_complete']
    p=w.file('src/solver.py',write=True)
    write_source(p,{'expected_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'replacement':{'old':'return 1','new':'return 2'}},lock_path=w.base/'edit.lock',max_bytes=10000)
    assert w.run('tests',{},deadline,cancel)['execution_completed']
    assert not w.qualified()['goal_complete']
    assert w.run('qualify',{},deadline,cancel)['execution_completed']
    assert w.qualified()['goal_complete']
    restored=Workspace(tmp_path,1,spec);assert restored.qualified()['goal_complete']
    p.write_text('def solve():\n    return 3\n')
    assert not restored.qualified()['goal_complete']
    with pytest.raises(ValueError):w.file('tests/check.py',write=True)
    with pytest.raises(ValueError):w.file('../secret.py')
    (w.path/'tests/check.py').write_text('pass')
    with pytest.raises(ValueError,match='frozen evaluator'):w.state()


def test_agent_loop_recovers_bad_arguments_then_edits_and_executes(tmp_path):
    spec=package(tmp_path);(tmp_path/'config').mkdir()
    (tmp_path/'config/research-work-packages.v1.json').write_text(json.dumps({'schema':'research-work-packages/v1','packages':{'fixture-v1':spec}}))
    w=Workspace(tmp_path,2,spec);w.ensure();p=w.file('src/solver.py')
    actions=iter([('run','invalid-json'),('list',{'path':'tests','offset':1,'limit':1}),('edit',{'path':'src/solver.py','expected_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                    'replacement':{'old':'return 1','new':'return 2'}}),('run',{'command_id':'tests'}),('run',{'command_id':'qualify'}),('finish',{})])
    def infer(prompt,schema):
        tool,args=next(actions)
        return {'data':{'tool':tool,'arguments_json':args if isinstance(args,str) else json.dumps(args),
            'hypothesis':'Actual source defect','predicted_observation':'Fixed independent test passes'},'usage':{}}
    class Soul:
        def observe(self,*args):pass
    folder=tmp_path/'artifacts';folder.mkdir()
    report,_,success,_=run(tmp_path,{'agent_session_id':'fixture'},
        {'id':1,'model':'fixture-model','budget':{'max_tool_calls':12},'goal':json.dumps({'schema':'research-work-package/v1','package_id':'fixture-v1','objective_id':2})},
        folder,infer,Soul(),time.monotonic()+200,threading.Event(),lambda *args:None)
    assert success and report['continuation']['action']=='goal-complete'
    assert report['actions'][0]['observation']['error_class']=='JSONDecodeError'
    assert report['actions'][1]['observation']['paths']==['tests/qualify.py']
    assert (Path(spec['repository'])/'src/solver.py').read_text().endswith('return 1\n')
    assert (folder/'source-changes.json').exists()


def test_execution_has_no_host_private_files_or_outbound_network(tmp_path):
    spec=package(tmp_path);private=tmp_path/'host-private-marker';private.write_text('private')
    code=("import os,socket;assert not os.path.exists("+repr(str(private))+");assert 'DATABASE_URL' not in os.environ;"
          "s=socket.socket();s.settimeout(1)\ntry:s.connect(('1.1.1.1',53))\nexcept OSError:print('network isolated')\nelse:raise AssertionError('network escaped')")
    spec['commands']['isolation']={'argv':['-c',code],'timeout_seconds':10,'accepted_exit_codes':[0]}
    w=Workspace(tmp_path,3,spec)
    receipt=w.run('isolation',{},time.monotonic()+30,threading.Event())
    assert receipt['execution_completed'] and 'network isolated' in receipt['log_excerpt']


def test_cross_cycle_memory_and_progress_guard_drive_actual_repair(tmp_path):
    spec=package(tmp_path);(tmp_path/'config').mkdir()
    (tmp_path/'config/research-work-packages.v1.json').write_text(json.dumps({'schema':'research-work-packages/v1','packages':{'fixture-v1':spec}}))
    (tmp_path/'config/research-runtime-policy.v1.json').write_text(json.dumps({'schema':'research-runtime-policy/v1','packages':{'fixture-v1':{'idle_action_limit':3}}}))
    class Soul:
        def observe(self,*args):pass
    task={'id':10,'model':'fixture','budget':{'max_tool_calls':3},'goal':json.dumps({'schema':'research-work-package/v1','package_id':'fixture-v1','objective_id':9})}
    actions=iter([('read',{'path':'src/solver.py'}),('read',{'path':'tests/check.py'}),('remember',{'findings':'Solver returns wrong constant; fixed check expects two.','next_step':'Replace return 1 with return 2 and run fixed tests.','evidence_refs':['src/solver.py','tests/check.py']})])
    def infer(prompt,schema):
        tool,args=next(actions);return {'data':{'tool':tool,'arguments_json':json.dumps(args),'hypothesis':'fixture','predicted_observation':'independent tests'},'usage':{}}
    folder=tmp_path/'first';folder.mkdir()
    report,*_=run(tmp_path,{'agent_session_id':'fixture'},task,folder,infer,Soul(),time.monotonic()+200,threading.Event(),lambda *args:None)
    assert not report['verified']['goal_complete']
    w=Workspace(tmp_path,9,spec);p=w.file('src/solver.py')
    actions=iter([('edit',{'path':'src/solver.py','expected_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'replacement':{'old':'return 1','new':'return 2'}}),('run',{'command_id':'tests'}),('run',{'command_id':'qualify'}),('finish',{})])
    calls=[]
    def resumed(prompt,schema):
        if not calls:
            assert schema['properties']['tool']['enum']==['edit','run','finish']
            assert 'Replace return 1 with return 2' in prompt and 'read_index' in prompt
        calls.append(1);return infer(prompt,schema)
    task['id']=11;task['budget']['max_tool_calls']=8;folder=tmp_path/'second';folder.mkdir()
    report,*_=run(tmp_path,{'agent_session_id':'fixture'},task,folder,resumed,Soul(),time.monotonic()+200,threading.Event(),lambda *args:None)
    assert report['verified']['goal_complete'] and report['source']['changes']
    assert json.loads((folder/'research-state.json').read_text())['latest_executions']


def test_required_governance_is_available_readonly_without_changing_frozen_snapshot(tmp_path):
    spec=package(tmp_path);spec['readable_prefixes'].append('docs/')
    reference=tmp_path/'docs/governance/AGENT_CONTRIBUTION_POLICY.md';reference.parent.mkdir(parents=True);reference.write_text('Maintainer policy reference')
    w=Workspace(tmp_path,4,spec);w.ensure();before=w.state()
    assert w.file('docs/governance/AGENT_CONTRIBUTION_POLICY.md').read_text()=='Maintainer policy reference'
    assert not (w.path/'docs/governance/AGENT_CONTRIBUTION_POLICY.md').exists()
    with pytest.raises(ValueError):w.file('docs/governance/AGENT_CONTRIBUTION_POLICY.md',write=True)
    assert w.state()==before


def test_unused_source_edit_keeps_failed_history_and_does_not_rerun_unchanged_execution(tmp_path):
    from research_worker import research_context
    spec=package(tmp_path)
    repo=Path(spec['repository'])
    (repo/'src/solver.py').write_text('def solve():\n    return 2\n')
    (repo/'src/unused.py').write_text('unused = 1\n')
    w=Workspace(tmp_path,5,spec);w.ensure()
    receipt=w.run('tests',{},time.monotonic()+30,threading.Event())
    assert receipt['returncode']==0
    assert 'src/solver.py' in receipt['loaded_sources']['files']
    assert 'src/unused.py' not in receipt['loaded_sources']['files']
    p=w.file('src/unused.py');p.write_text('unused = 2\n')
    progress=research_context(w,[])
    assert not progress['cross_version_evidence'][0]['current_source']
    assert progress['cross_version_evidence'][0]['run_id']==Path(receipt['output_directory']).name
    (tmp_path/'config').mkdir()
    (tmp_path/'config/research-work-packages.v1.json').write_text(json.dumps({'schema':'research-work-packages/v1','packages':{'fixture-v1':spec}}))
    class Soul:
        def observe(self,*args):pass
    calls=[]
    class Peers:
        def call(self,name,args):
            calls.append((name,args));return {'message':{'id':7}}
    actions=iter([('run',{'command_id':'tests'}),('discussion.send',{'body':'Changed unused module; importing path unchanged. Request review.'}),('checkpoint',{'reason':'Investigate actual loaded solver implementation.'})])
    def infer(prompt,schema):
        assert 'discussion.send' in schema['properties']['tool']['enum']
        assert 'self.memory.search' in schema['properties']['tool']['enum']
        tool,args=next(actions)
        return {'data':{'tool':tool,'arguments_json':json.dumps(args),'hypothesis':'Check execution provenance','predicted_observation':'Do not repeat unused edit experiment'},'usage':{}}
    folder=tmp_path/'artifacts';folder.mkdir()
    report,*_=run(tmp_path,{'agent_session_id':'fixture'},
        {'id':1,'model':'fixture','budget':{'max_tool_calls':3},'goal':json.dumps({'schema':'research-work-package/v1','package_id':'fixture-v1','objective_id':5})},
        folder,infer,Soul(),time.monotonic()+200,threading.Event(),lambda *args:None,peer_tools=Peers())
    assert 'unchanged observed imported sources' in report['actions'][0]['observation']['reason']
    assert len(list(w.receipts.glob('*/receipt.json')))==1
    assert calls[0][0]=='discussion.send'
    assert not report['verified']['goal_complete']


def test_failed_registered_command_still_records_imported_source_evidence(tmp_path):
    spec=package(tmp_path);w=Workspace(tmp_path,6,spec)
    result=w.run('tests',{},time.monotonic()+30,threading.Event())
    assert result['returncode']!=0 and 'src/solver.py' in result['loaded_sources']['files']
    assert not w.qualified()['goal_complete']


def test_operator_authority_removes_forced_edit_and_step_cap_and_runs_arbitrary_command(tmp_path):
    from resident_harness import Tools
    from persona import Persona
    spec=package(tmp_path);(tmp_path/'config').mkdir()
    (tmp_path/'config/research-work-packages.v1.json').write_text(json.dumps({'schema':'research-work-packages/v1','packages':{'fixture-v1':spec}}))
    (tmp_path/'config/agent-runtime-policy.v1.json').write_text(json.dumps({'schema':'agent-runtime-policy/v1','enabled':True,'goal':'Shared factory objective','authorization':'Explicit fixture operator'}))
    class Soul:
        def observe(self,*args):pass
        def prepare(self,*args):return {'restored':'long-term goal'}
    folder=tmp_path/'artifacts';folder.mkdir();tools=Tools(None,tmp_path,tmp_path,folder);tools.persona=Persona(tmp_path/'fixture','fixture')
    output=tmp_path/'arbitrary-command-output.txt'
    actions=iter([*[('inspect',{}) for _ in range(8)],('execution.exec',{'command':f"printf actual-execution > '{output}'",'yield_seconds':1}),('checkpoint',{'reason':'Saved after more than old step allowance'})])
    def infer(prompt,schema):
        assert 'Shared factory objective' in prompt and 'long-term goal' in prompt
        assert 'read' in schema['properties']['tool']['enum'] and 'execution.exec' in schema['properties']['tool']['enum']
        tool,args=next(actions)
        return {'data':{'tool':tool,'arguments_json':json.dumps(args),'hypothesis':'Check new authority','predicted_observation':'Actual host command'},'usage':{}}
    report,*_=run(tmp_path,{'agent_session_id':'fixture'},
        {'id':1,'model':'fixture','budget':{'max_tool_calls':1},'goal':json.dumps({'schema':'research-work-package/v1','package_id':'fixture-v1','objective_id':7})},
        folder,infer,Soul(),time.monotonic()+200,threading.Event(),lambda *args:None,peer_tools=tools)
    assert len(report['actions'])==10 and output.read_text()=='actual-execution'
    assert not report['verified']['goal_complete']


def test_auxiliary_or_partial_receipts_do_not_crash_context_or_qualify_goal(tmp_path):
    from research_worker import research_context
    spec=package(tmp_path);w=Workspace(tmp_path,17,spec);w.ensure()
    aux=w.receipts/'custom-native-diagnostic';aux.mkdir()
    (aux/'receipt.json').write_text(json.dumps({'schema':'bounded-host-diagnostic/v1','returncode':0,'goal_complete':True}))
    partial=w.receipts/'partial-diagnostic';partial.mkdir();(partial/'receipt.json').write_text('{"schema":')
    progress=research_context(w,[])
    assert len(progress['auxiliary_evidence'])==2 and not progress['cross_version_evidence']
    assert not w.qualified()['goal_complete']
    # A registered execution still works alongside arbitrary native diagnostics.
    receipt=w.run('tests',{},time.monotonic()+30,threading.Event())
    assert receipt['schema']=='research-execution/v1'
    assert len(research_context(w,[])['cross_version_evidence'])==1
