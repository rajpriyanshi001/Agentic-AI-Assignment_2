# Evidence: conflict handling

Run `run-626ef331`. All conflicts recorded by the Coordinator, with the rule that resolved them.

## C1 - note_support  (Content Analyst vs Accuracy Reviewer)

```json
[
  {
    "point": "Photosynthesis uses light energy to convert carbon dioxide and water into glucose and oxygen [photosynthesis.md#c0].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c6"
    ]
  },
  {
    "point": "The overall balanced equation is 6CO2 + 6H2O + light energy -> C6H12O6 + 6O2 [photosynthesis.md#c0].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c0"
    ]
  },
  {
    "point": "It is the main way energy from the Sun enters food chains on Earth [photosynthesis.md#c0].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c0"
    ]
  },
  {
    "point": "Chloroplasts are mostly found in the mesophyll cells of leaves and have two membranes [photosynthesis.md#c0, photosynthesis.md#c1].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c0"
    ]
  },
  {
    "point": "Stacks of flattened membrane sacs called thylakoids form a granum, where light-dependent reactions happen [photosynthesis.md#c1].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c1"
    ]
  },
  {
    "point": "The stroma is the fluid surrounding the thylakoids where the Calvin cycle occurs [photosynthesis.md#c1].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c1"
    ]
  },
  {
    "point": "Chlorophyll absorbs red and blue light while reflecting green light, making leaves appear green [photosynthesis.md#c1].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c1"
    ]
  },
  {
    "point": "Carotenoids absorb blue-green light and protect chlorophyll from damage by strong light [photosynthesis.md#c1].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c1"
    ]
  },
  {
    "point": "Stomata are tiny pores on leaves that let carbon dioxide enter and oxygen leave, regulated by guard cells [photosynthesis.md#c2].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c2"
    ]
  },
  {
    "point": "Light-dependent reactions take place in the thylakoid membranes as the first stage of photosynthesis [photosynthesis.md#c2].",
    "action": "citation_corrected",
    "from": [],
    "to": [
      "photosynthesis.md#c2"
    ]
  },
  {
    "point": "Photolysis splits water using light energy to release oxygen, protons, and el
```
**Rule:** Evidence-first rule: a question the Accuracy Reviewer cannot ground in the course material is revised (max 2 rounds); a defense without a citation is not accepted; if still unsupported it is removed.

**Resolution:** Wrong citations corrected to the chunk that really supports the point; unsupported points removed. (outcome: `None`)

## C2 - unsupported_question  (Quiz Creator vs Accuracy Reviewer)

Question: **Q6**

**Round 1**
- Accuracy Reviewer: unsupported: The provided course material mentions the Calvin cycle and its mechanism, but it does not state the year it was successfully mapped and described by Melvin Calvin.
- Quiz Creator: revise: The objection is correct that the year 1954 is not supported by the text. I am replacing the question with a new one about the enzyme that fixes carbon dioxide in the Calvin cycle, which is explicitly supported by the text and distinct from all other quiz questions.
- before: _In what year was the Calvin cycle first successfully mapped and described by Melvin Calvin and his colleagues?_
- after: _What is the name of the enzyme that fixes carbon dioxide in the Calvin cycle?_

**Rule:** Evidence-first rule: a question the Accuracy Reviewer cannot ground in the course material is revised (max 2 rounds); a defense without a citation is not accepted; if still unsupported it is removed.

**Resolution:** Resolved in round 2: the revised question is supported by photosynthesis.md#c4. (outcome: `revised`)

## C3 - difficulty_disagreement  (Quiz Creator vs Pedagogy Specialist (A2A))

```json
[
  {
    "question_id": "Q1",
    "Quiz Creator": "easy",
    "Pedagogy Specialist": "medium",
    "specialist_rationale": "Bloom level 'understand' (base difficulty 2)"
  },
  {
    "question_id": "Q3",
    "Quiz Creator": "easy",
    "Pedagogy Specialist": "medium",
    "specialist_rationale": "Bloom level 'understand' (base difficulty 2)"
  },
  {
    "question_id": "Q4",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "hard",
    "specialist_rationale": "Bloom level 'apply' (base difficulty 3); options are very similar (+1)"
  },
  {
    "question_id": "Q5",
    "Quiz Creator": "hard",
    "Pedagogy Specialist": "medium",
    "specialist_rationale": "Bloom level 'understand' (base difficulty 2)"
  }
]
```
**Rule:** Domain-authority rule: for difficulty and Bloom level the Pedagogy Specialist (A2A) wins; the Quiz Creator's original label is kept in the record.

**Resolution:** Adopted the specialist's difficulty for 4 question(s). (outcome: `specialist_wins`)

## C4 - teacher_override  (Teacher vs Agent team)

```json
[
  {
    "ts": "2026-12-06T07:57:00+00:00",
    "version": 1,
    "decision": "rejected",
    "teacher": "Priyanshi Raj (acting as teacher)",
    "comments": "Q1 only tests recall of a definition. Please replace it with a question about a different part of the material.",
    "mode": "revise",
    "question_ids": [
      "Q1"
    ]
  }
]
```
**Rule:** Human-authority rule: the teacher's decision overrides any agent consensus.

**Resolution:** Revision requested (outcome: `revise`)

## C5 - difficulty_disagreement  (Quiz Creator vs Pedagogy Specialist (A2A))

```json
[
  {
    "question_id": "Q2",
    "Quiz Creator": "easy",
    "Pedagogy Specialist": "medium",
    "specialist_rationale": "Bloom level 'understand' (base difficulty 2)"
  },
  {
    "question_id": "Q3",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "hard",
    "specialist_rationale": "Bloom level 'apply' (base difficulty 3); options are very similar (+1)"
  },
  {
    "question_id": "Q4",
    "Quiz Creator": "hard",
    "Pedagogy Specialist": "medium",
    "specialist_rationale": "Bloom level 'understand' (base difficulty 2)"
  },
  {
    "question_id": "Q6",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "easy",
    "specialist_rationale": "Bloom level 'remember' (base difficulty 1); correct option stands out by length (-1)"
  }
]
```
**Rule:** Domain-authority rule: for difficulty and Bloom level the Pedagogy Specialist (A2A) wins; the Quiz Creator's original label is kept in the record.

**Resolution:** Adopted the specialist's difficulty for 4 question(s). (outcome: `specialist_wins`)
