#!/usr/bin/env python3
"""One-command pipeline: a PYQ PDF -> tagged questions in the question bank.

Usage (from the project folder):
    python scripts/process_paper.py "NEET_2018_English.pdf"
    python scripts/process_paper.py --all

What it does, in order:
  1. extracts the PDF text with pdf_tools.py
  2. splits it into Q1..Qn blocks, subject taken from the printed Q header
  3. tags every question with an official chapter + topic + difficulty
  4. questions whose options/figures are missing from the text are cropped
     straight out of the PDF and stored as 'needs_review' (never guessed)
  5. reads the answer key printed at the end of the same PDF - no answers are
     invented; ambiguous keys are skipped
  6. writes subject-wise JSON batches, runs ingest.py and set_answers.py

Nothing is overwritten and no --yes/--force flags are used.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT / "qution paper"
EX = ROOT / "neet_data" / "extracted"
IMG = ROOT / "neet_data" / "images"
CHAPTERS = ROOT / "references" / "chapters.json"
PY = sys.executable

NOISE_EXACT = {
    "ExamGOAL", "P Y Q P D F", "Free · With answer keyExamGOAL",
    "Open solution", "GET IT ON", "Google Play", "Scan to get the app",
}

# Files that are not ordinary question papers.
SKIP_FILES = {
    "NEET_2020_English_Set_E3.pdf",          # fully scanned
    "NEET_2026_Notice_QuestionPapers.pdf",   # notice, not a paper
    "NEET_2020_Advance_Answer_Key.pdf",
    "NEET_2020_Final_Answer_Key.pdf",
}

# ---------------------------------------------------------------------------
# Chapter keyword index. Keys are EXACT names from references/chapters.json.
# ---------------------------------------------------------------------------
KW = {
"Physics": {
"Physical World": "physical world|fundamental force|law of nature|scientific method",
"Units and Measurements": "unit|measurement|significant figure|error|vernier|screw gauge|dimension|accuracy|precision|parallax",
"Motion in a Straight Line": "straight line|velocity|acceleration|retardation|free fall|uniformly accelerated|displacement|average speed",
"Motion in a Plane": "projectile|relative velocity|circular motion|vector|scalar|range|maximum height|angular velocity",
"Laws of Motion": "friction|newton|inertia|momentum|inclined plane|pulley|force|coefficient of friction|impulse|centrifugal",
"Work, Energy and Power": "work done|kinetic energy|potential energy|power|collision|spring|conservative force|elastic collision|horsepower",
"System of Particles and Rotational Motion": "torque|moment of inertia|angular momentum|rolling|centre of mass|rotation|gyration|top|spinning",
"Gravitation": "gravitation|gravitational|planet|satellite|escape velocity|orbit|kepler|weightlessness|geo-stationary|moon",
"Mechanical Properties of Solids": "stress|strain|elastic|young's modulus|bulk modulus|shear modulus|poisson|plastic deformation",
"Mechanical Properties of Fluids": "viscosity|bernoulli|surface tension|capillary|fluid|pressure|streamline|hydraulic|buoyancy|float",
"Thermal Properties of Matter": "temperature|thermal expansion|specific heat|calorimetry|conduction|radiation|newton's law of cooling|gilbs|thermometer|latent heat",
"Thermodynamics": "heat engine|entropy|carnot|adiabatic|isothermal|first law|second law|heat capacity|thermodynamic|cyclic process",
"Kinetic Theory": "kinetic theory|rms speed|mean free path|boltzmann|gas molecule|root mean square|pressure of gas|degrees of freedom",
"Oscillations": "simple harmonic|shm|oscillation|spring-mass|pendulum|time period|amplitude|frequency|damped|forced oscillation",
"Waves": "wave|sound|doppler|sonic|string|speed of sound|node|antinode|standing wave|pitch|echo|ultrasonic",
"Electric Charges and Fields": "electric field|coulomb|charge|gauss|dipole|electric flux|point charge|linear charge",
"Electrostatic Potential and Capacitance": "potential|capacitor|capacitance|dielectric|electric potential|energy stored|parallel plate",
"Current Electricity": "current|resistance|ohm|meter|bridge|fuse|cell|emf|resistivity|potentiometer|galvanometer|ammeter|voltmeter|heating effect",
"Moving Charges and Magnetism": "magnetic field|lorentz|cyclotron|current carrying|charged particle|solenoid|toroid|moving charge|ni collinear",
"Magnetism and Matter": "bar magnet|earth's magnetic|paramagnetic|ferromagnetic|diamagnetic|magnetic moment|magnetism|declination|inclination",
"Electromagnetic Induction": "induction|faraday|lenz|transformer|eddy current|induced emf|self inductance|mutual inductance|ac generator",
"Alternating Current": "alternating current|ac circuit|reactance|resonance|lcr|rms current|power factor|transformer|impedance",
"Electromagnetic Waves": "electromagnetic wave|spectrum|displacement current|radio wave|microwave|infrared|ultraviolet|x-ray|gamma ray|speed of light",
"Ray Optics and Optical Instruments": "lens|mirror|refraction|total internal reflection|prism|rainbow|microscope|telescope|reflection|focal length|refractive index|dispersion",
"Wave Optics": "interference|diffraction|polarisation|polarization|young's double slit|coherent|fringe|slit|brewster",
"Dual Nature of Radiation and Matter": "photoelectric|de broglie|photon|matter wave|einstein|stopping potential|work function|threshold frequency",
"Atoms": "bohr|hydrogen spectrum|energy level|alpha particle scattering|atomic spectra|ground state|excited state|rydberg|atom model",
"Nuclei": "nucleus|nuclear|radioactive|half life|binding energy|fission|fusion|alpha decay|beta decay|gamma decay|isotope",
"Semiconductor Electronics": "semiconductor|diode|transistor|p-n junction|logic gate|led|rectifier|doping|intrinsic|extrinsic|amplifier",
},
"Chemistry": {
"Some Basic Concepts of Chemistry": "mole|molar mass|stoichiometry|empirical formula|avogadro|percentage composition|limiting reagent|molecular formula",
"Structure of Atom": "orbital|quantum number|electron configuration|hydrogen spectrum|bohr|shielding|electronic configuration|subshell|photoelectric|atomic spectrum|spin quantum",
"Classification of Elements and Periodicity in Properties": "ionization enthalpy|electronegativity|periodic table|atomic radius|periodic|electron gain enthalpy|valency|diagonal relationship",
"Chemical Bonding and Molecular Structure": "hybridisation|hybridization|covalent|ionic bond|molecular orbital|vsepr|sigma|pi bond|bond angle|dipole moment|resonance|octet| Lewis",
"States of Matter": "gas law|ideal gas|compressibility|van der waals|kinetic energy of gas|boyle|charles|real gas|critical temperature|liquid state",
"Thermodynamics": "enthalpy|entropy|gibbs|heat of reaction|hess|spontaneous|free energy|standard enthalpy|bond enthalpy|thermodynamic equilibrium",
"Equilibrium": "equilibrium constant|le chatelier|ph|buffer|acid|base|solubility product|ionisation constant|common ion|degree of dissociation|ksp|weak acid|weak base",
"Redox Reactions": "oxidation|reduction|redox|disproportionation|oxidising agent|reducing agent|oxidation number|electronegativity scale",
"Hydrogen": "hydrogen|heavy water|hydride|isotope of hydrogen|hydrogen bond",
"The s-Block Elements": "alkali metal|alkaline earth|lithium|beryllium|sodium|calcium|magnesium|potassium|s-block|flame colour|water soluble",
"The p-Block Elements (Class 11)": "boron|aluminium|carbon family|silicon|nitrogen|phosphorus|oxygen family|sulphur|halogen|group 13|group 14|group 15|group 16|group 17",
"Organic Chemistry: Some Basic Principles and Techniques": "nomenclature|isomer|reagent|reaction mechanism|inductive effect|resonance effect|homolytic|heterolytic|electromeric|iupac|functional group|nucleophile|electrophile|chromatography",
"Hydrocarbons": "alkane|alkene|alkyne|benzene|aromatic|ozonolysis|substituted|butane|ethene|ethyne|cyclohexane|free radical|markovnikov",
"Environmental Chemistry": "pollution|greenhouse|ozone|water hardness|eutrophication|smog|environmental|global warming|acid rain|bod",
"The Solid State": "unit cell|crystal lattice|packing|cubic|density of crystal|crystal structure|face centred|body centred|ionic crystal|coordination number in crystal",
"Solutions": "solution|concentration|molarity|molality|raoult|azeotrope|colligative|osmosis|mole fraction|vapour pressure|boiling point elevation|freezing point depression",
"Electrochemistry": "electrode|cell potential|galvanic|electrolysis|nernst|conductivity|electrochemical|standard electrode|dry cell|fuel cell|corrosion|faraday",
"Chemical Kinetics": "rate constant|reaction rate|half life|activation energy|arrhenius|order of reaction|molecularity|first order|zero order|rate law|collision theory",
"Surface Chemistry": "colloid|adsorption|catalyst|micelle|emulsion|surface chemistry|lyophilic|lyophobic|tyndall|electrophoresis|gold number",
"General Principles and Processes of Isolation of Elements": "mineral|ore|metallurgy|slag|flux|electromagnetic separation|roasting|calcination|reduction of oxide|concentration of ore",
"The p-Block Elements (Class 12)": "nitrogen family|halogen|noble gas|interhalogen|xenon|phosphorus halide|hydrides of nitrogen|ozone|sulphuric acid|bleaching powder|group 18",
"The d- and f-Block Elements": "transition metal|lanthanoid|actinoid|d-block|oxidation state|chromium|manganese|copper|zinc|iron|lanthanide|actinide|colour of ion",
"Coordination Compounds": "coordination compound|ligand|complex|cft|chelates|coordination number|central metal|oxidation state of metal|geometric isomer|optical isomer|magnetic nature",
"Haloalkanes and Haloarenes": "haloalkane|haloarene|alkyl halide|sn1|sn2|chlorobenzene|alkyl chloride|nucleophilic substitution|elimination",
"Alcohols, Phenols and Ethers": "alcohol|phenol|ether|ethanol|dehydration|oxidation of alcohol|grignard|ether linkage",
"Aldehydes, Ketones and Carboxylic Acids": "aldehyde|ketone|carboxylic acid|aldol|cannizzaro|acetone|formaldehyde|benzoic acid|oxidation of aldehyde|reduction of ketone",
"Amines": "amine|basicity|diazonium|amide|primary amine|secondary amine|tert-amine|aniline|quaternary ammonium",
"Biomolecules": "amino acid|protein|carbohydrate|enzyme|dna|glucose|vitamin|starch|cellulose|fructose|nucleoside|peptide|lipid",
"Polymers": "polymer|monomer|plastic|rubber|polymerisation|polyethene|nylon|polyester|bakelite|biodegradable",
"Chemistry in Everyday Life": "drug|medicine|antibiotic|detergent|food additive|analgesic|antiseptic|antacid|sulphur drug|preservative",
},
"Biology": {
"The Living World": "nomenclature|binomial|taxonomy|species|herbarium|identification|classification of living|naming",
"Biological Classification": "virus|viroid|prion|fungi|bacteria|algae|protista|monera|mycoplasma|actinomycete|eubacteria|archaea|lichen|mould|yeast",
"Plant Kingdom": "bryophyte|pteridophyte|gymnosperm|angiosperm|moss|fern|mycorrhiza|liverwort|plant kingdom|conifer|cycas|pine|algae",
"Animal Kingdom": "phylum|coelom|symmetry|porifera|cnidaria|annelida|arthropoda|chordate|mollusca|echinodermata|platyhelminthes|nematoda|vertebrate|invertebrate|animal kingdom",
"Morphology of Flowering Plants": "root|stem|leaf|flower|inflorescence|venation|phyllotaxy|flower structure|modified root|modified stem|leaf morphology",
"Anatomy of Flowering Plants": "xylem|phloem|cambium|bulliform|anatomy|vascular bundle|tissue system|pith|medulla|secondary growth|annual ring",
"Structural Organisation in Animals": "cockroach|earthworm|frog|epithelium|connective tissue|muscle tissue|nervous tissue|structural organisation|integumentary",
"Cell: The Unit of Life": "cell organelle|mitochondria|chloroplast|ribosome|lysosome|cell membrane|golgi|nucleus|cell wall|cytoplasm|endoplasmic reticulum|cell theory|peroxisome|centrosome",
"Biomolecules": "enzyme|protein|carbohydrate|lipid|nucleic acid|lectin|amino acid|biomolecule|glycosidic|peptide bond|tertiary structure|denaturation",
"Cell Cycle and Cell Division": "cell cycle|mitosis|meiosis|chromosome|interphase|chromatid|centriole|prophase|metaphase|anaphase|cytokinesis",
"Transport in Plants": "transpiration|water potential|stomata|phloem transport|xylem transport|mineral transport|translocation|guttation|root pressure|osmosis in plant",
"Mineral Nutrition": "mineral|nitrogen fixation|nitrification|mycorrhiza|deficiency|micronutrient|macronutrient|legume|nodulation|phosphorus uptake",
"Photosynthesis in Higher Plants": "photosynthesis|calvin cycle|chlorophyll|light reaction|rubisco|stomata|photorespiration|carbon fixation|hill reaction|photophosphorylation|leaf chloroplast",
"Respiration in Plants": "glycolysis|respiration|krebs|atp|respiratory quotient|fermentation|citric acid cycle|oxidative phosphorylation|anaerobic respiration|pyruvate",
"Plant Growth and Development": "hormone|auxin|gibberellin|cytokinin|abscisic acid|photoperiodism|vernalisation|ethylene|plant growth|apical dominance|senescence|dormancy",
"Digestion and Absorption": "digestion|stomach|intestine|pancreas|liver|absorption|salivary|gastrointestinal|pepsin|trypsin|bile|villus|digestive",
"Breathing and Exchange of Gases": "lung|breathing|respiratory|alveoli|lung volume|hemoglobin|trachea|diaphragm|inspiration|expiration|oxygen dissociation",
"Body Fluids and Circulation": "blood|heart|cardiac|circulation|lymph|ecg|artery|vein|blood pressure|double circulation|valve|plasma",
"Excretory Products and Their Elimination": "kidney|urine|nephron|dialysis|excretion|urea|ureter|bladder|glomerulus|filtration|reabsorption|osmoregulation",
"Locomotion and Movement": "muscle|skeleton|bone|joint|movement|actin|myosin|skeletal system|tendon|ligament|cartilage|muscular disorder|sliding filament",
"Neural Control and Coordination": "neuron|brain|nerve|hypothalamus|eye|synapse|reflex|spinal cord|dendrite|axon|neurotransmitter|sensory receptor|vision|cochlea",
"Chemical Coordination and Integration": "hormone|thyroid|insulin|adrenal|pituitary|steroid|diabetes|parathyroid|pineal|endocrine|glucagon|growth hormone|receptor",
"Reproduction in Organisms": "reproduction|parthenogenesis|fission|budding|vegetative propagation|regeneration|asexual reproduction|sexual reproduction in organisms",
"Sexual Reproduction in Flowering Plants": "pollination|fertilization|seed|placentation|embryo|flower|pollen|ovule|anther|double fertilization|endosperm|fruit",
"Human Reproduction": "fertilization|reproductive system|menstrual|sperm|ovum|implantation|seminal|ovary|testis|gestation|placenta|parturition|lactation",
"Reproductive Health": "contraceptive|std|aids|population|infertility|sterilization|condom|birth control|hiv|reproductive health|amniocentesis",
"Principles of Inheritance and Variation": "genetic|mendel|inheritance|dominance|chromosomal disorder|sex determination|pedigree|genotype|phenotype|linkage|recombination|incomplete dominance|mutation|down syndrome|haemophilia",
"Molecular Basis of Inheritance": "dna|gene|genetic code|transcription|translation|lac operon|nucleotide|replication|messenger rna|ribosomal rna|transfer rna|promoter|intron|exon|plasmid|human genome",
"Evolution": "evolution|natural selection|hardy-weinberg|mutation|speciation|human evolution|darwin|lamarck|adaptation|gene flow|genetic drift|fossil|organic evolution|industrial melanism",
"Human Health and Disease": "disease|immunity|antibody|vaccine|typhoid|malaria|cancer|allergy|hiv|aids|infectious|pathogen|interferon|lymphocyte|autoimmune|genital|drug|heroin|asthma|tuberculosis",
"Strategies for Enhancement in Food Production": "crop|bt toxin|biocontrol|golden rice|inbreeding|hybridisation|plant breeding|animal husbandry|pisciculture|apiculture|dairy|biofortification|tissue culture",
"Microbes in Human Welfare": "microbe|bacteria|fermentation|curd|statins|bioreactor|nitrification|microbes in human welfare|biofertilizer|biopesticide|antibiotics production|sewage treatment",
"Biotechnology: Principles and Processes": "restriction enzyme|dna isolation|clone|vector|pcr|gel electrophoresis|biotech|competent host|recombinant dna|expression vector|biolistic|disarmed retrovirus",
"Biotechnology and Its Applications": "gm crop|gene therapy|insulin production|transgenic|biosensor|bt cotton|gene targeted|molecular diagnosis|dna fingerprinting|biotechnology and its application",
"Organisms and Populations": "population|habitat|niche|population density|age pyramid|ecological|adaptation|overlapping|mutualism|commensalism|parasitism|predation|competition",
"Ecosystem": "ecosystem|food chain|ecological pyramid|energy flow|decomposition|productivity|food web|trophic level|primary production|secondary production|ecological succession",
"Biodiversity and Conservation": "biodiversity|conservation|species diversity|hotspot|biosphere reserve|red data book|wildlife sanctuary|national park|in situ|ex situ|gene bank|endemic|extinction",
"Environmental Issues": "pollution|ozone|global warming|greenhouse|plastic|nuclear waste|eutrophication|air pollution|water pollution|solid waste|montreal protocol|noise pollution",
},
}

BROKEN = re.compile("[\ue000-\uf8ff\ufffd]|\\(cid:")
MARKER = re.compile(r"\(([A-D])\)")
SECTION_RE = re.compile(r"^(Biology|Chemistry|Physics|Out of syllabus)\s+(\d+)\s+questions?$")


def clean(s):
    s = str(s or "").replace("Open solution", "")
    # ExamGOAL footers often get glued to the last option.
    s = re.split(r"(?:pdf\.questions\.examgoal\.com|Solutions:\s*questions\.examside\.com|Page\s+\d+\s*/\s*\d+)", s)[0]
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def tag(subject, text):
    """Return (chapter, topic, difficulty). No guess is used for the answer."""
    low = " ".join(text.lower().split())
    best, best_score, best_kw = None, 0, None
    for chapter, words in KW[subject].items():
        score = 0
        hit = None
        for kw in words.split("|"):
            kw = kw.strip()
            if not kw:
                continue
            if re.search(r"(?<![a-z])" + re.escape(kw) + r"(?![a-z])", low):
                score += 1 + min(len(kw), 20) / 40.0
                if hit is None or len(kw) > len(hit):
                    hit = kw
        if score > best_score:
            best, best_score, best_kw = chapter, score, hit
    if best is None:
        best = {
            "Physics": "Units and Measurements",
            "Chemistry": "Some Basic Concepts of Chemistry",
            "Biology": "The Living World",
        }[subject]
        best_kw = "general"
    hard_words = ("match the", "assertion", "consider the following",
                  "which of the following statements", "given below", "choose the correct")
    if len(text) > 480 or any(w in low for w in hard_words):
        difficulty = "hard"
    elif len(text) < 200 and "following" not in low:
        difficulty = "easy"
    else:
        difficulty = "medium"
    return best, (best_kw or "general")[:40], difficulty


def parse(text):
    blocks, current, section = [], None, None
    stop = len(text)
    k = text.rfind("Answer Key")
    if k > 0:
        stop = k
    for raw in text[:stop].splitlines():
        line = raw.strip()
        if not line or line.startswith("=== PAGE") or line in NOISE_EXACT:
            continue
        if line.startswith(("Keep practising", "Chapter-wise PYQs", "pdf.questions.examgoal.com",
                            "Solutions: questions.examside.com", "Thesequestionsareontopics")):
            continue
        ms = SECTION_RE.match(line)
        if ms:
            section = ms.group(1)
            continue
        m = re.match(r"^Q(\d+)\.\s*MCQ(.*)$", line)
        if m:
            if current:
                blocks.append(current)
            sm = re.search(r"(Biology|Chemistry|Physics|Botany|Zoology)", m.group(2), re.I)
            current = {
                "q_no": int(m.group(1)),
                "header_subject": ("Biology" if sm.group(1).lower() in ("botany", "zoology")
                                   else sm.group(1).capitalize()) if sm else None,
                "section": section,
                "lines": [],
            }
        elif current is not None:
            current["lines"].append(line)
    if current:
        blocks.append(current)

    out = []
    for b in blocks:
        raw_text = "\n".join(b["lines"])
        hits = [(m.start(), m.group(1)) for m in MARKER.finditer(raw_text)]
        best = None
        for i, (pos, letter) in enumerate(hits):
            if letter != "A":
                continue
            seq, positions = ["A"], [pos]
            for p2, l2 in hits[i + 1:]:
                if len(seq) == 4:
                    break
                if l2 == "BCD"[len(seq) - 1]:
                    seq.append(l2)
                    positions.append(p2)
            if len(seq) == 4:
                best = positions
                break
        if best:
            qt = raw_text[:best[0]].strip()
            opts = []
            for j, p in enumerate(best):
                end = best[j + 1] if j + 1 < 4 else len(raw_text)
                val = re.sub(r"\s*\n\s*", " ", raw_text[p + 3:end])
                opts.append(re.sub(r"\s{2,}", " ", val).strip())
        else:
            qt, opts = raw_text.strip(), None
        subj = b["header_subject"] or (
            b["section"] if b["section"] in ("Biology", "Chemistry", "Physics") else None)
        qt = clean(qt)
        opts = [clean(o) for o in opts] if opts else None

        def bare(o):
            return re.sub(r"^\s*\([0-9A-Da-d]\)\s*", "", o or "").strip()
        bad = (not opts or len(opts) != 4 or any(len(bare(o)) <= 1 for o in opts)
               or BROKEN.search(qt) or any(BROKEN.search(o) for o in opts)
               or "examgoal.com" in qt or len(qt) < 12)
        out.append({
            "q_no": b["q_no"], "subject": subj or "Biology",
            "question": qt, "options": opts,
            "bad": bool(bad), "section": b["section"],
        })
    return out


def read_key(text):
    k = text.rfind("Answer Key")
    if k < 0:
        return {}, set()
    part = text[k:].split("For numerical answers", 1)[0]
    ambiguous = {int(n) for n in re.findall(r"\b(\d{1,3})\.\s*[A-D]\s*,\s*[A-D]", part)}
    answers = {}
    for num, letter in re.findall(r"\b(\d{1,3})\.\s*([A-D])\b", part):
        n = int(num)
        if n not in ambiguous and n not in answers:
            answers[n] = "ABCD".index(letter) + 1
    return answers, ambiguous


def crop_question(doc, n, end_loc):
    def loc(query):
        for i, page in enumerate(doc):
            r = page.search_for(query)
            if r:
                return i, r[0].y0
        return None, None
    p0, y0 = loc(f"Q{n}. MCQ")
    if p0 is None:
        return None
    pn, yn = end_loc
    if pn is None or pn < p0 or (pn == p0 and (yn or 0) <= y0):
        pn, yn = loc(f"Q{n + 1}. MCQ") if n < 180 else (None, None)
    if pn is None:
        pn, yn = doc.page_count - 1, doc[-1].rect.y1
    clips = []
    if p0 == pn:
        clips.append((p0, pymupdf.Rect(0, max(0, y0 - 8), doc[p0].rect.x1, max(y0 + 10, yn - 8))))
    else:
        clips.append((p0, pymupdf.Rect(0, max(0, y0 - 8), doc[p0].rect.x1, doc[p0].rect.y1)))
        for p in range(p0 + 1, pn):
            clips.append((p, doc[p].rect))
        clips.append((pn, pymupdf.Rect(0, doc[pn].rect.y0, doc[pn].rect.x1, yn - 8)))
    parts = []
    for pno, rect in clips:
        pix = doc[pno].get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=rect, alpha=False)
        parts.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    if not parts:
        return None
    w = max(p.width for p in parts)
    canvas = Image.new("RGB", (w, sum(p.height for p in parts)), "white")
    y = 0
    for p in parts:
        canvas.paste(p, (0, y))
        y += p.height
    rel = f"images/{STEM}_q{n}.png"
    canvas.save(IMG / f"{STEM}_q{n}.png")
    return rel


def run(cmd):
    print("   $", " ".join(str(x) for x in cmd))
    r = subprocess.run(cmd, cwd=ROOT, text=True, encoding="utf-8",
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    lines = [ln for ln in (r.stdout or "").splitlines() if ln.strip()]
    for ln in lines[-12:]:
        print("     ", ln)
    if r.returncode != 0:
        raise RuntimeError("command failed: " + " ".join(str(x) for x in cmd))


def process(filename):
    global STEM
    m = re.match(r"^(AIPMT|NEET)_(\d{4})(?:_(.+?))?_English\.pdf$", filename)
    if not m:
        print(f"SKIP (name not recognised): {filename}")
        return
    exam, year, code = m.group(1), int(m.group(2)), m.group(3) or ""
    STEM = f"{exam}_{year}" + (f"_{code}" if code else "")
    txt_path = EX / (Path(filename).stem + ".txt")
    if not txt_path.exists() or txt_path.stat().st_size < 2000:
        run([PY, "scripts/pdf_tools.py", "text", f"qution paper/{filename}"])
    text = txt_path.read_text(encoding="utf-8")

    questions = parse(text)
    answers, ambiguous = read_key(text)
    print(f"\n{'='*70}\n{filename} -> {exam} {year} ({code or 'no code'})")
    print(f"   parsed {len(questions)} questions | key entries {len(answers)} "
          f"| ambiguous key {sorted(ambiguous)}")

    # End of the paper = answer-key heading in the PDF.
    doc = pymupdf.open(PDF_DIR / filename)
    key_page, key_y = None, None
    for i, page in enumerate(doc):
        r = page.search_for("Answer Key")
        if r:
            key_page, key_y = i, r[0].y0
            break
    end_loc = (key_page, key_y)

    batches, image_items = {}, []
    for q in questions:
        n, subj = q["q_no"], q["subject"]
        chapter, topic, diff = tag(subj, q["question"] + " " + " ".join(q["options"] or []))
        item = {
            "q_no": n, "subject": subj, "chapter": chapter, "topic": topic,
            "difficulty": diff, "question": q["question"],
            "options": ["A", "B", "C", "D"] if q["bad"] else q["options"],
            "answer": answers.get(n),
            "needs_image": q["bad"], "image": None,
            "confidence": "low" if q["bad"] else "high",
            "notes": ("Options/figure missing from text; full question cropped from the PDF. "
                      "Verify before use." if q["bad"] else
                      ("Out-of-syllabus question in the source paper." if q["section"] == "Out of syllabus" else "")),
        }
        if q["bad"]:
            rel = crop_question(doc, n, end_loc)
            if rel:
                item["image"] = rel
                image_items.append(item)
                continue          # only the cropped, low-confidence copy is stored
            print("   ! could not crop Q", n, "- holding it back")
            continue              # never store a damaged question as normal text
        batches.setdefault(subj, []).append(item)

    paper = {"exam": exam, "year": year, "paper_code": code,
             "expected_questions": max(q["q_no"] for q in questions),
             "source_file": filename}
    batch_files = []
    for subj, items in batches.items():
        path = EX / f"{STEM}_{subj.lower()}.json"
        path.write_text(json.dumps({"paper": paper, "questions": items},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
        batch_files.append(path)
    if image_items:
        path = EX / f"{STEM}_image_questions.json"
        path.write_text(json.dumps({"paper": paper, "questions": image_items},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
        batch_files.append(path)

    stored_nos = {it["q_no"] for items in batches.values() for it in items}
    stored_nos |= {it["q_no"] for it in image_items}
    keyfile = EX / f"{STEM}_answer_key.json"
    keyfile.write_text(json.dumps({
        "exam": exam, "year": year, "paper_code": code,
        "answers": {str(k): v for k, v in answers.items() if k in stored_nos},
        "dropped": [],
    }, indent=2), encoding="utf-8")

    print(f"   batches: " + ", ".join(f"{s}={len(v)}" for s, v in batches.items()))
    print(f"   cropped/held back: {len(image_items)} | tagged: "
          f"{sum(len(v) for v in batches.values())}")
    run([PY, "scripts/ingest.py"] + [str(p.relative_to(ROOT)) for p in batch_files])
    run([PY, "scripts/set_answers.py", str(keyfile.relative_to(ROOT))])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", nargs="*", help="PDF file name(s) inside 'qution paper'")
    ap.add_argument("--all", action="store_true", help="process every unprocessed paper")
    args = ap.parse_args()
    EX.mkdir(parents=True, exist_ok=True)
    IMG.mkdir(parents=True, exist_ok=True)
    if args.all:
        files = sorted(p.name for p in PDF_DIR.glob("*.pdf") if p.name not in SKIP_FILES)
    elif args.file:
        files = args.file
    else:
        ap.error("give a PDF file name or --all")
    failed = []
    for f in files:
        if not (PDF_DIR / f).exists():
            print("MISSING:", f)
            continue
        try:
            process(f)
        except Exception as exc:
            print(f"ERROR in {f}: {type(exc).__name__}: {exc}")
            failed.append(f)
    print("\nDONE. Run: python scripts/stats.py overview")
    if failed:
        print("FAILED FILES (not stored):", ", ".join(failed))


if __name__ == "__main__":
    main()
