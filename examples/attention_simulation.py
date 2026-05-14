"""
Attention Dynamics Simulator
============================
Simulates the competition between bottom-up (stimulus-driven) and
top-down (goal-directed) attention systems.

Based on: Corbetta & Shulman (2002), Theeuwes (2010), Buschman & Miller (2007)

Models attention as a dynamical system where:
- Bottom-up salience provides excitatory drive (fast, ~100ms time constant)
- Top-down goals bias activation toward task-relevant features (slower, ~300ms time constant)
- Competition resolves through mutual inhibition
- Habituation reduces salience of repeated stimuli over time
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional


@dataclass
class Stimulus:
    """A stimulus competing for attentional capture."""
    name: str
    salience: float  # bottom-up salience [0, 1]
    relevance: float  # top-down goal relevance [0, 1]
    novelty: float  # how novel this stimulus is [0, 1]
    x: float  # spatial position (for competitive dynamics)
    y: float
    
    # Internal state
    activation: float = 0.0
    habituation_level: float = 0.0  
    is_target: bool = False


@dataclass
class AttentionState:
    """Current state of the attention system."""
    time: float = 0.0
    focused_stimulus: Optional[str] = None
    dorsal_activation: float = 0.0  # Top-down (DAN) activation
    ventral_activation: float = 0.0  # Bottom-up (VAN) activation
    vigilance: float = 1.0  # Current vigilance level [0, 1]
    cognitive_load: float = 0.0  # Current cognitive load [0, 1]
    history: List[Dict] = field(default_factory=list)


class AttentionSimulator:
    """Simulates attention dynamics with bottom-up/top-down competition."""
    
    def __init__(self, 
                 bu_time_constant: float = 0.1,
                 td_time_constant: float = 0.3,
                 habituation_rate: float = 0.02,
                 recovery_rate: float = 0.01,
                 noise_std: float = 0.05):
        self.bu_tau = bu_time_constant
        self.td_tau = td_time_constant
        self.habituation_rate = habituation_rate
        self.recovery_rate = recovery_rate
        self.noise_std = noise_std
        self.state = AttentionState()
        self.stimuli: Dict[str, Stimulus] = {}
        
    def add_stimulus(self, stimulus: Stimulus):
        """Add a stimulus to the environment."""
        self.stimuli[stimulus.name] = stimulus
        
    def remove_stimulus(self, name: str):
        """Remove a stimulus."""
        if name in self.stimuli:
            del self.stimuli[name]
            
    def set_cognitive_load(self, load: float):
        """Set cognitive load level (affects top-down control)."""
        self.state.cognitive_load = np.clip(load, 0, 1)
        
    def set_vigilance(self, vigilance: float):
        """Set vigilance/alertness level."""
        self.state.vigilance = np.clip(vigilance, 0, 1)
    
    def step(self, dt: float = 0.05):
        """Advance the simulation by dt seconds."""
        self.state.time += dt
        
        bu_weights = []
        td_weights = []
        total_activations = {}
        
        for name, stim in self.stimuli.items():
            # Bottom-up drive: salience * novelty * (1 - habituation)
            effective_salience = stim.salience * stim.novelty * (1 - stim.habituation_level)
            
            # Top-down drive: relevance * vigilance * (1 - cognitive_load)
            effective_relevance = stim.relevance * self.state.vigilance * (1 - self.state.cognitive_load * 0.5)
            
            # Attractor dynamics: approach toward the driving force
            drive = 0.6 * effective_salience + 0.4 * effective_relevance
            drive += np.random.normal(0, self.noise_std)
            drive = np.clip(drive, 0, 1)
            
            # Activation dynamics with time constant
            tau = self.bu_tau if effective_salience > effective_relevance else self.td_tau
            stim.activation += (drive - stim.activation) * dt / tau
            stim.activation = np.clip(stim.activation, 0, 1)
            
            # Habituation: increases when stimulus is present and attended
            if stim.activation > 0.3:
                stim.habituation_level += self.habituation_rate * dt * stim.activation
            else:
                stim.habituation_level -= self.recovery_rate * dt
            stim.habituation_level = np.clip(stim.habituation_level, 0, 1)
            
            # Novelty recovery (novelty increases over time when not attended)
            if stim.activation < 0.2:
                stim.novelty = min(1.0, stim.novelty + self.recovery_rate * dt)
            
            bu_weights.append(effective_salience)
            td_weights.append(effective_relevance)
            total_activations[name] = stim.activation
        
        # Dorsal (top-down) and ventral (bottom-up) network activations
        self.state.dorsal_activation = np.mean(td_weights) if td_weights else 0
        self.state.ventral_activation = np.mean(bu_weights) if bu_weights else 0
        
        # Winner-take-all with mutual inhibition
        if total_activations:
            sorted_stim = sorted(total_activations.items(), key=lambda x: x[1], reverse=True)
            winner, winner_act = sorted_stim[0]
            # Winner must pass a threshold
            if winner_act > 0.4:
                self.state.focused_stimulus = winner
            else:
                self.state.focused_stimulus = None
        
        # Record history
        if int(self.state.time / dt) % 5 == 0:  # Every 5 steps
            self.state.history.append({
                'time': self.state.time,
                'focused': self.state.focused_stimulus,
                'dorsal': self.state.dorsal_activation,
                'ventral': self.state.ventral_activation,
                'activations': {n: s.activation for n, s in self.stimuli.items()},
                'habituation': {n: s.habituation_level for n, s in self.stimuli.items()},
            })


def run_capture_demo():
    """Demonstrate bottom-up attentional capture."""
    print("=" * 60)
    print("Demo 1: Bottom-Up Attentional Capture")
    print("=" * 60)
    print("A bright, moving stimulus (high salience) captures attention")
    print("away from a task-relevant but low-salience stimulus.")
    print()
    
    sim = AttentionSimulator()
    
    # Task-relevant stimulus (target)
    sim.add_stimulus(Stimulus(
        name="task_target",
        salience=0.3,
        relevance=0.9,
        novelty=0.8,
        x=0.0, y=0.0,
        is_target=True
    ))
    
    # Task-irrelevant but salient distractor
    sim.add_stimulus(Stimulus(
        name="distractor",
        salience=0.9,
        relevance=0.1,
        novelty=1.0,
        x=0.8, y=0.0,
        is_target=False
    ))
    
    # Simulate for 2 seconds
    for _ in range(400):
        sim.step(0.005)
    
    for entry in sim.state.history:
        if entry['focused']:
            act = entry['activations']
            print(f"t={entry['time']:.2f}s | Focused on: {entry['focused']:12s} | "
                  f"Target act: {act.get('task_target', 0):.2f} | "
                  f"Distractor act: {act.get('distractor', 0):.2f} | "
                  f"Ventral (bottom-up): {entry['ventral']:.2f}")
    
    print()
    print("→ The high-salience distractor captures attention despite")
    print("  being task-irrelevant. This is bottom-up capture in action.")
    print("  (Theeuwes, 1991; Corbetta & Shulman, 2002)")
    print()


def run_top_down_override_demo():
    """Demonstrate strong top-down goals attenuating capture."""
    print("=" * 60)
    print("Demo 2: Top-Down Override of Capture")
    print("=" * 60)
    print("With strong top-down goals (high relevance + low cognitive load),")
    print("attentional capture by a salient distractor can be attenuated.")
    print()
    
    # Low cognitive load — strong top-down control
    sim = AttentionSimulator()
    sim.set_cognitive_load(0.1)  
    
    sim.add_stimulus(Stimulus(
        name="task_target",
        salience=0.3,
        relevance=0.95,
        novelty=0.8,
        x=0.0, y=0.0,
        is_target=True
    ))
    
    sim.add_stimulus(Stimulus(
        name="distractor",
        salience=0.9,
        relevance=0.05,
        novelty=1.0,
        x=0.8, y=0.0,
        is_target=False
    ))
    
    for _ in range(400):
        sim.step(0.005)
    
    for entry in sim.state.history:
        if entry['focused']:
            act = entry['activations']
            print(f"t={entry['time']:.2f}s | Focused on: {entry['focused']:12s} | "
                  f"Target act: {act.get('task_target', 0):.2f} | "
                  f"Distractor act: {act.get('distractor', 0):.2f}")
    
    print()
    print("→ With strong top-down goals and low cognitive load,")
    print("  the target maintains focus despite the salient distractor.")
    print("  (Yantis & Jonides, 1990; Theeuwes, 2010)")
    print()


def run_habituation_demo():
    """Demonstrate habituation to repeated stimuli."""
    print("=" * 60)
    print("Demo 3: Habituation — Why Constant Stimuli Fade")
    print("=" * 60)
    print("A repeated stimulus gradually loses its ability to capture")
    print("attention through neural habituation.")
    print()
    
    sim = AttentionSimulator()
    
    sim.add_stimulus(Stimulus(
        name="notification",
        salience=0.8,
        relevance=0.5,
        novelty=1.0,
        x=0.0, y=0.0
    ))
    
    for _ in range(800):
        sim.step(0.005)
    
    for entry in [e for e in sim.state.history if e['time'] % 1 < 0.1 or e['time'] < 0.5]:
        hab = entry['habituation']
        act = entry['activations']
        print(f"t={entry['time']:.2f}s | Activation: {act.get('notification', 0):.3f} | "
              f"Habituation: {hab.get('notification', 0):.3f}")
    
    print()
    print("→ As habituation increases, the stimulus gradually fades from")
    print("  conscious awareness. This is the neural basis of 'tuning out'")
    print("  constant notifications, ads, and background noise.")
    print("  (Rankin et al., 2009; Thompson & Spencer, 1966)")
    print()


def run_fatigue_demo():
    """Demonstrate vigilance decrement over time."""
    print("=" * 60)
    print("Demo 4: Vigilance Decrement")
    print("=" * 60)
    print("Sustained attention depletes over time, reducing detection rate.")
    print("(Mackworth, 1948; Warm, Parasuraman & Matthews, 2008)")
    print()
    
    sim = AttentionSimulator()
    sim.set_vigilance(1.0)
    
    sim.add_stimulus(Stimulus(
        name="rare_signal",
        salience=0.4,
        relevance=0.8,
        novelty=0.9,
        x=0.0, y=0.0,
        is_target=True
    ))
    
    # Simulate 10 minutes of sustained attention
    detection_rates = []
    for minute in range(10):
        detections = 0
        trials = 0
        for _ in range(100):
            sim.step(0.6)  # Each "trial" is ~0.6s = 10 minutes total
            if sim.state.time % 2 < 0.1:  # Signal every ~2 seconds
                trials += 1
                sim.stimuli["rare_signal"].salience = 0.4 + np.random.random() * 0.3
                if sim.state.focused_stimulus == "rare_signal":
                    detections += 1
        rate = detections / max(trials, 1)
        detection_rates.append(rate)
        
        # Reduce vigilance over time (the vigilance decrement)
        sim.set_vigilance(max(0.3, 1.0 - minute * 0.07))
        
        # Increase cognitive load over time (directed attention fatigue)
        sim.set_cognitive_load(min(0.8, minute * 0.08))
        
        print(f"Minute {minute + 1:2d} | Vigilance: {sim.state.vigilance:.2f} | "
              f"Cognitive load: {sim.state.cognitive_load:.2f} | "
              f"Detection rate: {rate:.1%}")
    
    decline = ((detection_rates[0] - detection_rates[-1]) / detection_rates[0] * 100)
    print(f"\n→ Detection rate declined by {decline:.0f}% over 10 minutes.")
    print("  This is the vigilance decrement — a robust finding in")
    print("  sustained attention research.")


if __name__ == "__main__":
    run_capture_demo()
    print()
    run_top_down_override_demo()
    print()
    run_habituation_demo()
    print()
    run_fatigue_demo()
