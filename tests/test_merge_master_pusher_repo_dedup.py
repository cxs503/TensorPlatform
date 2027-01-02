from ops.taskplane.tp_pusher import _goal_key, _latest_by_goal

def rows(*items):
    return '\n'.join(chr(2).join(map(str, item)) for item in items)

def latest(data, repo, goal):
    return _latest_by_goal(data).get(_goal_key(repo, goal))

def test_cross_repo_goal_independence():
    data = rows((1, 'TensorLBM', 'validate'), (2, 'TensorFEM', 'validate'))
    assert latest(data, 'TensorLBM', 'validate') == 1
    assert latest(data, 'TensorFEM', 'validate') == 2

def test_same_repo_latest_normalized_goal():
    data = rows((9, 'TensorLBM', 'VALIDATE  FLOW'), (4, 'TensorLBM', 'validate flow'))
    assert latest(data, 'TensorLBM', 'validate flow') == 9

def test_unknown_repo_not_deduplicated():
    data = rows((1, '', 'validate'), (2, '', 'validate'))
    assert latest(data, '', 'validate') is None

def test_blank_goal_not_deduplicated():
    assert latest(rows((1, 'TensorLBM', ' ')), 'TensorLBM', ' ') is None

def test_malformed_rows_do_not_suppress():
    data = rows(('not-id', 'TensorLBM', 'validate'), (3, 'TensorLBM', 'validate')) + '\nbroken'
    assert latest(data, 'TensorLBM', 'validate') == 3

def test_nonpositive_id_not_a_candidate():
    assert latest(rows((-1, 'TensorLBM', 'validate')), 'TensorLBM', 'validate') is None

def test_distinct_goals_same_repo():
    data = rows((1, 'TensorLBM', 'validate'), (2, 'TensorLBM', 'derive'))
    assert latest(data, 'TensorLBM', 'validate') == 1
    assert latest(data, 'TensorLBM', 'derive') == 2
