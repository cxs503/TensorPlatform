import pytest
from ops.taskplane.tp_pusher import _main_moved_paths

BASE = 'a' * 40

def compare(files):
    return {'status': 'ahead', 'merge_base_commit': {'sha': BASE}, 'files': files}

@pytest.mark.parametrize('status,data', [
    (403, {}), (503, {}), (200, {}),
    (200, {'status': 'diverged', 'merge_base_commit': {'sha': BASE}, 'files': []}),
    (200, compare([{'filename': str(i)} for i in range(300)])),
    (200, compare([{'status': 'renamed', 'filename': 'new.py'}])),
    (200, compare([{'filename': ''}])),
    (200, {'status':'ahead','merge_base_commit':{'sha':'b'*40},'files':[]}),
])
def test_incomplete_overlap_holds(status, data):
    with pytest.raises(ValueError):
        _main_moved_paths(status, data, BASE)

def test_rename_protects_both_paths():
    assert _main_moved_paths(200, compare([{'status':'renamed','filename':'new.py','previous_filename':'old.py'}]), BASE) == {'old.py','new.py'}

def test_normal_paths():
    assert _main_moved_paths(200, compare([{'status':'modified','filename':'src/a.py'}]), BASE) == {'src/a.py'}

def test_forward_empty_tree_diff():
    assert _main_moved_paths(200, compare([]), BASE) == set()
