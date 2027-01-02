"""Strict JSON decoding for the durable Merge Master decision/receipt state."""
import json
import math


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            # Never include potentially sensitive receipt contents in errors.
            raise ValueError("duplicate Merge Master state key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("non-finite Merge Master state number")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite Merge Master state number")
    return number


def decode_json(payload):
    """Decode JSON evidence without duplicate keys or non-finite numbers."""
    return json.loads(payload, object_pairs_hook=_unique_object,
                      parse_constant=_reject_constant, parse_float=_finite_float)


def load_state_json(stream):
    """Reject ambiguous receipts rather than silently selecting a duplicate.

    The state has no trusted replacement when a file is corrupt. The caller
    must abort startup and preserve the existing file for reconciliation.
    This is syntax validation, not proof of a valid merge or acceptance.
    """
    state = json.load(stream, object_pairs_hook=_unique_object,
                      parse_constant=_reject_constant, parse_float=_finite_float)
    if not isinstance(state, dict):
        raise ValueError("Merge Master state must be a JSON object")
    return state
