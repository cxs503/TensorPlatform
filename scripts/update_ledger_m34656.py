#!/usr/bin/env python3
"""
Update capability ledger with new ice navigation capabilities from p54w30.
"""
import json
import os

LEDGER_PATH = "/root/tp-agent/work/m34656/artifacts/capability_ledger/capability_ledger.json"
NEW_CAPABILITIES = [
    {
        "id": "structure.plate_limit",
        "domain": "结构/ice-plate",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n04",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "Upper bound >= Lower bound, relative gap < 5%",
                "note": "Plate limit analysis with upper/lower bound sandwiching. Area effect exponent beta calculated."
            }
        ],
        "note": "Integrated from p54w30-n04. Plastic limit load analysis for ice belt panels."
    },
    {
        "id": "ice.ridge_pipeline_load",
        "domain": "冰区航行/ice-ridge",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n05",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "DEM vertical load vs ISO19906 N_q < 20%",
                "note": "DEM simulation of ice ridge grounding on pipelines. Energy conservation < 5%."
            }
        ],
        "note": "Integrated from p54w30-n05. Ridge pipeline load analysis."
    },
    {
        "id": "ice.keel_frozen_evolution",
        "domain": "冰区航行/ice-keel",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n06",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "sigma_b(t) monotonic, sigma_b_infinity vs Ettema < 20%",
                "note": "Keel frozen bond strength time-evolution model."
            }
        ],
        "note": "Integrated from p54w30-n06. Keel frozen evolution model."
    },
    {
        "id": "ice.lockin_feedback",
        "domain": "冰区航行/ice-lockin",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n07",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "Beta=0 degenerates to DAF model, lock-in region matches Karna",
                "note": "Ice crushing-structure lock-in feedback model."
            }
        ],
        "note": "Integrated from p54w30-n07. Lock-in feedback model."
    },
    {
        "id": "ice.frazil_grease_flow",
        "domain": "冰区航行/ice-frazil",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n08",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "c_v->0 mu_eff->mu_w < 1%, power-law Poiseuille error < 5%",
                "note": "Frazil/grease ice suspension power-law rheology model."
            }
        ],
        "note": "Integrated from p54w30-n08. Frazil/grease flow model."
    },
    {
        "id": "navigation.energy_optimal_route",
        "domain": "冰区航行/ice-navigation",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n09",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "DP vs exhaustive < 1e-6, Pareto frontier non-dominated",
                "note": "Energy-optimal route/speed planning in ice conditions."
            }
        ],
        "note": "Integrated from p54w30-n09. Energy optimal route planning."
    },
    {
        "id": "ice.energy_ledger_convergence",
        "domain": "冰区航行/ice-energy",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n10",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "Flux balance residual < 1e-9, convergence order verified",
                "note": "Energy ledger convergence for rigid contact collisions."
            }
        ],
        "note": "Integrated from p54w30-n10. Energy ledger convergence."
    },
    {
        "id": "structure.plate_limit_maturity",
        "domain": "结构/ice-plate-maturity",
        "claimed_level": "REAL",
        "evidence": [
            {
                "report_id": "p54w30-n11",
                "as_of": "2026-12-22T22:00:00Z",
                "stance": "supports_real",
                "asserted_level": "REAL",
                "quote_match": "Matured plate limit analysis with parameter scanning",
                "note": "Matured plate limit analysis with parameter scanning and ISO19906 comparison."
            }
        ],
        "note": "Integrated from p54w30-n11. Matured plate limit analysis."
    }
]

def update_ledger():
    with open(LEDGER_PATH, 'r') as f:
        ledger = json.load(f)
    
    # Add new capabilities
    existing_ids = {cap['id'] for cap in ledger['capabilities']}
    for cap in NEW_CAPABILITIES:
        if cap['id'] not in existing_ids:
            ledger['capabilities'].append(cap)
            existing_ids.add(cap['id'])
    
    # Update schema version
    ledger['schema_version'] = '2.1'
    ledger['curation']['revision'] = 'm34656'
    ledger['curation']['as_of'] = '2026-12-22T22:00:00+00:00'
    
    with open(LEDGER_PATH, 'w') as f:
        json.dump(ledger, f, indent=2)
    
    print(f"Updated ledger with {len(NEW_CAPABILITIES)} new capabilities.")

if __name__ == '__main__':
    update_ledger()
