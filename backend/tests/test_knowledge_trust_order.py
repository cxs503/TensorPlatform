import pytest
from backend.modules.knowledge_governance.trust_state_machine import TrustStateMachine, TrustState, TrustTransitionError

STATES = tuple(s.value for s in TrustState)

@pytest.mark.parametrize('start', [None, *STATES])
@pytest.mark.parametrize('target', STATES)
def test_transition_order(start, target):
    m = TrustStateMachine()
    m.set_producer('entry', 'producer')
    if start is not None:
        for state in STATES[:STATES.index(start)+1]:
            m.transition('entry', state, 'reviewer', evidence_hash='a'*64)
    history = m.get_history('entry')
    valid = target == 'production' if start is None else STATES.index(target) <= STATES.index(start)+1
    if valid:
        m.transition('entry', target, 'reviewer', evidence_hash='a'*64)
        assert m.get_state('entry') == target
        assert len(m.get_history('entry')) == len(history)+1
    else:
        with pytest.raises(TrustTransitionError):
            m.transition('entry', target, 'reviewer', evidence_hash='a'*64)
        assert m.get_state('entry') == start
        assert m.get_history('entry') == history
    assert ('entry' in m.get_exportable_entries()) == (m.get_state('entry') == 'published')

@pytest.mark.parametrize('actor,digest', [('producer','a'*64), ('reviewer',None)])
def test_existing_review_guards(actor,digest):
    m = TrustStateMachine()
    m.set_producer('entry','producer')
    m.transition('entry','production','producer')
    m.transition('entry','evidence','producer',evidence_hash='a'*64)
    with pytest.raises(TrustTransitionError):
        m.transition('entry','reviewed',actor,evidence_hash=digest)
    assert m.get_state('entry') == 'evidence'
    assert m.get_exportable_entries() == []
