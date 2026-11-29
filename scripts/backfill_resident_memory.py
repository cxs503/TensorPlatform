"""Rebuild continuity from existing journals without changing original evidence.

Default is dry-run. Pass an authenticated-export objectives snapshot containing
agent_session_id/id links. No model calls, credentials or DB migrations needed.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'backend'),str(ROOT/'tools/factory')]
from working_memory import WorkingMemory,research_digest


def backfill(root,objectives,apply=False):
    root=Path(root);results=[]
    for objective in objectives:
        sid=str(objective['agent_session_id'])
        import uuid
        uuid.UUID(sid)
        oid=int(objective['id']);base=root/'.runtime/research-workspaces'/str(oid)
        journal=base/'journal.jsonl'
        if not journal.exists():continue
        folder=root/'.runtime/sessions'/sid
        cursor_path=folder/'working-memory-imports.json'
        cursors=json.loads(cursor_path.read_text()) if cursor_path.exists() else {}
        cursor=int(cursors.get(str(oid),0));history=[];pending=[]
        for n,line in enumerate(journal.open()):
            try:row=json.loads(line)
            except json.JSONDecodeError:break  # Retry an in-flight tail later.
            history.append(row)
            if n<cursor:continue
            obs=row.get('observation') or {}
            if row.get('error_class'):obs={**obs,'error_class':row['error_class']}
            if row.get('tool') not in ('run','edit','remember','checkpoint','blocked') and not obs.get('error_class'):continue
            pending.append((n+1,row,obs))
        if apply:
            memory=WorkingMemory(folder,sid)
            for n,row,obs in pending:
                memory.append('research.'+str(row.get('tool')),row.get('arguments') or {},obs,
                    task_id=row.get('mission_id'),decision=row.get('hypothesis') or row.get('safe_reason'),
                    refs=[str(journal)+f'#row={n}'])
            # The original journal remains canonical, including every handoff.
            path=base/'continuity.json';tmp=path.with_suffix('.backfill.tmp')
            tmp.write_text(json.dumps(research_digest(history,base),ensure_ascii=False,indent=2));tmp.replace(path)
            cursors[str(oid)]=len(history);tmp=cursor_path.with_suffix('.tmp')
            tmp.write_text(json.dumps(cursors));tmp.replace(cursor_path)
        results.append({'objective_id':oid,'agent_session_id':sid,'journal_rows':len(history),
                        'imported_events':len(pending),'applied':apply})
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args();data=json.loads(args.snapshot.read_text())
    print(json.dumps(backfill(ROOT,data.get('objectives',data.get('items',[])),args.apply),ensure_ascii=False))
