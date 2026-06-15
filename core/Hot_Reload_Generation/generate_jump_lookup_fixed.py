"""
Generate static lookup table with FIXED formula
Removes the problematic coverage rate c_k and uses absolute node collection

Key change:
OLD: β = α·ζ · s^γ · log_term · 1/(1+c_k)^ρ  where c_k = N_k/B_k
NEW: β = α·ζ · s^γ · log_term · 1/(1+N_collected/τ)^ρ  where τ is characteristic scale
"""

import json
import math
from typing import List, Dict
from datetime import datetime


class JumpLookupGeneratorFixed:
    """Generate static lookup table with corrected saturation formula"""
    
    def __init__(self):
        # Core hyperparameters
        self.α = 1.2          # Global scale (increased for stronger signal)
        self.γ = 2.0          # Score amplification (increased for differentiation)
        self.ρ = 0.8          # Saturation intensity (reduced for gentler saturation)
        
        # Group scaling parameters
        self.p = 1.0
        self.r = 0.5  
        self.n_ref = 5
        self.ζ_min = 0.5
        self.ζ_max = 1.0
        
        # NEW: Characteristic scale for saturation
        self.τ = 15           # Nodes collected before significant saturation
        
        # Constraints
        self.J_max = 3        # Max jumps per keyword
        self.q_thresh = 0.5   # Quality threshold (increased for easier satisfaction)
        
        # Assume average nodes per jump
        self.nodes_per_jump = 5  # Estimate: each jump collects ~5 nodes
    
    def generate_all_combinations(self) -> List[List[int]]:
        """
        Generate all valid score combinations
        Rules:
        1. List size varies from 1 to 10
        2. If size = 1: Must be [7]
        3. If size >= 2: Must have EXACTLY 2 sevens
        4. Scores must be non-increasing
        """
        combinations = []
        
        # Size 1: Only [7]
        combinations.append([7])
        
        # Size 2 to 10: Exactly 2 sevens, then non-increasing from 1-6
        for size in range(2, 11):
            remaining_size = size - 2
            
            if remaining_size == 0:
                combinations.append([7, 7])
            else:
                for seq in self._generate_sequences(remaining_size, 6, 1):
                    combo = [7, 7] + list(seq)
                    combinations.append(combo)
        
        return combinations
    
    def _generate_sequences(self, length: int, max_val: int, min_val: int):
        """Generate non-increasing sequences"""
        if length == 0:
            yield []
            return
        
        for val in range(max_val, min_val - 1, -1):
            for rest in self._generate_sequences(length - 1, val, min_val):
                yield [val] + rest
    
    def calculate_group_scaler(self, scores: List[int]) -> float:
        """Calculate ζ group scaler"""
        n = len(scores)
        S_total = sum(scores)
        μ = S_total / (7 * n)
        
        log_term = (math.log(1 + n) / math.log(1 + self.n_ref)) ** self.r
        ζ = (μ ** self.p) * log_term
        
        return max(self.ζ_min, min(self.ζ_max, ζ))
    
    def calculate_beta_new(self, hop: int, sk: float, ζ: float, N_collected: int) -> float:
        """
        Calculate single hop increment with NEW formula
        
        β = α·ζ · s^γ · log_term · 1/(1+N_collected/τ)^ρ
        """
        α_prime = self.α * ζ
        
        # Log normalization term
        log_sum = sum(math.log(1 + i) for i in range(1, self.J_max + 1))
        log_term = math.log(1 + hop) / log_sum if log_sum > 0 else 0
        
        # NEW saturation term based on absolute collection
        saturation = 1 / ((1 + N_collected/self.τ) ** self.ρ)
        
        return α_prime * (sk ** self.γ) * log_term * saturation
    
    def calculate_quality_new(self, J: int, sk: float, ζ: float) -> float:
        """
        Calculate quality with NEW formula
        Assumes N_collected = J × nodes_per_jump
        """
        if J == 0:
            return 1.0
        
        λ = 0
        for hop in range(1, J + 1):
            # Estimate nodes collected up to this hop
            N_collected = (hop - 1) * self.nodes_per_jump
            β = self.calculate_beta_new(hop, sk, ζ, N_collected)
            λ += β
        
        return max(0, 1 - λ)
    
    def calculate_optimal_jumps(self, scores: List[int]) -> List[int]:
        """
        Calculate optimal jump distribution with NEW formula
        Now budget-independent!
        """
        n = len(scores)
        ζ = self.calculate_group_scaler(scores)
        
        # Normalize scores
        normalized = [s / 7.0 for s in scores]
        
        # Calculate jumps for each keyword
        jumps = []
        
        for i, score in enumerate(scores):
            sk = normalized[i]
            
            # Find optimal J (now independent of budget!)
            best_J = 0
            for J in range(1, self.J_max + 1):
                Q = self.calculate_quality_new(J, sk, ζ)
                if Q <= self.q_thresh:
                    best_J = J
                    break
            
            # If no J satisfies threshold, use max based on score
            if best_J == 0:
                if score >= 6:
                    best_J = 3
                elif score >= 4:
                    best_J = 2
                else:
                    best_J = 1
            
            jumps.append(best_J)
        
        return jumps
    
    def generate_lookup_table(self) -> Dict[str, str]:
        """Generate complete lookup table with fixed formula"""
        print("Generating jump lookup table with FIXED formula...")
        print(f"Parameters: α={self.α}, γ={self.γ}, ρ={self.ρ}, τ={self.τ}")
        print(f"Quality threshold: {self.q_thresh}, Max jumps: {self.J_max}")
        
        combinations = self.generate_all_combinations()
        print(f"Total combinations: {len(combinations)}")
        
        lookup = {}
        
        for i, scores in enumerate(combinations):
            if i % 100 == 0:
                print(f"Processing {i}/{len(combinations)}...")
            
            # Calculate optimal jumps
            jumps = self.calculate_optimal_jumps(scores)
            
            # Create string keys
            score_key = json.dumps(scores)
            jump_value = json.dumps(jumps)
            
            lookup[score_key] = jump_value
        
        print(f"Generated {len(lookup)} mappings")
        return lookup
    
    def analyze_lookup_table(self, lookup: Dict[str, str]) -> Dict:
        """Analyze the jump distribution patterns"""
        import json
        
        all_jumps = []
        total_jumps_per_combo = []
        jump_patterns = {}
        
        for score_str, jump_str in lookup.items():
            scores = json.loads(score_str)
            jumps = json.loads(jump_str)
            
            all_jumps.extend(jumps)
            total_jumps_per_combo.append(sum(jumps))
            
            # Track patterns for different score levels
            pattern_key = f"size_{len(scores)}"
            if pattern_key not in jump_patterns:
                jump_patterns[pattern_key] = []
            jump_patterns[pattern_key].append(jumps)
        
        # Count jump value frequencies
        jump_counts = {}
        for j in all_jumps:
            jump_counts[j] = jump_counts.get(j, 0) + 1
        
        import numpy as np
        
        analysis = {
            "total_combinations": len(lookup),
            "jump_value_distribution": jump_counts,
            "avg_jumps_per_keyword": np.mean(all_jumps),
            "std_jumps_per_keyword": np.std(all_jumps),
            "avg_total_jumps_per_combo": np.mean(total_jumps_per_combo),
            "max_total_jumps": max(total_jumps_per_combo),
            "min_total_jumps": min(total_jumps_per_combo),
            "patterns_by_size": {k: len(v) for k, v in jump_patterns.items()}
        }
        
        return analysis
    
    def save_as_python_module(self, lookup: Dict[str, str], filename: str = "jump_lookup_table_fixed.py"):
        """Save lookup table as importable Python module"""
        filepath = f"/Users/jieye/Memory/container/core/Hot_Reload_Generation/{filename}"
        
        with open(filepath, 'w') as f:
            f.write('"""')
            f.write('\nPre-computed jump allocation lookup table (FIXED FORMULA)\n')
            f.write('Generated on: ' + datetime.now().isoformat() + '\n')
            f.write(f'Total entries: {len(lookup)}\n')
            f.write(f'Parameters: α={self.α}, γ={self.γ}, ρ={self.ρ}, τ={self.τ}, q_thresh={self.q_thresh}\n')
            f.write('\nKey improvement: Removed budget dependency, using absolute saturation\n')
            f.write('"""\n\n')
            f.write('# Static lookup table: score combination -> jump distribution\n')
            f.write('JUMP_LOOKUP_FIXED = {\n')
            
            for i, (scores, jumps) in enumerate(lookup.items()):
                if i < len(lookup) - 1:
                    f.write(f'    {repr(scores)}: {repr(jumps)},\n')
                else:
                    f.write(f'    {repr(scores)}: {repr(jumps)}\n')
            
            f.write('}\n')
        
        print(f"Saved to {filepath}")
        return filepath


def main():
    """Generate and save the fixed jump lookup table"""
    print("=" * 80)
    print("Jump Lookup Table Generator (FIXED FORMULA)")
    print("=" * 80)
    
    generator = JumpLookupGeneratorFixed()
    
    # Generate lookup table
    start = datetime.now()
    lookup = generator.generate_lookup_table()
    duration = (datetime.now() - start).total_seconds()
    
    print(f"\nGeneration time: {duration:.2f} seconds")
    
    # Analyze
    print("\n" + "=" * 80)
    print("Analysis")
    print("=" * 80)
    
    analysis = generator.analyze_lookup_table(lookup)
    
    print(f"Total combinations: {analysis['total_combinations']}")
    print(f"Average jumps per keyword: {analysis['avg_jumps_per_keyword']:.2f} ± {analysis['std_jumps_per_keyword']:.2f}")
    print(f"Average total jumps per combination: {analysis['avg_total_jumps_per_combo']:.2f}")
    print(f"Jump range: {analysis['min_total_jumps']}-{analysis['max_total_jumps']}")
    
    print("\nJump value distribution (should be more varied now):")
    for jump_val in sorted(analysis['jump_value_distribution'].keys()):
        count = analysis['jump_value_distribution'][jump_val]
        pct = (count / sum(analysis['jump_value_distribution'].values())) * 100
        print(f"  {jump_val} jumps: {count} occurrences ({pct:.1f}%)")
    
    # Save
    filepath = generator.save_as_python_module(lookup)
    
    # Show examples
    print("\n" + "=" * 80)
    print("Example Mappings")
    print("=" * 80)
    
    examples = [
        [7, 7, 6, 6, 6, 6, 6, 6, 6, 6],  # Best case
        [7, 7, 1, 1, 1, 1, 1, 1, 1, 1],  # Worst case
        [7, 7, 5, 4, 4, 3, 3, 2, 2, 1],  # Typical case
        [7, 7, 6, 5, 4, 3, 2, 1],        # Another typical
        [7, 7],                          # Minimal
        [7],                             # Single
    ]
    
    for scores in examples:
        score_key = json.dumps(scores)
        if score_key in lookup:
            jumps = json.loads(lookup[score_key])
            print(f"\nScores: {scores}")
            print(f"Jumps:  {jumps}")
            print(f"Total:  {sum(jumps)} jumps")
    
    print("\n" + "=" * 80)
    print("Complete! Fixed formula lookup table saved.")
    print("=" * 80)


if __name__ == "__main__":
    main()