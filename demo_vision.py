
from shrinkhala_swarm.vision_agent import make_vision_runner

# Create a vision-capable AI agent.
runner = make_vision_runner(
    image_path="test_image.png",
    model="nvidia/nemotron-3.5-super-vl:free",
)

# Ask the AI to analyze our image.
result = runner(
    task=(
        "Identify the shapes and their colors in this image. "
        "Answer in one short sentence."
    ),
    context={},
)

print("\n=== SHRINKHALA VISION TEST ===")
print("Model: nvidia/nemotron-3.5-super-vl:free")
print("AI response:", result.raw_output)
print("Generated tokens:", result.token_count)
