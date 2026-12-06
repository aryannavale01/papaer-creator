# Tagging guide: chapter, topic, difficulty

Wrong tags are the biggest quality risk of this whole system: a Kinematics question tagged
"Laws of Motion" ends up in the wrong test. Take care here.

## Chapter

1. Use the NCERT chapter that **teaches the idea the question tests**, not the chapter the
   question's story is set in. A block-on-incline problem that is solved with friction is
   "Laws of Motion"; one that is solved by energy conservation is "Work, Energy and Power".
2. When two chapters fit, choose the one where the *deciding concept* is taught. If you
   truly cannot decide, pick the more likely one and set `"confidence": "low"` with a note
   ("could be Thermodynamics or Kinetic Theory"). The user can approve it later.
3. Use the exact names from `references/chapters.json`. Common traps:
   - "Kinematics" is a *group*: use `Motion in a Straight Line` or `Motion in a Plane`.
   - `The p-Block Elements (Class 11)` vs `(Class 12)`: group 13-14 is Class 11, group 15-18 is Class 12.
   - "Electrostatics" is a group: `Electric Charges and Fields` (Coulomb, field, Gauss) vs
     `Electrostatic Potential and Capacitance` (potential, capacitors, dielectrics).
   - Organic reaction-mechanism / GOC / isomerism / nomenclature -> `Organic Chemistry: Some Basic Principles and Techniques`.
   - Mole concept, stoichiometry, significant figures (chemistry) -> `Some Basic Concepts of Chemistry`.
   - Ideal gas laws (chemistry) -> `States of Matter`; heat engines / first law -> `Thermodynamics` (Physics or Chemistry by context).
   - "Biomolecules" exists in both Chemistry and Biology: carbohydrates/proteins as
     compounds with structures -> Chemistry; enzymes and cell chemistry -> Biology.
   - Photosynthesis / respiration -> `Photosynthesis in Higher Plants` / `Respiration in Plants`
     (plants) and `Breathing and Exchange of Gases` (animals).
4. Questions from chapters the current NEET syllabus no longer has still get their normal
   NCERT chapter. The user decides later whether to exclude them (`out-of-syllabus`).

## Topic

A short lower-case concept inside the chapter, used by "important" mode (topics that
appeared in many different years count as more important).

- 1-4 words: `friction`, `projectile motion`, `kirchhoff laws`, `le chatelier principle`,
  `mendelian inheritance`, `krebs cycle`.
- **Reuse existing names.** Run `stats.py topics --subject Physics --chapter "Laws of Motion"`
  before tagging a year and use the same wording for the same idea. `friction` and
  `frictional force` as two topics would split the importance count.
- If no good topic exists, leave `topic` out rather than inventing a vague one ("misc").

## Difficulty

Rough guess, based on how many steps / how much calculation:

- `easy`: direct recall of a NCERT line or a single formula.
- `medium`: two steps, a standard numerical, or a statement-comparison.
- `hard`: multi-step numerical, uncommon concept, or tricky assertion-reason.

If unsure, leave it out. "Mixed difficulty" papers treat untagged questions as medium.

## Consistency check after a year is loaded

Run `stats.py chapters` and compare the year's per-chapter counts with what you expect
(NEET has roughly 45 Physics, 45 Chemistry and 90 Biology questions in a 180-question paper).
A chapter with a surprising 0 or an unusually large number usually means a tagging slip.
Look at a few questions of that chapter with `edit_questions.py list --chapter "<name>"`.
