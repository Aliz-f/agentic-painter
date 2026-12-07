# Example painting prompts

Twelve subjects for the 200×200 canvas, grouped by intended visual complexity. Difficulty is an estimate, not a required number of rounds or a guaranteed result. These are input prompts, not completed artwork or preloaded run data.

## Usage

Start the [Docker studio](../README.md#run-with-docker-compose), open http://127.0.0.1:5173, and paste one prompt into the subject field. Alternatively, pass the same text to the [standalone CLI](../README.md#run-the-cli) with `--subject`. Run one painting at a time; let the Critic decide when the artwork is complete, subject to the 30-round cap. Compare original saved rounds and their reviews in your local history. For comparable experiments, keep the same model and execution settings and record actual outcomes, including interruptions.

## Easy

### 01. Geometric composition

**Focus:** Basic shapes, positioning and colors.

> Create a minimalist geometric composition with a large red circle in the center, a small yellow square in the upper-left corner, and a green triangle in the lower-right corner on a dark blue background. Keep the shapes clean and clearly separated.

### 02. Small countryside house

**Focus:** Basic object composition.

> Draw a small countryside house with cream-colored walls, a red triangular roof, a brown door, and two blue windows. Place it on green grass beneath a light blue sky with a yellow sun.

### 03. Sailboat

**Focus:** Spatial relationships and polygons.

> Draw a small wooden sailboat floating on calm blue water. Give it a brown hull, a tall mast, and two white triangular sails. Include a clear horizon and a yellow sun in the sky.

### 04. Potted cactus

**Focus:** Curved shapes and simple details.

> Draw a green cactus with two upward-curving arms in a terracotta flowerpot. Add small white cactus spines, a simple ground shadow, and a warm beige background. Use a clean minimalist illustration style.

## Medium

### 05. Friendly robot

**Focus:** Symmetry, details and metallic shading.

> Create a friendly blue robot portrait centered on a pale gray background. Include a rounded rectangular head, glowing yellow eyes, a curved smile, a small antenna, circular ear bolts, metallic highlights, dark blue panel lines, and a soft shadow.

### 06. Mountain sunset

**Focus:** Gradients, depth and reflections.

> Draw a mountain landscape at sunset with an orange and purple sky, a setting sun, several layers of mountains, a calm lake reflecting the sunlight, dark pine trees in the foreground, and two birds flying above the mountains.

### 07. Owl on a branch

**Focus:** Animal recognition and texture.

> Draw a cute brown owl sitting on a tree branch at night. Give it large golden eyes, a small orange beak, layered feather patterns, and visible claws gripping the branch. Include a crescent moon and a few stars against a dark blue sky.

### 08. Coastal lighthouse

**Focus:** Composition, lighting and perspective.

> Illustrate a red-and-white striped lighthouse standing on a rocky coastal cliff. Include a blue ocean, white waves breaking against the rocks, a light beam from the lighthouse, a cloudy evening sky, and a small path leading toward the tower.

## Hard

### 09. Japanese garden

**Focus:** Complex objects and structural relationships.

> Create a peaceful Japanese garden with a red arched wooden bridge crossing a turquoise koi pond. Include pink cherry blossom trees, visible orange and white koi fish, green lily pads, stepping stones, bamboo, and subtle reflections of the bridge and trees in the water. Use a harmonious composition with clearly recognizable elements.

### 10. Rainy cyberpunk city

**Focus:** Perspective, lighting and reflections.

> Create a cyberpunk city street at night viewed from street level. Include tall buildings receding into the distance, cyan and magenta neon signs, illuminated windows, a central road, two small pedestrian silhouettes, and colorful reflections on wet pavement. Use atmospheric lighting and a clear sense of perspective.

### 11. Finnish northern lights

**Focus:** Complex natural lighting and layered scenery.

> Create a Finnish winter landscape under the northern lights. Include flowing green and turquoise aurora ribbons across a dark starry sky, a crescent moon, distant snow-covered hills, snow-covered pine trees, a small wooden cabin with warmly illuminated windows, and a partially frozen lake reflecting the aurora.

### 12. Underwater coral reef

**Focus:** Organic forms, overlapping objects and depth.

> Illustrate a vibrant underwater coral reef with a turquoise-to-deep-blue water gradient, branching red and pink corals, green seaweed, a sea turtle swimming near the center, a school of small tropical fish, rocks on the seabed, bubbles, and soft sunlight rays entering from the water surface. Create a clear sense of underwater depth.

## Evaluation

Record the actual model, terminal status and reason, reviewed rounds, elapsed time, logical requests, available provider attempt/retry counts, tool usage/errors, and subjective scores when present. Inspect consecutive PNGs to determine whether feedback produced visible improvements or regressions. See the [evaluation guide](../docs/EVALUATION.md) for the full procedure.
