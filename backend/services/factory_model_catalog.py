"""Versioned operator model capabilities; model IDs remain provider-owned."""
import json
import os
from pathlib import Path

KINDS = {'chat', 'embeddings', 'rerank', 'ocr', 'image-generation'}
ENDPOINTS = {'chat': '/chat/completions', 'ocr': '/chat/completions',
             'embeddings': '/embeddings', 'rerank': '/rerank',
             'image-generation': '/images/generations'}


def catalog():
    filename = os.getenv('FACTORY_MODEL_CATALOG')
    if not filename:
        return {}
    data = json.loads(Path(filename).read_text())
    if data.get('schema_version') != 1:
        raise ValueError('model catalog requires schema_version=1')
    models = {}
    for row in data['models']:
        if row['kind'] not in KINDS or row['id'] in models:
            raise ValueError('invalid or duplicate model capability')
        models[row['id']] = {'id': row['id'], 'kind': row['kind'],
                             'endpoint': ENDPOINTS[row['kind']]}
    return models


def model_capability(model):
    return catalog().get(model, {'id': model, 'kind': 'chat', 'endpoint': ENDPOINTS['chat']})
