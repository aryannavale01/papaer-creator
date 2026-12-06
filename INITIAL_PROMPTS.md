# Initial Prompts: setup se pehla question paper tak

Ye file copy-paste ke liye hai. Claude Code me project folder kholo (jahan ye skill
`.claude/skills/neet-paper-maker/` me rakhi hai), phir prompts **ek-ek karke, order me** paste karo.
Har prompt ke baad Claude ka jawab padho, ok lage tabhi agla prompt bhejo.

English me ek hi complete prompt chahiye to `AGENT_ONE_PROMPT.md` kholo. Poora manual
English me `MANUAL.md` me hai.

Jahan `[...]` likha hai, wahan apni detail daal do.

---

## Option A: Ek hi master prompt (sabse aasan)

Ye ek prompt pura kaam chalata hai, aur har zaroori jagah ruk kar tumse poochta hai.

```
neet-paper-maker skill use karke mera NEET PYQ paper generator khud setup karo aur mera
pehla question paper bana do. Mere paas coding ka knowledge nahi hai, isliye saare commands
tum khud chalao aur mujhe aasan Hindi/Hinglish me batao.

Mere PDFs is folder me hain: [folder ka path, jaise ./pdfs ya C:\Users\...\NEET]

Is order me karo, har step ke baad ek chhota summary do:

1. SETUP: setup_check.py chalao. Jo library kam ho wo install karo. Jab "All good" aa jaye
   tab mujhe batao ki neet_data folder kahan bana.

2. PDFs jaanch: mere folder ke saare PDFs pdf_tools.py check se jaanch kar mujhe ek table
   do: file ka naam, kaunsa saal/set/code lagta hai, aur text hai ya scanned. Kaunse
   question papers hain aur kaunsi answer keys, ye alag-alag batao. Agar kisi saal ke do set
   hain to batao ki tum kaunsa lene wale ho. Jo PDF tum nahi padh sakte ya Hindi-only hai
   use list karke chhod do.

3. PILOT: sabse pehle SIRF EK saal (sabse saaf text wala, ya jo main bolun) ka paper aur
   uski answer key bank me daalo. references/question_json_format.md aur
   references/tagging_guide.md pehle padho. Subject-wise batches me JSON likho, ingest.py
   se save karo, phir set_answers.py se answer key lagao. Question word-for-word copy karna,
   kuch bhi apni taraf se mat badalna aur answer kabhi guess mat karna.

4. JAANCH: us saal ke 5 random questions PDF ke page se dobara milao aur mujhe batao kitne
   bilkul sahi nikle. Phir stats.py years aur stats.py chapters dikhao aur batao ki koi
   chapter me ajeeb ginti to nahi (jaise 0 ya bahut zyada). needs_review wale questions
   mujhe dikhao.

5. RUKO aur mujhse poochho: "Pilot theek hai? Baaki saal bhi daalu?" Meri haan ke baad hi
   baaki saal ek-ek karke daalo (har saal ke baad chhota summary).

6. PEHLA PAPER: jab bank me kaafi questions aa jayein, mujhse poochho: kaunse chapters,
   kitne questions, kaunsa mode (random / important / recent), difficulty, aur years.
   Phir make_paper.py --preview se preview banao, mujhe summary aur PREVIEW pdf ka path
   dikhao, aur mera "final karo" ka wait karo. Meri haan ke baad hi --finalize chalao.

7. AAKHIR me: paper aur answer key ke file path batao, har chapter me kitne naye questions
   bache hain (stats.py chapters), aur agli baar paper kaise maangna hai ye ek line me batao.

Niyam: kabhi khud se questions mat chuno, mat banao, aur kisi bhi --yes / --force /
--overwrite / --allow-* flag ko meri ijazat ke bina mat chalao. Koi error aaye to chhupao
mat, simple bhasha me batao.
```

---

## Option B: Step-by-step prompts (zyada control chahiye to)

### Prompt 1: Setup

```
neet-paper-maker skill se setup karo: setup_check.py chalao, jo library kam ho wo install
karo, aur jab sab theek ho jaye to batao neet_data folder kahan bana. Saare commands khud
chalao, mujhe sirf aasan Hindi me bata do ki kya hua.
```

### Prompt 2: PDFs ki jaanch

```
Mere PDFs [folder ka path] me hain. Sabko pdf_tools.py check se jaanch kar mujhe table do:
file ka naam, saal, set/code (agar dikhe), question paper ya answer key, aur text/scanned.
Jahan ek hi saal ke ek se zyada sets hain wahan batao tum kaunsa set loge. Kuch bhi bank me
abhi mat daalo.
```

### Prompt 3: Pehla saal (pilot)

```
Ab sirf [saal, jaise 2020] ka paper aur uski answer key question bank me daalo. Pehle
references/question_json_format.md aur references/tagging_guide.md padho. Questions
word-for-word, subject-wise batches me JSON me likho, ingest.py se save karo, phir
set_answers.py se answer key lagao. Jo question saaf na padha jaye use confidence low
karke rakho. Answer kabhi guess mat karna. Ant me summary do: kitne questions, kitne
answers, kitne needs_review, kitno ko diagram chahiye.
```

### Prompt 4: Pilot ki jaanch

```
Is saal ke 5 random questions PDF ke asli page se dobara milao (question, options aur
answer) aur batao kitne sahi nikle. Fir stats.py chapters dikhao aur batao ki kisi chapter
ki ginti ajeeb lagti hai kya. needs_review wale questions ek-ek karke dikhao aur batao
tumhe kya shak hai.
```

### Prompt 5: Baaki saal

```
Pilot theek hai. Ab baaki saal ek-ek karke daalo: [saalon ki list ya "folder ke sabhi saal"].
Har saal ke baad do line ka summary do (questions, answers, missing numbers, review). Jis
saal me missing question numbers ya galat ginti aaye, wahin ruk kar mujhe batao.
```

### Prompt 6: Pehla paper (preview)

```
Ab mera pehla paper banao.
Chapters: [jaise Laws of Motion, Gravitation, Equilibrium]
Questions: [jaise 15 per chapter ya 45 total]
Mode: [random / important / recent]
Difficulty: [any / easy / medium / hard / mixed]
Years: [sabhi ya jaise 2015-2024]
Title: [jaise Test 1]
Pehle sirf preview banao (final nahi). Mujhe chapter-wise summary, kaunse saalon ke
questions aaye, aur PREVIEW pdf ka path dikhao.
```

### Prompt 7: Final karo

```
Preview theek hai. Ab final karo: asli paper aur answer key banao, aur batao har chapter me
kitne naye questions bache hain.
```

Kuch badalna ho to Prompt 7 ki jagah ye bolo:

```
Question number [7] aur [12] badal do (baaki wahi rahein), phir naya preview dikhao.
```

---

## Baad me kaam aane wale chhote prompts

| Kaam | Kya bolna hai |
|---|---|
| Naya saal jodna | `[saal] ka paper aur answer key bank me daalo.` |
| Naya paper | `[chapters] ke [N] questions ka paper banao, preview pehle dikhao.` |
| Kya bacha hai | `Har chapter me kitne naye questions bache hain? Kaunsa khatam hone wala hai?` |
| Paper history | `Ab tak kaun-kaun se papers bane? Paper 3 me kaunse questions the?` |
| Paper wapas lena | `Paper [N] maine diya hi nahi, uske questions wapas available kar do.` |
| Galat question | `Question id [N] ka chapter galat hai, [sahi chapter] kar do.` |
| Backup se wapas | `Aakhri backup se database wapas laao.` |

---

## Pehle ye dhyan rakho

- Har saal ka **ek hi set** lo aur uski **usi set ki answer key**. Alag set ki key se answers galat ho jayenge.
- Pehle ek saal se shuru karo (pilot). Sab saal ek saath mat daalo.
- Agar Claude kahe "needs_review" ya "diagram chahiye", to wo sawal paper me tab tak nahi aayenge jab tak tum
  approve na karo ya image na lage. Ye jaan-boojh kar hai, taaki galat sawal paper me na jaye.
