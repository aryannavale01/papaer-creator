# Question JSON format (what `ingest.py` reads)

One file = one batch of one paper (usually one subject, at most ~45 questions).
All batches of a paper must use the **same** `paper` block (same year and `paper_code`).

## Full example

```json
{
  "paper": {
    "exam": "NEET",
    "year": 2020,
    "paper_code": "E3",
    "expected_questions": 180,
    "source_file": "NEET_2020_E3.pdf"
  },
  "questions": [
    {
      "q_no": 1,
      "subject": "Physics",
      "chapter": "Laws of Motion",
      "topic": "friction",
      "difficulty": "medium",
      "question": "A block of mass 5 kg rests on a rough horizontal surface with coefficient of friction 0.2. The force needed to just move it is (g = 10 m/s^{2})",
      "options": ["5 N", "10 N", "15 N", "20 N"],
      "answer": null,
      "needs_image": false,
      "image": null,
      "confidence": "high",
      "notes": ""
    }
  ]
}
```

## Fields

| Field | Required | Rules |
|---|---|---|
| `paper.exam` | no | `NEET` (default) or `AIPMT` for papers before 2013 |
| `paper.year` | yes | 4-digit year |
| `paper.paper_code` | yes (may be `""`) | the set/booklet code printed on the paper, e.g. `E3`, `Q`, `45`. Same code for every batch of that paper |
| `paper.expected_questions` | recommended | real length of the paper (180 or 200) so missing numbers are reported |
| `paper.source_file` | no | PDF file name |
| `q_no` | yes | question number as printed in the paper (whole number, unique within the paper) |
| `subject` | yes | `Physics`, `Chemistry` or `Biology` (Botany / Zoology are accepted and stored as Biology) |
| `chapter` | yes | must match `references/chapters.json` for that subject (case and punctuation are forgiven, spelling is not) |
| `topic` | no | short lower-case concept name inside the chapter (see `tagging_guide.md`); reuse existing names |
| `difficulty` | no | `easy`, `medium` or `hard` |
| `question` | yes | the question text, verbatim, **without** the question number |
| `options` | yes | exactly 4 strings, in printed order, **without** "(1)" / "A." labels |
| `answer` | no | leave out / `null` unless taken from the official key. 1-4 (or A-D) |
| `needs_image` | no | `true` if the question cannot be understood without a figure/graph/structure |
| `image` | no | path (relative to `neet_data/`) of the cropped figure, e.g. `images/2020_q23.png`; the file must exist |
| `confidence` | no | `high` (default) or `low`. Use `low` whenever you are not sure the text is exactly right; the question is held back until approved |
| `notes` | no | short reason for low confidence, or any remark |

## Writing text

- **Superscript** `^{2}` -> m/s², x^{2}; **subscript** `_{2}` -> H₂O, K_{p}. Use braces even for one character.
- Use real Unicode symbols: α β γ θ λ μ π ρ σ τ φ ω Δ Ω ° × ÷ ± ≈ ≠ ≤ ≥ → ⇌ √ ∞.
- New line inside a question: `\n`.
- Do not include HTML. `<` and `>` are fine and are printed as they are.

## Assertion-Reason, statements, match-the-following

Keep the structure in the question text:

```json
"question": "Given below are two statements:\nStatement I: Enzymes lower the activation energy.\nStatement II: Enzymes are consumed in the reaction.\nIn the light of the above statements, choose the correct answer."
```

For "Match List-I with List-II", write the rows as lines:

```json
"question": "Match List-I with List-II.\nList-I: (a) Mitochondria (b) Golgi (c) Ribosome (d) Lysosome\nList-II: (i) Protein synthesis (ii) ATP (iii) Packaging (iv) Digestion\nChoose the correct answer from the options given below."
```

If a table cannot be written clearly as lines, crop it as an image instead (`needs_image: true`).

## What happens on errors

`ingest.py` validates the **whole** file first. If anything is wrong (unknown chapter,
not exactly 4 options, an image path that does not exist, broken characters, wrong
difficulty word...) it lists every problem and saves **nothing**. Fix the file and run
again. A question that is already in the bank (same exam, year, code and `q_no`) is skipped,
never overwritten - use `edit_questions.py set` to correct a stored question.

## Answer key file (for `set_answers.py`)

```json
{
  "exam": "NEET",
  "year": 2020,
  "paper_code": "E3",
  "answers": { "1": 3, "2": 1, "3": 4 },
  "dropped": [57]
}
```

`dropped` = questions NTA removed or gave bonus marks to; they are never used in papers.
A CSV with columns `q_no,answer` also works: `set_answers.py key.csv --year 2020 --paper-code E3`.
