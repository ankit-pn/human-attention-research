"""
Cognitive Load Calculator
=========================
Estimates cognitive load from task parameters based on Cognitive Load Theory
(Sweller, 1988; Sweller, van Merriënboer & Paas, 1998).

Factors considered:
- Intrinsic load: element interactivity, novelty, complexity
- Extraneous load: split-attention, redundancy, presentation quality
- Germane load: schema construction, prior knowledge

Also estimates:
- Time to fatigue (based on Warm, Parasuraman & Matthews, 2008)
- Optimal break timing
- Choice overload risk (Iyengar & Lepper, 2000)
"""

import numpy as np
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class TaskProfile:
    """Profile of a cognitive task."""
    # Intrinsic load factors
    element_interactivity: float  # 0-1: how many elements must be processed simultaneously
    novelty: float  # 0-1: how unfamiliar the task is (1 = completely new)
    complexity: float  # 0-1: inherent complexity
    
    # Extraneous load factors
    split_attention: float  # 0-1: how much attention must be divided across sources
    redundancy: float  # 0-1: unnecessary/redundant information
    presentation_clarity: float  # 0-1: how clear the presentation is (1 = perfect)
    
    # Task parameters
    duration_minutes: float  # Expected task duration in minutes
    target_difficulty: float = 0.5  # Target difficulty level
    
    # User state
    prior_knowledge: float = 0.3  # 0-1: prior familiarity with the material
    fatigue_level: float = 0.0  # 0-1: current fatigue level
    time_on_task: float = 0.0  # Current time spent on task (minutes)


def compute_intrinsic_load(task: TaskProfile) -> float:
    """Compute intrinsic cognitive load."""
    # Element interactivity is the primary driver
    ej = task.element_interactivity
    
    # Novelty increases load (novel material requires more working memory resources)
    nv = task.novelty * (1 - task.prior_knowledge)
    
    # Complexity compounds
    cx = task.complexity
    
    load = 0.4 * ej + 0.3 * nv + 0.3 * cx
    return np.clip(load, 0, 1)


def compute_extraneous_load(task: TaskProfile) -> float:
    """Compute extraneous cognitive load (from poor design/presentation)."""
    if task.presentation_clarity > 0.95:
        return 0.0  # Perfect presentation
    
    # Split-attention penalty
    sa = task.split_attention * 0.4
    
    # Redundancy penalty  
    rd = task.redundancy * 0.3
    
    # Clarity penalty (inverse)
    cp = (1 - task.presentation_clarity) * 0.3
    
    load = sa + rd + cp
    return np.clip(load, 0, 1)


def compute_germane_load(task: TaskProfile) -> float:
    """Compute germane load (productive cognitive effort toward learning)."""
    # Higher prior knowledge means more capacity for germane processing
    base = task.prior_knowledge * 0.5
    
    # Some intrinsic load is necessary for germane processing
    intrinsic = compute_intrinsic_load(task)
    if 0.3 < intrinsic < 0.7:
        base += 0.2  # Sweet spot for learning
    
    # Clarity helps germane processing
    base += task.presentation_clarity * 0.3
    
    return np.clip(base, 0, 1)


def compute_total_load(task: TaskProfile) -> float:
    """Compute total cognitive load (should not exceed ~0.8 for effective work)."""
    intrinsic = compute_intrinsic_load(task)
    extraneous = compute_extraneous_load(task)
    germane = compute_germane_load(task)
    
    total = intrinsic + extraneous + germane
    return np.clip(total, 0, 1)


def estimate_time_to_exhaustion(task: TaskProfile) -> float:
    """Estimate minutes until attention fatigue makes the task unproductive.
    
    Based on vigilance decrement research (Mackworth, 1948) and
    directed attention fatigue (Kaplan, 1995).
    """
    total_load = compute_total_load(task)
    
    # Baseline: most people show vigilance decrement after 15-30 minutes
    # Higher load = faster exhaustion
    base_minutes = 30.0
    
    # Adjust for load
    if total_load > 0.8:
        # Severe overload: exhaustion in ~5-10 minutes
        fatigue_minutes = base_minutes * (1 - total_load) * 3
    elif total_load > 0.6:
        # Moderate load: exhaustion in ~12-20 minutes
        fatigue_minutes = base_minutes * (1 - total_load) * 2
    else:
        # Low load: can sustain 30-45+ minutes
        fatigue_minutes = base_minutes * (1 - total_load) * 2.5
    
    # Adjust for prior fatigue
    fatigue_minutes *= (1 - task.fatigue_level * 0.5)
    
    # Adjust for novelty (novel tasks are more tiring)
    fatigue_minutes *= (1 - task.novelty * 0.3)
    
    return max(3.0, fatigue_minutes)


def choose_overload_risk(n_choices: int, domain_expertise: float = 0.3) -> Tuple[float, str]:
    """Estimate risk of choice overload (Iyengar & Lepper, 2000).
    
    Returns:
        (risk_score, risk_level)
    """
    # Factor 1: number of choices (logarithmic)
    choice_factor = np.log2(n_choices + 1) / np.log2(50)  # Normalized to ~0-1
    
    # Factor 2: domain expertise (buffers against overload)
    expertise_factor = 1 - domain_expertise * 0.6
    
    risk = choice_factor * expertise_factor
    
    if risk > 0.7:
        level = "HIGH — likely decision deferral or abandonment"
    elif risk > 0.4:
        level = "MODERATE — possible analysis paralysis, use progressive disclosure"
    else:
        level = "LOW — manageable choice set"
    
    return np.clip(risk, 0, 1), level


def compute_hicks_law_reaction_time(n_alternatives: int, 
                                     response_time_base: float = 200) -> Tuple[float, str]:
    """Compute expected reaction time using Hick's Law.
    
    RT = a + b * log2(n + 1)
    
    Args:
        n_alternatives: number of equally likely choices
        response_time_base: base reaction time (a) in ms (default: 200ms)
        
    Returns:
        (reaction_time_ms, interpretation)
    """
    a = response_time_base
    b = 150  # Slope constant (empirically derived)
    
    rt = a + b * np.log2(n_alternatives + 1)
    
    if rt > 1000:
        interpretation = f"SLOW ({rt:.0f}ms) — reduce options or use progressive disclosure"
    elif rt > 500:
        interpretation = f"MODERATE ({rt:.0f}ms) — acceptable for complex decisions"
    else:
        interpretation = f"FAST ({rt:.0f}ms) — optimal for quick decisions"
    
    return rt, interpretation


def compute_fitts_law_time(distance: float, width: float) -> Tuple[float, str]:
    """Compute time to acquire a target using Fitts' Law.
    
    MT = a + b * log2(2 * D / W)
    
    Args:
        distance: distance from starting point to target (pixels)
        width: size of the target in the direction of movement (pixels)
        
    Returns:
        (movement_time_ms, interpretation)
    """
    a = 100  # ms (device-dependent)
    b = 200  # ms/bit
    
    id = np.log2(2 * distance / width + 1)  # Index of difficulty (Shannon formulation)
    mt = a + b * id
    
    if id < 2:
        interpretation = f"Very easy — MT = {mt:.0f}ms"
    elif id < 4:
        interpretation = f"Easy — MT = {mt:.0f}ms"
    elif id < 6:
        interpretation = f"Moderate — MT = {mt:.0f}ms"
    else:
        interpretation = f"Difficult — MT = {mt:.0f}ms, consider larger target"
    
    return mt, interpretation


def suggest_optimizations(task: TaskProfile) -> list:
    """Suggest optimizations based on cognitive load analysis."""
    suggestions = []
    intrinsic = compute_intrinsic_load(task)
    extraneous = compute_extraneous_load(task)
    total = compute_total_load(task)
    fatigue = estimate_time_to_exhaustion(task)
    
    if intrinsic > 0.6:
        suggestions.append("HIGH INTRINSIC LOAD: Break content into smaller chunks. "
                          "Reduce element interactivity by presenting one concept at a time.")
    
    if extraneous > 0.4:
        if task.split_attention > 0.5:
            suggestions.append("SPLIT-ATTENTION EFFECT: Integrate text and diagrams. "
                              "Don't make users divide attention between separate sources.")
        if task.redundancy > 0.4:
            suggestions.append("REDUNDANCY: Remove redundant information. "
                              "Each extra element increases interaction cost.")
        if task.presentation_clarity < 0.6:
            suggestions.append("CLARITY: Improve presentation clarity. "
                              "Clear hierarchy, consistent layout, generous white space.")
    
    if total > 0.7:
        suggestions.append(f"OVERLOAD ({total:.0%}): Total load exceeds recommended threshold. "
                          f"Expected fatigue in ~{fatigue:.0f} minutes. "
                          f"Plan breaks at {max(5, fatigue // 2):.0f}-minute intervals.")
    
    if task.duration_minutes > fatigue:
        suggestions.append(f"DURATION ALERT: Task ({task.duration_minutes} min) exceeds "
                          f"sustainable focus ({fatigue:.0f} min). Break the task into "
                          f"{int(np.ceil(task.duration_minutes / fatigue))} sessions with breaks.")
    
    if not suggestions:
        suggestions.append("Task profile is within optimal cognitive load range.")
    
    return suggestions


def demo():
    """Run comprehensive demo comparing high vs low cognitive load scenarios."""
    print("=" * 70)
    print("COGNITIVE LOAD CALCULATOR — Demo")
    print("=" * 70)
    
    # Scenario 1: Well-designed learning task
    good_task = TaskProfile(
        element_interactivity=0.3,
        novelty=0.4,
        complexity=0.3,
        split_attention=0.1,
        redundancy=0.1,
        presentation_clarity=0.9,
        duration_minutes=30,
        prior_knowledge=0.4,
    )
    
    # Scenario 2: Poorly designed, information-dense interface
    bad_task = TaskProfile(
        element_interactivity=0.8,
        novelty=0.7,
        complexity=0.7,
        split_attention=0.7,
        redundancy=0.5,
        presentation_clarity=0.3,
        duration_minutes=45,
        prior_knowledge=0.2,
    )
    
    scenarios = [
        ("✅ WELL-DESIGNED TASK (low extraneous load)", good_task),
        ("❌ POORLY DESIGNED TASK (high extraneous load)", bad_task),
    ]
    
    for label, task in scenarios:
        print(f"\n{'─' * 70}")
        print(f"  {label}")
        print(f"{'─' * 70}")
        
        intrinsic = compute_intrinsic_load(task)
        extraneous = compute_extraneous_load(task)
        germane = compute_germane_load(task)
        total = compute_total_load(task)
        fatigue = estimate_time_to_exhaustion(task)
        
        print(f"  Intrinsic load:  {intrinsic:.0%}  "
              f"(element interactivity={task.element_interactivity:.0%}, "
              f"novelty={task.novelty:.0%})")
        print(f"  Extraneous load: {extraneous:.0%}  "
              f"(split-attention={task.split_attention:.0%}, "
              f"clarity={task.presentation_clarity:.0%})")
        print(f"  Germane load:    {germane:.0%}")
        print(f"  ─────────────────────────────────────")
        print(f"  TOTAL LOAD:      {total:.0%}")
        print(f"  Estimated focus: {fatigue:.0f} minutes before exhaustion")
        
        print(f"\n  → Optimizations:")
        for s in suggest_optimizations(task):
            print(f"    • {s}")
    
    # Choice overload demo
    print(f"\n{'=' * 70}")
    print("CHOICE OVERLOAD — Hick's Law & Choice Set Size")
    print('=' * 70)
    
    for n in [2, 5, 7, 12, 24, 50]:
        rt, interp = compute_hicks_law_reaction_time(n)
        risk, level = choose_overload_risk(n, domain_expertise=0.3)
        print(f"  {n:2d} choices → RT={rt:5.0f}ms | "
              f"Overload risk: {risk:.0%} ({level[:12]}...)")
    
    # Fitts' Law demo
    print(f"\n{'=' * 70}")
    print("FITTS' LAW — Target Acquisition Time")
    print('=' * 70)
    
    examples = [
        ("Tiny button (24px, 200px away)", 200, 24),
        ("Standard button (48px, 200px away)", 200, 48),
        ("Large CTA (64px, 150px away)", 150, 64),
        ("Edge/corner target (infinite width)", 200, 2000),
    ]
    
    for label, dist, width in examples:
        mt, interp = compute_fitts_law_time(dist, width)
        print(f"  {label:45s} → {interp}")


if __name__ == "__main__":
    demo()
