"""
Focus Timer — Pomodoro & 52/17 Method
======================================
Track focus sessions with analytics on:
- Session duration vs. break ratio
- Optimal break timing recommendations
- Sustained attention patterns

Based on:
- Cirillo's Pomodoro Technique (25/5)
- DeskTime 52/17 rule (most productive users)
- Vigilance decrement research (Mackworth, 1948)
"""

import time
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional
from pathlib import Path


@dataclass
class FocusSession:
    """Record of a single focus session."""
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_minutes: Optional[float] = None
    task: str = ""
    completed: bool = False
    interruptions: int = 0
    focus_rating: Optional[int] = None  # 1-10 self-rating
    notes: str = ""

    @property
    def elapsed_minutes(self) -> float:
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds() / 60
        return (datetime.now() - self.start_time).total_seconds() / 60


class FocusTimer:
    """Intelligent focus timer with analytics."""
    
    WORK_INTERVALS = {
        "pomodoro": 25,    # Traditional Pomodoro
        "deep": 52,         # DeskTime optimal
        "sprint": 90,       # Extended deep work
        "micro": 10,        # Quick task
    }
    
    BREAK_INTERVALS = {
        "pomodoro": 5,
        "deep": 17,
        "sprint": 25,
        "micro": 2,
    }
    
    def __init__(self, method: str = "deep", data_file: str = "focus_data.json"):
        if method not in self.WORK_INTERVALS:
            raise ValueError(f"Unknown method. Choose from: {list(self.WORK_INTERVALS.keys())}")
        self.method = method
        self.work_minutes = self.WORK_INTERVALS[method]
        self.break_minutes = self.BREAK_INTERVALS[method]
        self.data_file = Path(data_file)
        self.sessions: List[FocusSession] = self._load_sessions()
        self.current_session: Optional[FocusSession] = None
        self.is_running = False
    
    def _load_sessions(self) -> list:
        if self.data_file.exists():
            try:
                data = json.loads(self.data_file.read_text())
                return [FocusSession(
                    start_time=datetime.fromisoformat(s['start_time']),
                    end_time=datetime.fromisoformat(s['end_time']) if s.get('end_time') else None,
                    duration_minutes=s.get('duration_minutes'),
                    task=s.get('task', ''),
                    completed=s.get('completed', False),
                    interruptions=s.get('interruptions', 0),
                    focus_rating=s.get('focus_rating'),
                    notes=s.get('notes', ''),
                ) for s in data]
            except (json.JSONDecodeError, KeyError, ValueError):
                return []
        return []
    
    def _save_sessions(self):
        data = [{
            'start_time': s.start_time.isoformat(),
            'end_time': s.end_time.isoformat() if s.end_time else None,
            'duration_minutes': s.duration_minutes,
            'task': s.task,
            'completed': s.completed,
            'interruptions': s.interruptions,
            'focus_rating': s.focus_rating,
            'notes': s.notes,
        } for s in self.sessions]
        self.data_file.write_text(json.dumps(data, indent=2))
    
    def start(self, task: str = ""):
        """Start a focus session."""
        self.current_session = FocusSession(
            start_time=datetime.now(),
            task=task
        )
        self.is_running = True
        print(f"\n🔴 FOCUS SESSION STARTED — {self.work_minutes} min")
        print(f"   Method: {self.method.upper()}")
        print(f"   Task: {task or '(unspecified)'}")
        print(f"   Started at: {self.current_session.start_time.strftime('%H:%M:%S')}")
        print(f"   Break: {self.break_minutes} min when done")
        print()
    
    def interrupt(self):
        """Record an interruption."""
        if self.current_session:
            self.current_session.interruptions += 1
            print(f"  ⚠ Interruption #{self.current_session.interruptions} recorded")
    
    def complete(self, focus_rating: Optional[int] = None, notes: str = ""):
        """Complete the current focus session."""
        if not self.current_session:
            print("No active session.")
            return
        
        self.current_session.end_time = datetime.now()
        self.current_session.duration_minutes = self.current_session.elapsed_minutes
        self.current_session.completed = True
        self.current_session.focus_rating = focus_rating
        self.current_session.notes = notes
        
        self.sessions.append(self.current_session)
        self._save_sessions()
        
        elapsed = self.current_session.duration_minutes
        print(f"\n✅ SESSION COMPLETE — {elapsed:.1f} min")
        print(f"   Interruptions: {self.current_session.interruptions}")
        print(f"   Focus: {focus_rating or 'N/A'}/10")
        print(f"   🟢 Take a {self.break_minutes}-minute break!")
        print()
        
        self.current_session = None
        self.is_running = False
    
    def abort(self):
        """Abort the current session (not counted as completed)."""
        if self.current_session:
            self.current_session = None
            self.is_running = False
            print("Session aborted.")
    
    def get_stats(self) -> dict:
        """Get focus statistics across all sessions."""
        if not self.sessions:
            return {"error": "No sessions recorded yet."}
        
        completed = [s for s in self.sessions if s.completed]
        if not completed:
            return {"total_sessions": len(self.sessions), "completed": 0}
        
        avg_duration = np.mean([s.duration_minutes for s in completed if s.duration_minutes])
        total_focus_time = sum(s.duration_minutes for s in completed if s.duration_minutes)
        avg_interruptions = np.mean([s.interruptions for s in completed])
        ratings = [s.focus_rating for s in completed if s.focus_rating]
        avg_rating = np.mean(ratings) if ratings else None
        
        # Best time of day analysis
        hours = [s.start_time.hour + s.start_time.minute / 60 for s in completed]
        
        return {
            "total_sessions": len(self.sessions),
            "completed_sessions": len(completed),
            "avg_duration_minutes": round(avg_duration, 1),
            "total_focus_hours": round(total_focus_time / 60, 1),
            "avg_interruptions_per_session": round(avg_interruptions, 1),
            "avg_focus_rating": round(avg_rating, 1) if avg_rating else None,
            "avg_start_hour": round(np.mean(hours), 1) if hours else None,
        }
    
    def suggest_optimal_method(self, task_duration_minutes: float) -> str:
        """Suggest the best focus method based on task duration."""
        if task_duration_minutes < 15:
            return "micro"
        elif task_duration_minutes < 40:
            return "pomodoro"
        elif task_duration_minutes < 70:
            return "deep"
        else:
            return "sprint"
    
    def estimated_time_to_fatigue(self, cognitive_load: float = 0.5) -> float:
        """Estimate minutes until attention fatigue based on load.
        
        Based on Warm, Parasuraman & Matthews (2008).
        """
        base = 30.0  # Baseline exhaustion at moderate load
        # Higher load = faster fatigue
        fatigue = base * (1 - cognitive_load * 0.8)
        return max(10, fatigue)
    
    def suggest_break_activity(self, break_minutes: float) -> str:
        """Suggest optimal break activity based on break duration."""
        if break_minutes < 3:
            return "Stand up, stretch for 30 seconds, look out a window at greenery."
        elif break_minutes < 7:
            return "Walk around the room. Get water. Deep breaths (4-7-8 pattern)."
        elif break_minutes < 20:
            return "Short walk outside. Nature exposure boosts attention restoration (Kaplan, 1995)."
        else:
            return "Walk in nature or park. No screens. Allow soft fascination (Attention Restoration Theory)."


def demo():
    """Run a demonstration of the focus timer."""
    print("=" * 65)
    print("FOCUS TIMER — Working with Attention, Not Against It")
    print("=" * 65)
    
    timer = FocusTimer(method="deep")
    
    print(f"\nActive method: {timer.method.upper()}")
    print(f"  Work interval: {timer.work_minutes} min")
    print(f"  Break interval: {timer.break_minutes} min")
    print()
    
    # Recommend method for different task durations
    print("Recommended methods by task duration:")
    for dur, label in [(10, "Quick email/task"), (25, "Document review"), 
                        (45, "Code/design session"), (90, "Deep research/creation")]:
        method = timer.suggest_optimal_method(dur)
        print(f"  {dur:2d} min ({label:25s}) → {method.upper()}")
    
    print()
    
    # Fatigue estimation
    print("Estimated sustainable focus time:")
    for load, label in [(0.2, "Easy/reviewing"), (0.5, "Moderate/coding"), 
                         (0.8, "High/novel problem-solving")]:
        fatigue = timer.estimated_time_to_fatigue(load)
        print(f"  {load:.0%} load ({label:25s}) → {fatigue:.0f} min before fatigue")
    
    print()
    
    # Break suggestions
    print("Break activity suggestions:")
    for minutes in [2, 5, 15, 25]:
        activity = timer.suggest_break_activity(minutes)
        print(f"  {minutes:2d} min break → {activity}")
    
    print()
    
    # Usage example
    print("Usage example (interactive):")
    print("""
    from examples.focus_timer import FocusTimer
    
    timer = FocusTimer(method="deep")
    timer.start(task="Write research report")
    # ... work ...
    timer.interrupt()  # Record each interruption
    # ... work ...
    timer.complete(focus_rating=8, notes="Good flow after initial warm-up")
    
    stats = timer.get_stats()
    print(f"Total focus time: {stats['total_focus_hours']}h")
    """)


# Need numpy for stats
import numpy as np


if __name__ == "__main__":
    demo()
