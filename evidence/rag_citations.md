# Evidence: RAG citations

Run `run-3fe748f4` (v2, LLM: offline (rule-based)). Every note point and every question cites chunk ids from the uploaded course material; the source text of each cited chunk is shown below.

## Retrieval log

- Retrieved 7 chunks for topic 'photosynthesis': `photosynthesis.md#c0, photosynthesis.md#c5, photosynthesis.md#c6, photosynthesis.md#c1, photosynthesis.md#c3, photosynthesis.md#c4, photosynthesis.md#c2`

## Study notes (key concepts) with citations

- **Photosynthesis** - the process by which green plants, algae and some bacteria use light energy to make glucose from carbon dioxide and water  `[photosynthesis.md#c0]`
- **Chloroplast** - the organelle in plant cells where photosynthesis takes place  `[photosynthesis.md#c0]`
- **Limiting factor** - the factor that is in shortest supply and therefore controls the rate of photosynthesis  `[photosynthesis.md#c5]`
- **Cellular respiration** - the opposite process: it breaks down glucose to release energy, uses oxygen and gives off carbon dioxide and water  `[photosynthesis.md#c6]`
- **Thylakoid** - a flattened membrane sac inside the chloroplast where the light-dependent reactions occur  `[photosynthesis.md#c1]`
- **Stroma** - the fluid that surrounds the thylakoids, and it is where the Calvin cycle takes place  `[photosynthesis.md#c1]`
- **Chlorophyll** - the green pigment that absorbs light energy for photosynthesis  `[photosynthesis.md#c1]`
- **Carotenoids** - accessory pigments that absorb blue-green light and protect chlorophyll from damage by strong light  `[photosynthesis.md#c1]`

## Quiz questions with citations and the reviewer's grounding check

### Q1. Which of the following best describes Chloroplast?

- A. the energy-carrying molecule of the cell
- B. the opposite process: it breaks down glucose to release energy, uses oxygen and gives off carbon dioxide and...
- C. the factor that is in shortest supply and therefore controls the rate of photosynthesis
- **D. the organelle in plant cells where photosynthesis takes place** (correct)

Citations: `photosynthesis.md#c0` - reviewer verdict **supported** (grounding score 1.0, method: grounding score)

> **photosynthesis.md#c0** - (not found)

### Q2. Which of the following best describes Limiting factor?

- A. the organelle in plant cells where photosynthesis takes place
- B. the second stage of photosynthesis and it takes place in the stroma
- **C. the factor that is in shortest supply and therefore controls the rate of photosynthesis** (correct)
- D. the process by which green plants, algae and some bacteria use light energy to make glucose from carbon...

Citations: `photosynthesis.md#c5` - reviewer verdict **supported** (grounding score 1.0, method: grounding score)

> **photosynthesis.md#c5** - (not found)

### Q3. Which of the following best describes Cellular respiration?

- A. a flattened membrane sac inside the chloroplast where the light-dependent reactions occur
- B. the energy-carrying molecule of the cell
- **C. the opposite process: it breaks down glucose to release energy, uses oxygen and gives off carbon dioxide and...** (correct)
- D. the second stage of photosynthesis and it takes place in the stroma

Citations: `photosynthesis.md#c6` - reviewer verdict **supported** (grounding score 1.0, method: grounding score)

> **photosynthesis.md#c6** - (not found)

### Q4. Fill in the blank: Temperature affects the rate because the _____ is controlled by enzymes.

- **A. Calvin cycle** (correct)
- B. Cellular respiration
- C. Photolysis
- D. Limiting factor

Citations: `photosynthesis.md#c5` - reviewer verdict **supported** (grounding score 1.0, method: grounding score)

> **photosynthesis.md#c5** - (not found)

### Q5. Fill in the blank: A _____ is a flattened membrane sac inside the chloroplast where the light-dependent reactions occur.

- A. Calvin cycle
- B. Cellular respiration
- **C. Thylakoid** (correct)
- D. ATP

Citations: `photosynthesis.md#c1` - reviewer verdict **supported** (grounding score 1.0, method: grounding score)

> **photosynthesis.md#c1** - (not found)

### Q6. Fill in the blank: When _____ close on hot days to save water, less carbon dioxide can enter the leaf.

- A. Photolysis
- B. Light-dependent reactions
- C. Photosynthesis
- **D. Stomata** (correct)

Citations: `photosynthesis.md#c2` - reviewer verdict **supported** (grounding score 1.0, method: grounding score)

> **photosynthesis.md#c2** - (not found)

### Q7. Fill in the blank: Calvin cycle is the second stage of photosynthesis and it takes place in the _____.

- A. Photolysis
- B. Calvin cycle
- C. ATP
- **D. Stroma** (correct)

Citations: `photosynthesis.md#c4` - reviewer verdict **supported** (grounding score 1.0, method: grounding score)

> **photosynthesis.md#c4** - (not found)
