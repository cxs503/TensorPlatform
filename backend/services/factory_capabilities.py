"""Fixed-route, bounded specialist model adapter (task request contract v1)."""
import json
import os
import hashlib
import math
import time

import httpx

from services.factory_model_catalog import model_capability, catalog


def invoke(model, request, *, timeout=85):
    if model not in catalog():
        raise ValueError('unknown specialist model')
    capability = model_capability(model)
    fields = {
        'embeddings': {'input'},
        'rerank': {'query', 'documents'},
        'ocr': {'messages'},
        'image-generation': {'prompt'},
    }
    required = fields.get(capability['kind'])
    if not required or not isinstance(request, dict) or set(request) != required:
        raise ValueError('request fields must match specialist capability contract v1')
    if len(json.dumps(request).encode()) > 65536 or not 0 < timeout <= 85:
        raise ValueError('specialist request exceeds budget')
    body = dict(request, model=model)
    if capability['kind'] == 'image-generation':
        body.update(n=1, response_format='url')
    if capability['kind'] == 'ocr':
        body['max_tokens'] = 1024
    key = os.getenv('LLM_API_KEY', '')
    base = os.getenv('LLM_BASE_URL', '').rstrip('/')
    if not key or not base:
        raise ValueError('gateway credentials are not configured')
    started = time.monotonic()
    with httpx.Client(trust_env=False, timeout=timeout) as client:
        with client.stream('POST', base + capability['endpoint'], json=body,
                           headers={'Authorization': 'Bearer ' + key}) as response:
            if response.status_code != 200:
                raise RuntimeError('specialist gateway HTTP ' + str(response.status_code))
            chunks = bytearray()
            for chunk in response.iter_bytes():
                chunks.extend(chunk)
                if len(chunks) > 8 * 1024 * 1024:
                    raise ValueError('specialist response exceeds artifact budget')
    result = json.loads(chunks)
    if not isinstance(result, dict) or 'error' in result:
        raise ValueError('specialist gateway returned invalid result')
    kind = capability['kind']
    if kind == 'embeddings':
        rows = result.get('data', [])
        if not rows or not all(isinstance(row.get('embedding'), list) and row['embedding']
                               and all(type(v) in (int, float) and math.isfinite(v) for v in row['embedding']) for row in rows):
            raise ValueError('gateway returned invalid embedding vectors')
    elif kind == 'rerank' and not isinstance(result.get('results'), list):
        raise ValueError('gateway returned invalid ranking result')
    elif kind == 'ocr' and not result.get('choices'):
        raise ValueError('gateway returned invalid OCR result')
    elif kind == 'image-generation' and not result.get('data'):
        raise ValueError('gateway returned invalid image result')
    result['_factory_transport'] = {
        'http_status': 200, 'endpoint': capability['endpoint'], 'method': 'POST',
        'model': model, 'latency_seconds': round(time.monotonic() - started, 3),
        'request_sha256': hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest(),
        'response_bytes': len(chunks), 'response_schema_valid': True}
    return result
