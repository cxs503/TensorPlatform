"""
Integration tests for p54w30 ice navigation capabilities.
Tests the API contracts and capability ledger integration.
"""
import json
import os
import pytest

LEDGER_PATH = "/root/tp-agent/work/m34656/artifacts/capability_ledger/capability_ledger.json"
CONTRACTS_PATH = "/root/tp-agent/work/m34656/docs/m34656/api_contracts.json"

class TestCapabilityLedgerIntegration:
    """Test that capability ledger is updated with new ice navigation capabilities."""
    
    def test_ledger_schema_version(self):
        """Test that ledger schema version is updated."""
        with open(LEDGER_PATH, 'r') as f:
            ledger = json.load(f)
        assert ledger['schema_version'] == '2.1', f"Expected schema version 2.1, got {ledger['schema_version']}"
    
    def test_ledger_revision(self):
        """Test that ledger revision is updated."""
        with open(LEDGER_PATH, 'r') as f:
            ledger = json.load(f)
        assert ledger['curation']['revision'] == 'm34656', f"Expected revision m34656, got {ledger['curation']['revision']}"
    
    def test_new_capabilities_exist(self):
        """Test that all new capabilities are in the ledger."""
        with open(LEDGER_PATH, 'r') as f:
            ledger = json.load(f)
        
        expected_ids = [
            'structure.plate_limit',
            'ice.ridge_pipeline_load',
            'ice.keel_frozen_evolution',
            'ice.lockin_feedback',
            'ice.frazil_grease_flow',
            'navigation.energy_optimal_route',
            'ice.energy_ledger_convergence',
            'structure.plate_limit_maturity'
        ]
        
        existing_ids = {cap['id'] for cap in ledger['capabilities']}
        for cap_id in expected_ids:
            assert cap_id in existing_ids, f"Capability {cap_id} not found in ledger"
    
    def test_new_capabilities_have_evidence(self):
        """Test that all new capabilities have evidence."""
        with open(LEDGER_PATH, 'r') as f:
            ledger = json.load(f)
        
        for cap in ledger['capabilities']:
            if cap['id'] in [
                'structure.plate_limit',
                'ice.ridge_pipeline_load',
                'ice.keel_frozen_evolution',
                'ice.lockin_feedback',
                'ice.frazil_grease_flow',
                'navigation.energy_optimal_route',
                'ice.energy_ledger_convergence',
                'structure.plate_limit_maturity'
            ]:
                assert len(cap['evidence']) > 0, f"Capability {cap['id']} has no evidence"
                assert cap['claimed_level'] == 'REAL', f"Capability {cap['id']} claimed level is not REAL"
    
    def test_new_capabilities_have_domains(self):
        """Test that all new capabilities have domains."""
        with open(LEDGER_PATH, 'r') as f:
            ledger = json.load(f)
        
        for cap in ledger['capabilities']:
            if cap['id'] in [
                'structure.plate_limit',
                'ice.ridge_pipeline_load',
                'ice.keel_frozen_evolution',
                'ice.lockin_feedback',
                'ice.frazil_grease_flow',
                'navigation.energy_optimal_route',
                'ice.energy_ledger_convergence',
                'structure.plate_limit_maturity'
            ]:
                assert 'domain' in cap, f"Capability {cap['id']} has no domain"
                assert cap['domain'] != '', f"Capability {cap['id']} has empty domain"

class TestApiContracts:
    """Test that API contracts are defined correctly."""
    
    def test_contracts_file_exists(self):
        """Test that contracts file exists."""
        assert os.path.exists(CONTRACTS_PATH), f"Contracts file not found at {CONTRACTS_PATH}"
    
    def test_contracts_schema_version(self):
        """Test that contracts schema version is correct."""
        with open(CONTRACTS_PATH, 'r') as f:
            contracts = json.load(f)
        assert contracts['schema_version'] == '1.0', f"Expected schema version 1.0, got {contracts['schema_version']}"
    
    def test_contracts_count(self):
        """Test that all expected contracts are defined."""
        with open(CONTRACTS_PATH, 'r') as f:
            contracts = json.load(f)
        
        expected_count = 8
        assert len(contracts['contracts']) == expected_count, f"Expected {expected_count} contracts, got {len(contracts['contracts'])}"
    
    def test_contracts_have_endpoints(self):
        """Test that all contracts have endpoints."""
        with open(CONTRACTS_PATH, 'r') as f:
            contracts = json.load(f)
        
        for contract in contracts['contracts']:
            assert 'endpoint' in contract, f"Contract {contract['id']} has no endpoint"
            assert contract['endpoint'].startswith('POST /api/v1/'), f"Contract {contract['id']} endpoint does not start with POST /api/v1/"
    
    def test_contracts_have_schemas(self):
        """Test that all contracts have input and output schemas."""
        with open(CONTRACTS_PATH, 'r') as f:
            contracts = json.load(f)
        
        for contract in contracts['contracts']:
            assert 'input_schema' in contract, f"Contract {contract['id']} has no input_schema"
            assert 'output_schema' in contract, f"Contract {contract['id']} has no output_schema"
            assert 'properties' in contract['input_schema'], f"Contract {contract['id']} input_schema has no properties"
            assert 'properties' in contract['output_schema'], f"Contract {contract['id']} output_schema has no properties"
    
    def test_contracts_have_required_fields(self):
        """Test that all contracts have required fields in input schemas."""
        with open(CONTRACTS_PATH, 'r') as f:
            contracts = json.load(f)
        
        for contract in contracts['contracts']:
            assert 'required' in contract['input_schema'], f"Contract {contract['id']} input_schema has no required fields"
            assert len(contract['input_schema']['required']) > 0, f"Contract {contract['id']} input_schema has no required fields"

class TestIntegrationConsistency:
    """Test consistency between capability ledger and API contracts."""
    
    def test_ledger_contracts_match(self):
        """Test that capability ledger IDs match contract IDs."""
        with open(LEDGER_PATH, 'r') as f:
            ledger = json.load(f)
        
        with open(CONTRACTS_PATH, 'r') as f:
            contracts = json.load(f)
        
        ledger_ids = {cap['id'] for cap in ledger['capabilities']}
        contract_ids = {contract['id'] for contract in contracts['contracts']}
        
        # All contract IDs should be in ledger
        for contract_id in contract_ids:
            assert contract_id in ledger_ids, f"Contract {contract_id} not found in ledger"
        
        # All ledger ice navigation capabilities should have contracts
        ice_nav_ids = [
            'structure.plate_limit',
            'ice.ridge_pipeline_load',
            'ice.keel_frozen_evolution',
            'ice.lockin_feedback',
            'ice.frazil_grease_flow',
            'navigation.energy_optimal_route',
            'ice.energy_ledger_convergence',
            'structure.plate_limit_maturity'
        ]
        
        for cap_id in ice_nav_ids:
            assert cap_id in contract_ids, f"Capability {cap_id} not found in contracts"
