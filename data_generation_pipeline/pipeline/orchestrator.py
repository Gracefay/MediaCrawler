# Pipeline Orchestrator
import json
import hashlib
import random
from pathlib import Path
from typing import List, Dict, Optional, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from ..core.schema import PipelineConfig, IntentLabel, TurnData, ConversationData
from ..core.intent_registry import IntentRegistry
from ..core.seed_pool import SeedPool
from ..core.llm_client import QwenLLMClient
from ..generators.single_turn import SingleTurnGenerator
from ..generators.multi_turn import (
    SameDomainGenerator, CrossDomainGenerator, 
    OmissionPronounGenerator, ConflictGenerator, NegativeGenerator
)
from ..generators.multi_turn.bilingual import BilingualGenerator
from ..augmentation import ColloquialAugmenter, SemanticPerturber, LabelNoiseInjector
from .formatter import DataFormatter
from .validator import DataValidator

class PipelineOrchestrator:
    """Main controller for the data generation pipeline"""
    
    def __init__(self, config: PipelineConfig, registry: IntentRegistry):
        self.config = config
        self.registry = registry
        self.seed_pool = SeedPool()
        
        # Initialize LLM client
        llm_config = {
            'api_url': config.api_url,
            'auth_token': config.auth_token,
            'host_header': config.host_header,
            'model_name': config.model_name,
            'max_workers': config.max_workers
        }
        self.llm_client = QwenLLMClient(llm_config)
        
        # Initialize generators
        self.single_gen = SingleTurnGenerator(registry, self.llm_client)
        self.same_domain_gen = SameDomainGenerator(registry, self.llm_client)
        self.cross_domain_gen = CrossDomainGenerator(registry, self.llm_client)
        self.omission_gen = OmissionPronounGenerator(registry, self.llm_client)
        self.bilingual_gen = BilingualGenerator(registry, self.llm_client)
        self.conflict_gen = ConflictGenerator(registry, self.llm_client)
        self.negative_gen = NegativeGenerator(registry, self.llm_client)
        
        # Initialize augmenters
        self.colloquial_aug = ColloquialAugmenter()
        self.semantic_perturb = SemanticPerturber()
        self.label_noise = LabelNoiseInjector(config.noise_ratio)
        
        # Formatter and validator
        self.formatter = DataFormatter()
        self.validator = DataValidator()
        
        # Results storage
        self.all_single_turns: List[TurnData] = []
        self.all_conversations: List[ConversationData] = []
    
    def run(self, output_dir: str = "outputs"):
        """Execute the full pipeline"""
        print(f"[Pipeline] Starting data generation pipeline...")
        print(f"[Pipeline] Configuration: {self.config.dict()}")
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Step 1: Generate seed data (single-turn)
        print("\n[Step 1] Generating seed data...")
        self._generate_seeds()
        
        # Step 2: Apply augmentation to seeds
        print("\n[Step 2] Applying augmentation...")
        self._augment_seeds()
        
        # Step 3: Generate multi-turn conversations from seeds
        print("\n[Step 3] Generating multi-turn conversations...")
        self._generate_multi_turn()
        
        # Step 4: Format and validate all data
        print("\n[Step 4] Formatting and validating...")
        formatted_data = self._format_all_data()
        
        # Step 5: Save outputs
        print("\n[Step 5] Saving outputs...")
        self._save_outputs(formatted_data, output_path)
        
        # Step 6: Generate statistics
        print("\n[Step 6] Generating statistics...")
        stats = self._generate_stats(formatted_data)
        
        print(f"\n[Pipeline] Completed! Output saved to {output_path}")
        return stats
    
    def _generate_seeds(self):
        """Generate seed data for all intents"""
        counts = {
            intent.value: self.config.seed_count_per_intent 
            for intent in IntentLabel
        }
        
        seeds = self.single_gen.generate_all_seeds(counts, use_llm=True)
        self.all_single_turns.extend(seeds)
        
        # Add to seed pool
        for seed in seeds:
            self.seed_pool.add_seed(seed)
        
        print(f"  Generated {len(seeds)} seed samples")
    
    def _augment_seeds(self):
        """Apply colloquial and semantic augmentation to seeds"""
        original_count = len(self.all_single_turns)
        
        # Colloquial augmentation
        augmented_colloquial = self.colloquial_aug.augment_batch(
            self.all_single_turns, 
            intensity=0.7, 
            ratio=self.config.augmentation_ratio
        )
        
        # Semantic perturbation
        augmented_semantic = self.semantic_perturb.perturb_batch(
            self.all_single_turns,
            intensity=0.5,
            ratio=self.config.augmentation_ratio * 0.5
        )
        
        # Combine (avoiding duplicates)
        seen_queries = set(t.query for t in self.all_single_turns)
        
        for t in augmented_colloquial:
            if t.query not in seen_queries:
                self.all_single_turns.append(t)
                seen_queries.add(t.query)
        
        for t in augmented_semantic:
            if t.query not in seen_queries:
                self.all_single_turns.append(t)
                seen_queries.add(t.query)
        
        print(f"  Augmented from {original_count} to {len(self.all_single_turns)} samples")
    
    def _generate_multi_turn(self):
        """Generate various types of multi-turn conversations"""
        
        # Calculate target counts based on weights
        total_target = int(len(self.all_single_turns) * 0.8)  # 80% of single-turn count
        
        weights = {
            'same_domain': self.config.same_domain_weight,
            'cross_domain': self.config.cross_domain_weight,
            'omission': self.config.pattern_shift_weight,
            'bilingual': self.config.bilingual_weight,
            'conflict': 0.1,  # Fixed ratio
            'negative': self.config.negative_weight
        }
        
        # Normalize weights
        total_weight = sum(weights.values())
        weights = {k: v / total_weight for k, v in weights.items()}
        
        # Generate each type
        same_domain_count = int(total_target * weights['same_domain'])
        cross_domain_count = int(total_target * weights['cross_domain'])
        omission_count = int(total_target * weights['omission'])
        bilingual_count = int(total_target * weights['bilingual'])
        conflict_count = int(total_target * weights['conflict'])
        negative_count = int(total_target * weights['negative'])
        
        print(f"  Target counts: same_domain={same_domain_count}, cross_domain={cross_domain_count}, "
              f"omission={omission_count}, bilingual={bilingual_count}, "
              f"conflict={conflict_count}, negative={negative_count}")
        
        # Same domain conversations
        for intent in list(IntentLabel)[:5]:  # Top 5 intents
            convs = self.same_domain_gen.generate_batch(intent, same_domain_count // 5)
            self.all_conversations.extend(convs)
        
        # Cross domain conversations
        convs = self.cross_domain_gen.generate_batch(cross_domain_count)
        self.all_conversations.extend(convs)
        
        # Pattern shift (omission/pronoun with sudden change)
        convs = self.omission_gen.generate_batch(omission_count)
        self.all_conversations.extend(convs)
        
        # Bilingual conversations
        convs = self.bilingual_gen.generate_batch(bilingual_count)
        self.all_conversations.extend(convs)
        
        # Conflict samples (mostly single-turn)
        conflict_convs = self.conflict_gen.generate_batch(conflict_count)
        self.all_conversations.extend(conflict_convs)
        
        # Negative samples
        negative_convs = self.negative_gen.generate_batch(negative_count)
        self.all_conversations.extend(negative_convs)
        
        print(f"  Generated {len(self.all_conversations)} multi-turn conversations")
    
    def _format_all_data(self) -> List[Dict]:
        """Format all data for output"""
        formatted = []
        
        # Format single-turn as conversations with 1 turn
        for turn in self.all_single_turns:
            conv = self.formatter.turn_to_conversation(turn)
            formatted.append(conv)
        
        # Format multi-turn conversations
        for conv in self.all_conversations:
            formatted_conv = self.formatter.format_conversation(conv)
            formatted.append(formatted_conv)
        
        # Validate all
        valid_data = []
        for item in formatted:
            if self.validator.validate(item):
                valid_data.append(item)
            else:
                print(f"  Invalid sample filtered: {item.get('history', [[]])[0][0][:30]}...")
        
        print(f"  Validated {len(valid_data)} samples")
        return valid_data
    
    def _save_outputs(self, data: List[Dict], output_path: Path):
        """Save all output files"""
        
        # 1. train_seed.jsonl - seed data only
        seed_data = [d for d in data if len(d['history']) == 1]
        seed_file = output_path / "train_seed.jsonl"
        with open(seed_file, 'w', encoding='utf-8') as f:
            for item in seed_data:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
        print(f"  Saved {len(seed_data)} seed samples to {seed_file}")
        
        # 2. train_final.jsonl - all data
        final_file = output_path / "train_final.jsonl"
        with open(final_file, 'w', encoding='utf-8') as f:
            for item in data:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
        print(f"  Saved {len(data)} total samples to {final_file}")
        
        # 3. asr.txt - for audio synthesis
        asr_file = output_path / "asr.txt"
        with open(asr_file, 'w', encoding='utf-8') as f:
            for item in data:
                qa_id = item['qaId']
                for i, (query, label) in enumerate(item['history']):
                    # Multi-turn: add _i suffix
                    if len(item['history']) > 1:
                        key = f"{qa_id}_{i}"
                    else:
                        key = qa_id
                    f.write(f"{key}\t{query}\n")
        print(f"  Saved ASR text to {asr_file}")
    
    def _generate_stats(self, data: List[Dict]) -> Dict:
        """Generate statistics report"""
        stats = {
            'total_samples': len(data),
            'single_turn': 0,
            'multi_turn': 0,
            'total_turns': 0,
            'by_category': {},
            'by_intent': {},
            'avg_turns_per_conversation': 0,
            'generated_at': datetime.now().isoformat()
        }
        
        intent_counts = {}
        
        for item in data:
            turns = len(item['history'])
            stats['total_turns'] += turns
            
            if turns == 1:
                stats['single_turn'] += 1
            else:
                stats['multi_turn'] += 1
            
            # Count by category (based on turn pattern)
            category = self._categorize_conversation(item)
            stats['by_category'][category] = stats['by_category'].get(category, 0) + 1
            
            # Count by intent (last turn's intent)
            last_label = item['history'][-1][1]
            intent = last_label.replace('<label>', '').replace('</label>', '')
            intent_counts[intent] = intent_counts.get(intent, 0) + 1
        
        stats['by_intent'] = intent_counts
        stats['avg_turns_per_conversation'] = stats['total_turns'] / len(data) if data else 0
        
        # Save stats
        output_path = Path(self.config.output_dir)
        stats_file = output_path / "stats_report.json"
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)
        
        print(f"\nStatistics:")
        print(f"  Total samples: {stats['total_samples']}")
        print(f"  Single-turn: {stats['single_turn']}")
        print(f"  Multi-turn: {stats['multi_turn']}")
        print(f"  Avg turns: {stats['avg_turns_per_conversation']:.2f}")
        print(f"  By category: {stats['by_category']}")
        print(f"  By intent: {stats['by_intent']}")
        
        return stats
    
    def _categorize_conversation(self, item: Dict) -> str:
        """Categorize conversation by its pattern"""
        history = item['history']
        if len(history) == 1:
            return 'single_turn'
        
        labels = [h[1].replace('<label>', '').replace('</label>', '') for h in history]
        
        # Check patterns
        unique_labels = set(labels)
        if len(unique_labels) == 1:
            return 'same_domain'
        
        if labels[0] == labels[-1] and len(unique_labels) > 1:
            return 'cross_domain_return'
        
        # Check for pattern shift (consecutive same then different)
        consecutive_same = 1
        max_consecutive = 1
        for i in range(1, len(labels)):
            if labels[i] == labels[i-1]:
                consecutive_same += 1
                max_consecutive = max(max_consecutive, consecutive_same)
            else:
                consecutive_same = 1
        
        if max_consecutive >= 3 and labels[-1] != labels[-2]:
            return 'pattern_shift'
        
        if len(unique_labels) > 2:
            return 'cross_domain'
        
        return 'mixed'
