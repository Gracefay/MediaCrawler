# Intent Registry and Template Engine
import yaml
import pandas as pd
from typing import Dict, List, Optional, Any
from pathlib import Path
import re
import random
from .schema import IntentDefinition, IntentLabel

class IntentRegistry:
    def __init__(self):
        self.intents: Dict[IntentLabel, IntentDefinition] = {}
    
    @classmethod
    def from_yaml(cls, yaml_path: str) -> 'IntentRegistry':
        """Load intents from YAML configuration"""
        registry = cls()
        with open(yaml_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        for intent_data in data.get('intents', []):
            name = IntentLabel(intent_data['name'])
            definition = IntentDefinition(
                name=name,
                description=intent_data.get('description', ''),
                slots=intent_data.get('slots', {}),
                templates=intent_data.get('templates', []),
                examples=intent_data.get('examples', [])
            )
            registry.intents[name] = definition
        
        return registry
    
    @classmethod
    def from_excel(cls, excel_path: str, sheet_name: Optional[str] = None) -> 'IntentRegistry':
        """
        Load intents from Excel file.
        Expected format:
        - Column '模块' (module): e.g., "座椅通风"
        - Column '话术' (utterance): e.g., "{前排|第一排|后排}座椅通风调到{X挡}"
        - Column '意图' (intent): e.g., "CarControl"
        - Additional columns can define slot values
        """
        registry = cls()
        df = pd.read_excel(excel_path, sheet_name=sheet_name)
        
        # Group by intent and module
        intent_templates: Dict[str, Dict[str, List[str]]] = {}
        
        for _, row in df.iterrows():
            module = row.get('模块', 'default')
            utterance = row.get('话术', '')
            intent_name = row.get('意图', 'Other')
            
            if not utterance:
                continue
            
            if intent_name not in intent_templates:
                intent_templates[intent_name] = {}
            if module not in intent_templates[intent_name]:
                intent_templates[intent_name][module] = []
            
            intent_templates[intent_name][module].append(utterance)
        
        # Convert to IntentDefinition objects
        for intent_str, modules in intent_templates.items():
            try:
                name = IntentLabel(intent_str)
            except ValueError:
                name = IntentLabel.Other
            
            # Extract slots from templates
            slots = {}
            all_templates = []
            for module, templates in modules.items():
                all_templates.extend(templates)
                for template in templates:
                    # Extract slot patterns like {slot1|slot2|slot3}
                    slot_matches = re.findall(r'\{([^}]+)\}', template)
                    for match in slot_matches:
                        options = match.split('|')
                        slot_name = f"slot_{len(slots)}"
                        slots[slot_name] = options
            
            definition = IntentDefinition(
                name=name,
                description=f"Auto-loaded from Excel: {intent_str}",
                slots=slots,
                templates=all_templates,
                examples=[]
            )
            registry.intents[name] = definition
        
        return registry
    
    def get_intent(self, name: IntentLabel) -> Optional[IntentDefinition]:
        return self.intents.get(name)
    
    def get_all_intents(self) -> List[IntentDefinition]:
        return list(self.intents.values())
    
    def generate_slot_filled_template(self, intent_name: IntentLabel, template_idx: Optional[int] = None) -> Optional[str]:
        """Fill slots in a template with random values"""
        intent = self.get_intent(intent_name)
        if not intent or not intent.templates:
            return None
        
        template = intent.templates[template_idx] if template_idx is not None else random.choice(intent.templates)
        
        # Find all slot patterns
        def replace_slot(match):
            options = match.group(1).split('|')
            return random.choice(options)
        
        filled = re.sub(r'\{([^}]+)\}', replace_slot, template)
        return filled
    
    def export_to_yaml(self, output_path: str):
        """Export current registry to YAML format"""
        data = {'intents': []}
        for intent in self.intents.values():
            data['intents'].append({
                'name': intent.name.value,
                'description': intent.description,
                'slots': intent.slots,
                'templates': intent.templates,
                'examples': intent.examples
            })
        
        with open(output_path, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
