"""Authorized host-operator input to a resident's currently active native turn.

Use the resident service's provider environment. This is an internal host tool,
not a public API or peer tool. A stale/no-active-turn error requires normal inbox
delivery; never resume or interrupt a thread to force delivery.
"""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--session', required=True)
    parser.add_argument('--message-file', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    from services.factory_codex import configuration
    from services.factory_native_agent import steer
    config = configuration()
    config = config.get('_codex', config)
    # Reserve the receipt first, so a retry cannot silently overwrite evidence.
    with args.receipt.open('x') as output:
        try:
            result = steer(config, args.message_file.read_text(), root=ROOT,
                           session_id=args.session, deadline=time.monotonic()+30)
        except Exception as error:
            output.write(json.dumps({'schema': 'resident-operator-steering/v1',
                'accepted': False, 'error_class': type(error).__name__}))
            raise
        output.write(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps({'receipt': str(args.receipt), 'accepted': True}))


if __name__ == '__main__':
    main()
