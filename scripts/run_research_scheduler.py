#!/usr/bin/env python3
"""Advance durable objectives independently of model-backed delivery review."""
import argparse
import json
import time

from run_auto_acceptance import API


def run_cycle(api):
    result=api.call('POST','/tensor/factory/objectives/tick')
    if result['items']:print(json.dumps({'objective_progression':result['items']},ensure_ascii=False),flush=True)
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--once',action='store_true');args=parser.parse_args()
    api=API()
    while True:
        try:run_cycle(api)
        except Exception as error:
            print(json.dumps({'scheduler_retry':True,'error_class':type(error).__name__}),flush=True)
            if args.once:raise
        if args.once:return
        time.sleep(10)


if __name__=='__main__':main()
