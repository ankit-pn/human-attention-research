FROM python:3.11-slim

LABEL description="Human Attention Research — Working Code Examples"
LABEL version="1.0.0"

WORKDIR /app

# Copy code examples
COPY examples/ /app/examples/

# Verify imports
RUN python3 -c "import examples; print('Package imports OK')"

# Run all demos on container start
CMD ["python3", "-c", """
from examples.saliency_map import demo_pop_out
from examples.attention_simulation import run_capture_demo, run_top_down_override_demo, run_habituation_demo, run_fatigue_demo
from examples.cognitive_load_calculator import demo as clt_demo
from examples.focus_timer import demo as focus_demo
from examples.interruption_cost_calculator import demo as int_demo

print('=' * 65)
print('HUMAN ATTENTION RESEARCH — All Demos')
print('=' * 65)

demo_pop_out()
run_capture_demo()
run_top_down_override_demo()
run_habituation_demo()
run_fatigue_demo()
clt_demo()
focus_demo()
int_demo()

print()
print('All demos completed successfully.')
"""]
