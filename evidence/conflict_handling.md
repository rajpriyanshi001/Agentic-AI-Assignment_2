# Evidence: conflict handling

Run `run-3fe748f4`. All conflicts recorded by the Coordinator, with the rule that resolved them.

## C1 - unsupported_question  (Quiz Creator vs Accuracy Reviewer)

Question: **Q7**

**Round 1**
- Accuracy Reviewer: unsupported: No valid citation to the course material.
- Quiz Creator: defend: This is a well-known fact related to the topic, so students should know it.
- before: _In which year was the idea of photosynthesis first published in a scientific journal?_
- after: _In which year was the idea of photosynthesis first published in a scientific journal?_

**Round 2**
- Accuracy Reviewer: unsupported: Defense rejected: it relies on outside knowledge, not on the course material. No valid citation to the course material.
- Quiz Creator: revise: Rewrote the question so it is answered directly by photosynthesis.md#c2.
- before: _In which year was the idea of photosynthesis first published in a scientific journal?_
- after: _Fill in the blank: When _____ close on hot days to save water, less carbon dioxide can enter the leaf._

**Rule:** Evidence-first rule: a question the Accuracy Reviewer cannot ground in the course material is revised (max 2 rounds); a defense without a citation is not accepted; if still unsupported it is removed.

**Resolution:** Resolved in round 3: the revised question is supported by photosynthesis.md#c2. (outcome: `revised`)

## C2 - difficulty_disagreement  (Quiz Creator vs Pedagogy Specialist (A2A))

```json
[
  {
    "question_id": "Q6",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "easy",
    "specialist_rationale": "Bloom level 'remember' (base difficulty 1)"
  },
  {
    "question_id": "Q7",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "easy",
    "specialist_rationale": "Bloom level 'remember' (base difficulty 1)"
  }
]
```
**Rule:** Domain-authority rule: for difficulty and Bloom level the Pedagogy Specialist (A2A) wins; the Quiz Creator's original label is kept in the record.

**Resolution:** Adopted the specialist's difficulty for 2 question(s). (outcome: `specialist_wins`)

## C3 - teacher_override  (Teacher vs Agent team)

```json
[
  {
    "ts": "2026-12-05T21:23:18+00:00",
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

## C4 - difficulty_disagreement  (Quiz Creator vs Pedagogy Specialist (A2A))

```json
[
  {
    "question_id": "Q5",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "easy",
    "specialist_rationale": "Bloom level 'remember' (base difficulty 1)"
  },
  {
    "question_id": "Q6",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "easy",
    "specialist_rationale": "Bloom level 'remember' (base difficulty 1)"
  },
  {
    "question_id": "Q7",
    "Quiz Creator": "medium",
    "Pedagogy Specialist": "easy",
    "specialist_rationale": "Bloom level 'remember' (base difficulty 1)"
  }
]
```
**Rule:** Domain-authority rule: for difficulty and Bloom level the Pedagogy Specialist (A2A) wins; the Quiz Creator's original label is kept in the record.

**Resolution:** Adopted the specialist's difficulty for 3 question(s). (outcome: `specialist_wins`)
