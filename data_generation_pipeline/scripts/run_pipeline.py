#!/usr/bin/env python3
"""
Data Generation Pipeline Entry Point

Usage:
    python run_pipeline.py                          # Run with default config
    python run_pipeline.py --config custom.yaml     # Run with custom config
    python run_pipeline.py --validate data.jsonl    # Validate existing data
    python run_pipeline.py --excel intents.xlsx     # Load intents from Excel
"""

import argparse
import yaml
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.schema import PipelineConfig
from core.intent_registry import IntentRegistry
from pipeline.orchestrator import PipelineOrchestrator
from pipeline.validator import DataValidator
import json


def load_config(config_path: str) -> PipelineConfig:
    """Load pipeline configuration from YAML"""
    with open(config_path, 'r', encoding='utf-8') as f:
        raw_config = yaml.safe_load(f)
    
    # Map YAML structure to PipelineConfig
    llm_cfg = raw_config.get('llm', {})
    gen_cfg = raw_config.get('generation', {})
    dist_cfg = raw_config.get('distribution', {})
    conc_cfg = raw_config.get('concurrency', {})
    out_cfg = raw_config.get('output', {})
    
    return PipelineConfig(
        api_url=llm_cfg.get('api_url', 'http://localhost:8000/v1/chat/completions'),
        auth_token=llm_cfg.get('auth_token', ''),
        host_header=llm_cfg.get('host_header', ''),
        model_name=llm_cfg.get('model_name', 'qwen2.5-72b'),
        seed_count_per_intent=gen_cfg.get('seed_count_per_intent', 50),
        augmentation_ratio=gen_cfg.get('augmentation_ratio', 1.5),
        noise_ratio=gen_cfg.get('noise_ratio', 0.05),
        single_turn_weight=dist_cfg.get('single_turn_weight', 0.25),
        same_domain_weight=dist_cfg.get('same_domain_weight', 0.20),
        cross_domain_weight=dist_cfg.get('cross_domain_weight', 0.20),
        pattern_shift_weight=dist_cfg.get('pattern_shift_weight', 0.15),
        bilingual_weight=dist_cfg.get('bilingual_weight', 0.10),
        negative_weight=dist_cfg.get('negative_weight', 0.10),
        max_workers=conc_cfg.get('max_workers', 48),
        output_dir=out_cfg.get('directory', 'outputs')
    )


def validate_existing_data(data_path: str):
    """Validate existing JSONL data file"""
    print(f"[Validator] Validating {data_path}...")
    
    validator = DataValidator()
    valid_count = 0
    invalid_count = 0
    error_samples = []
    
    with open(data_path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            try:
                item = json.loads(line.strip())
                if validator.validate(item):
                    valid_count += 1
                else:
                    invalid_count += 1
                    errors = validator.get_validation_errors(item)
                    if len(error_samples) < 5:  # Show first 5 errors
                        error_samples.append((i, errors))
            except json.JSONDecodeError as e:
                invalid_count += 1
                error_samples.append((i, [f"JSON parse error: {e}"]))
    
    total = valid_count + invalid_count
    print(f"\nValidation Results:")
    print(f"  Total samples: {total}")
    print(f"  Valid: {valid_count} ({valid_count/total*100:.1f}%)")
    print(f"  Invalid: {invalid_count} ({invalid_count/total*100:.1f}%)")
    
    if error_samples:
        print(f"\nFirst {len(error_samples)} errors:")
        for line_num, errors in error_samples:
            print(f"  Line {line_num}: {errors}")
    
    return valid_count == total


def main():
    parser = argparse.ArgumentParser(description='Data Generation Pipeline')
    parser.add_argument('--config', type=str, default='config/pipeline_config.yaml',
                       help='Path to pipeline configuration YAML')
    parser.add_argument('--intents', type=str, default='config/intents_def.yaml',
                       help='Path to intents definition YAML')
    parser.add_argument('--excel', type=str, default=None,
                       help='Path to Excel file with intents (alternative to YAML)')
    parser.add_argument('--output', type=str, default=None,
                       help='Output directory (overrides config)')
    parser.add_argument('--validate', type=str, default=None,
                       help='Validate existing JSONL file instead of generating')
    parser.add_argument('--seed', type=int, default=42,
                       help='Random seed for reproducibility')
    
    args = parser.parse_args()
    
    # Set random seed
    import random
    random.seed(args.seed)
    
    # Validation mode
    if args.validate:
        success = validate_existing_data(args.validate)
        sys.exit(0 if success else 1)
    
    # Load configuration
    print(f"[Pipeline] Loading configuration from {args.config}...")
    config = load_config(args.config)
    
    if args.output:
        config.output_dir = args.output
    
    # Load intents
    print(f"[Pipeline] Loading intents from {args.intents}...")
    if args.excel:
        registry = IntentRegistry.from_excel(args.excel)
        # Export to YAML for reference
        registry.export_to_yaml('config/intent_ref.yaml')
        print(f"[Pipeline] Exported intent reference to config/intent_ref.yaml")
    else:
        registry = IntentRegistry.from_yaml(args.intents)
    
    print(f"[Pipeline] Loaded {len(registry.intents)} intents: "
          f"{[i.value for i in registry.intents.keys()]}")
    
    # Run pipeline
    orchestrator = PipelineOrchestrator(config, registry)
    stats = orchestrator.run(output_dir=config.output_dir)
    
    print(f"\n[Pipeline] Successfully completed!")
    print(f"[Pipeline] Statistics saved to {config.output_dir}/stats_report.json")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
