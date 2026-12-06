"""Re-tag only questions that fell into a default chapter. Changes chapter/topic only."""
import json, re, sqlite3, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

# Extra, broader keywords. Exact phrase = strong hit; most words present = weaker hit.
EXTRA = {
"Biology": {
"Biological Classification": "taxonomic|taxonomy|hierarchical|taxon|kingdom|phylum|genus|species|class order family|five kingdom|monera|protista|fungi|virus|viroid|prion|lichen|mycoplasma",
"Evolution": "homologous|analogous|vestigial|fossil|mutation|natural selection|darwin|lamarck|speciation|adaptive radiation|industrial melanism|evolutionary|phylogeny|origin of life",
"Human Reproduction": "corpus luteum|graafian|ovulation|menstrual|endometrium|fallopian|vas deferens|seminal vesicle|spermatozoa|oogenesis|spermatogenesis|placenta|gestation|parturition|lactation",
"Microbes in Human Welfare": "gobar gas|biogas|cow dung|methane|bioreactor|fermentation|curd|cheese|bread|food processing|sewage|effluent|biofertilizer|biopesticide|statins|cyclosporin",
"Mineral Nutrition": "leguminous|nodule|rhizobium|nitrogen fixation|nitrate|ammonium|micronutrient|macronutrient|deficiency symptom|hydroponics|mycorrhiza|phosphorus uptake",
"Molecular Basis of Inheritance": "mutagen|induced mutation|radiations|alkaloid|mustard oil|genetic code|messenger|ribosomal|transfer rna|promoter|operator|intron|exon|plasmid|recombinant|human genome|dna fingerprint",
"Plant Kingdom": "cycas|pine|conifer|fern|moss|liverwort|bryophyte|pteridophyte|gymnosperm|angiosperm|algae|chlorophyceae|phaeophyceae|rhodophyceae|isogamy|oogamy",
"Animal Kingdom": "coelom|acoelom|pseudocoel|bilateral|radial symmetry|porifera|cnidaria|platyhelminthes|nematoda|annelida|arthropoda|mollusca|echinodermata|chordate|notochord|vertebrate|invertebrate",
"Cell: The Unit of Life": "organelle|membrane|cytoplasm|nucleolus|chromatin|ribosome|golgi|lysosome|peroxisome|glyoxysome|mitochondrion|chloroplast|centrosome|cytoskeleton|flagella|cilia",
"Human Health and Disease": "pathogen|infection|immune|antibody|antigen|vaccine|lymphocyte|interferon|allergy|autoimmune|cancer|tumour|carcinogen|hiv|aids|malaria|typhoid|tuberculosis|cholera|asthma|genital herpes",
"Principles of Inheritance and Variation": "mendel|cross|hybrid|genotype|phenotype|allele|dominant|recessive|linkage|recombination|pedigree|haemophilia|colour blindness|down syndrome|turner|klinefelter|sex determination|incomplete dominance|codominance",
"Biotechnology: Principles and Processes": "restriction|endonuclease|ligase|vector|clone|pcr|electrophoresis|competent|biolistic|expression|recombinant|plasmid|gene gun|disarmed",
"Strategies for Enhancement in Food Production": "plant breeding|animal husbandry|pisciculture|apiculture|dairy|biofortification|tissue culture|golden rice|bt cotton|hybrid seed|inbreeding|outbreeding|crop improvement",
"Ecosystem": "food chain|food web|trophic|productivity|decomposition|energy flow|ecological pyramid|succession|litter|detritus|primary production|secondary production|biogeochemical",
"Biodiversity and Conservation": "biodiversity|hotspot|biosphere reserve|wildlife sanctuary|national park|red data book|gene bank|endemic|extinct|endangered|in situ|ex situ|conservation",
"Environmental Issues": "pollution|ozone|greenhouse|global warming|plastic|nuclear waste|eutrophication|solid waste|noise|montreal|kyoto|air quality|water quality",
"Neural Control and Coordination": "neuron|dendrite|axon|synapse|neurotransmitter|brain|spinal cord|hypothalamus|cerebellum|cerebrum|medulla|eye|retina|cochlea|olfactory|reflex arc|nerve impulse",
"Chemical Coordination and Integration": "hormone|endocrine|thyroid|thyroxine|insulin|glucagon|adrenal|pituitary|parathyroid|pineal|growth hormone|steroid|glucocorticoid|mineralocorticoid|diabetes",
"Body Fluids and Circulation": "blood|heart|cardiac|artery|vein|lymph|plasma|platelet|ecg|blood pressure|circulation|valve|haemoglobin|oxygen carrying|double circulation",
"Digestion and Absorption": "digest|stomach|intestine|pancreas|liver|bile|pepsin|trypsin|lipase|amylase|villus|absorption|saliva|oesophagus|rectum",
"Excretory Products and Their Elimination": "kidney|nephron|urine|urea|glomerulus|filtration|reabsorption|secretion|dialysis|ureter|bladder|osmoregulation|excretory",
"Respiration in Plants": "glycolysis|pyruvate|krebs|citric acid|atp|fermentation|respiratory quotient|oxidative phosphorylation|anaerobic|aerobic|electron transport|respiration",
"Photosynthesis in Higher Plants": "photosynthesis|chlorophyll|rubisco|calvin|light reaction|dark reaction|photorespiration|carbon fixation|photophosphorylation|stomata|chloroplast|hill reaction",
"Plant Growth and Development": "auxin|gibberellin|cytokinin|abscisic|ethylene|photoperiod|vernalisation|apical dominance|senescence|dormancy|plant hormone|growth regulator|flower induction",
"Transport in Plants": "xylem|phloem|transpiration|translocation|water potential|root pressure|guttation|stomatal|osmosis|diffusion|mineral transport|ascent of sap",
"Sexual Reproduction in Flowering Plants": "pollination|pollen|ovule|anther|fertilization|endosperm|placentation|seed|fruit|embryo|double fertilization|self incompatibility|apomixis|parthenocarpy",
"Locomotion and Movement": "muscle|actin|myosin|skeletal|bone|cartilage|joint|tendon|ligament|sliding filament|contractile|myofibril|sarcolemma|muscular dystrophy",
"Reproductive Health": "contraceptive|contraception|sterilization|condom|birth control|infertility|amniocentesis|std|sexually transmitted|aids|population explosion|family planning",
"Cell Cycle and Cell Division": "mitosis|meiosis|interphase|prophase|metaphase|anaphase|telophase|cytokinesis|chromosome|chromatid|centriole|cell cycle|g1 phase|s phase|g2 phase",
"Biomolecules": "amino acid|protein|carbohydrate|lipid|enzyme|glycosidic|peptide bond|starch|cellulose|glucose|fructose|sucrose|nucleotide|nucleoside|vitamin|denaturation|tertiary structure",
"Structural Organisation in Animals": "cockroach|earthworm|frog|epithelial|connective tissue|muscle tissue|nervous tissue|integument|structur|organism",
"Anatomy of Flowering Plants": "bulliform|xylem|phloem|cambium|vascular bundle|pith|medulla|secondary growth|annual ring|tissue system|ground tissue|epidermis",
"Morphology of Flowering Plants": "root|stem|leaf|flower|inflorescence|venation|phyllotaxy|modified|taproot|fibrous root|herb|shrub|tree",
"The Living World": "binomial|nomenclature|herbarium|identification|classification|species|naming|taxonomic category|living world|systematics",
"Organisms and Populations": "population|habitat|niche|age pyramid|population density|natality|mortality|mutualism|commensalism|parasitism|predation|competition|ecological adaptation",
"Biotechnology and Its Applications": "transgenic|gene therapy|molecular diagnosis|biosensor|bt|gene targeted|knockout|insulin production|vaccine production|dna probe",
},
"Chemistry": {
"Some Basic Concepts of Chemistry": "mole|molar mass|moles|stoichiometry|empirical formula|molecular formula|avogadro|percentage composition|limiting reagent|atomic mass|equivalent weight|urea|number of atoms|number of molecules",
"Structure of Atom": "orbital|quantum number|electron configuration|electronic configuration|subshell|spin|bohr|hydrogen spectrum|photoelectric|atomic spectrum|rydberg|shielding|de broglie|wavelength of electron|angular momentum",
"Chemical Bonding and Molecular Structure": "bond dissociation|bond energy|bond length|bond angle|hybridisation|hybridization|covalent|ionic|molecular orbital|vsepr|sigma|pi|dipole moment|electronegativity|octet|lewis|resonance|shape of molecule|geometry",
"Classification of Elements and Periodicity in Properties": "periodic|ionization enthalpy|electronegativity|electron gain|atomic radius|ionic radius|valency|diagonal relationship|group 1|group 2|periodicity|periodic table|metallic character",
"States of Matter": "ideal gas|real gas|van der waals|compressibility|boyle|charles|gay lussac|critical temperature|liquid state|gas law|vapour pressure|surface tension|viscosity of gas",
"Thermodynamics": "enthalpy|entropy|gibbs|spontaneous|hess|heat of reaction|bond enthalpy|isothermal|adiabatic|isochoric|isobaric|heat engine|carnot|first law|second law|internal energy|heat capacity|work done",
"Equilibrium": "equilibrium|le chatelier|ph|buffer|acid|base|ionisation constant|solubility product|common ion|dissociation constant|weak acid|weak base|hydrolysis|ksp|ka|kb|pka|degree of ionization",
"Redox Reactions": "oxidation|reduction|redox|oxidizing|reducing|oxidising|disproportionation|oxidation number|oxidation state|electron transfer|galvanic",
"Hydrogen": "hydrogen|heavy water|hydride|isotope|hydrogen peroxide|water molecule|h2",
"The s-Block Elements": "alkali|alkaline earth|lithium|sodium|potassium|beryllium|magnesium|calcium|flame colour|soluble in water|hydroxide|carbonate|bicarbonate|s-block",
"The p-Block Elements (Class 11)": "boron|aluminium|carbon family|silicon|nitrogen|phosphorus|oxygen family|sulphur|halogen|fluorine|chlorine|bromine|iodine|group 13|group 14|group 15|group 16|group 17|oxide|acidic oxide|basic oxide|amphoteric oxide",
"Organic Chemistry: Some Basic Principles and Techniques": "nomenclature|isomer|reagent|mechanism|inductive|resonance effect|homolytic|heterolytic|electromeric|iupac|functional group|nucleophile|electrophile|chromatography|distillation|crystallization|major product|reaction sequence|product z|intermediate|carbocation|free radical",
"Hydrocarbons": "alkane|alkene|alkyne|benzene|aromatic|ozonolysis|butane|ethene|ethyne|cyclohexane|markovnikov|substituted|nitration|halogenation|aromatic ring|unsaturated",
"Environmental Chemistry": "pollution|greenhouse|ozone|water hardness|eutrophication|smog|environment|global warming|acid rain|bod|district heating|photochemical smog",
"The Solid State": "unit cell|crystal|lattice|packing|cubic|body centered|face centered|corner atom|density of crystal|coordination number|ionic crystal|metallic crystal|schottky|frenkel|semiconductor crystal",
"Solutions": "solution|concentration|molarity|molality|mole fraction|raoult|azeotrope|colligative|osmosis|osmotic pressure|vapour pressure|boiling point elevation|freezing point depression|solubility|dilute|concentrated|distillation",
"Electrochemistry": "electrode|cell potential|galvanic|electrolytic|electrolysis|nernst|conductivity|electrochemical|standard electrode|dry cell|fuel cell|corrosion|faraday|coulometer|silver displaced|quantity of electricity|current passed|equivalent weight",
"Chemical Kinetics": "rate constant|rate law|reaction rate|half life|activation energy|arrhenius|order of reaction|molecularity|first order|zero order|second order|collision theory|catalyst",
"Surface Chemistry": "colloid|adsorption|absorption|catalyst|micelle|emulsion|lyophilic|lyophobic|tyndall|electrophoresis|gold number|gel|sol|surface chemistry",
"General Principles and Processes of Isolation of Elements": "mineral|ore|metallurgy|slag|flux|roasting|calcination|smelting|reduction of oxide|concentration of ore|electromagnetic separation|leaching|flux|gangue",
"The p-Block Elements (Class 12)": "nitrogen family|halogen|noble gas|interhalogen|xenon|phosphorus halide|hydrides of nitrogen|ozone|sulphuric acid|bleaching powder|group 18|group 17| Xenon fluoride|interhalogen compound",
"The d- and f-Block Elements": "transition metal|lanthanoid|actinoid|d-block|chromium|manganese|copper|zinc|iron|lanthanide|actinide|colour of ion|magnetic behaviour|oxidation state|catalytic property|steel",
"Coordination Compounds": "coordination compound|ligand|complex|cft|crystal field|chelate|coordination number|central metal|geometric isomer|optical isomer|magnetic nature|hybridisation of complex|dental amalgam|zeise",
"Haloalkanes and Haloarenes": "haloalkane|haloarene|alkyl halide|sn1|sn2|chlorobenzene|alkyl chloride|nucleophilic substitution|elimination|halogen derivative|freon|ddt|chlorofluorocarbon",
"Alcohols, Phenols and Ethers": "alcohol|phenol|ether|ethanol|methanol|dehydration|oxidation of alcohol|grignard|ether linkage|benzyl alcohol|glycerol|glycol|etherification",
"Aldehydes, Ketones and Carboxylic Acids": "aldehyde|ketone|carboxylic acid|aldol|cannizzaro|acetone|formaldehyde|benzoic acid|oxidation of aldehyde|reduction of ketone|carboxyl|acid chloride|esterification|tollens|fehling",
"Amines": "amine|basicity|diazonium|amide|aniline|quaternary ammonium|nitration of amine|primary amine|secondary amine|tertiary amine|amine salt",
"Biomolecules": "amino acid|protein|carbohydrate|enzyme|dna|rna|glucose|vitamin|starch|cellulose|fructose|nucleoside|peptide|lipid|glycosidic|nucleic acid|enzyme action|denaturation",
"Polymers": "polymer|monomer|plastic|rubber|polymerisation|polyethene|nylon|polyester|bakelite|biodegradable|addition polymer|condensation polymer|natural rubber|vulcanization",
"Chemistry in Everyday Life": "drug|medicine|antibiotic|detergent|food additive|analgesic|antiseptic|antacid|preservative|sulpha drug|penicillin|aspirin|soap|surfactant|artificial sweetener",
},
"Physics": {
"Physical World": "physical world|fundamental force|unification|physics|scientist|law of nature",
"Units and Measurements": "unit|measurement|significant figure|percentage error|relative error|absolute error|vernier|screw gauge|dimension|dimensional formula|accuracy|precision|parallax|density of material|measuring instrument|error in measurement",
"Motion in a Straight Line": "straight line|velocity|acceleration|retardation|free fall|uniformly accelerated|displacement|average speed|instantaneous speed|bus|scooter|overtake|car|train|motion in one dimension|position time",
"Motion in a Plane": "projectile|relative velocity|circular motion|vector|scalar|range|maximum height|angular velocity|rain|man crossing river|boat|two dimensional motion|resultant",
"Laws of Motion": "friction|newton|inertia|momentum|inclined plane|pulley|force|coefficient of friction|impulse|centrifugal|block|surface|tension|contact force|retarding force|stopping distance",
"Work, Energy and Power": "work done|kinetic energy|potential energy|power|collision|spring|conservative force|elastic collision|horsepower|spring constant|energy stored|work-energy|stopping|bullet| Pendulum bob",
"System of Particles and Rotational Motion": "torque|moment of inertia|angular momentum|rolling|centre of mass|rotation|radius of gyration|top|spinning|disc|ring|sphere|angular acceleration|rolling without slipping",
"Gravitation": "gravitation|gravitational|planet|satellite|escape velocity|orbit|kepler|weightlessness|geostationary|moon|earth|mass of earth|orbit speed|acceleration due to gravity|g at height|g at depth",
"Mechanical Properties of Solids": "stress|strain|elastic|young's modulus|bulk modulus|shear modulus|poisson|plastic deformation|wire|elongation|load|breaking stress|compressibility of solid",
"Mechanical Properties of Fluids": "viscosity|bernoulli|surface tension|capillary|fluid|pressure|streamline|hydraulic|buoyancy|float|spray pump|holes|radius r|speed of ejection|flow rate|drop|bubble|liquid column|manometer",
"Thermal Properties of Matter": "temperature|thermal expansion|specific heat|calorimetry|conduction|radiation|newton's law of cooling|thermometer|latent heat|heat transfer|coefficient of expansion|melting point|boiling point|blackbody|emissive power|absorptive power",
"Thermodynamics": "heat engine|entropy|carnot|adiabatic|isothermal|first law|second law|heat capacity|thermodynamic|cyclic process|ideal gas|specific heat|cp|cv|heat absorbed|internal energy|p-v diagram|reversible|irreversible",
"Kinetic Theory": "kinetic theory|rms speed|mean free path|boltzmann|gas molecule|root mean square|pressure of gas|degrees of freedom|equipartition| Boyle|charles|gas law|average kinetic energy|temperature of gas",
"Oscillations": "simple harmonic|shm|oscillation|spring-mass|pendulum|time period|amplitude|frequency|damped|forced oscillation|displacement|phase|angular frequency|maximum velocity|maximum acceleration",
"Waves": "wave|sound|doppler|sonic|string|speed of sound|node|antinode|standing wave|pitch|echo|ultrasonic|transverse wave|longitudinal wave|wavelength|frequency of tuning fork|sonometer|pipe|organ pipe|resonance column",
"Electric Charges and Fields": "electric field|coulomb|charge|gauss|dipole|electric flux|point charge|linear charge|electric force|point charges|two charges|distance between charges|neutral|uniform field|electron|proton",
"Electrostatic Potential and Capacitance": "potential|capacitor|capacitance|dielectric|electric potential|energy stored|parallel plate|potential difference|equipotential|dipole moment|charge on capacitor|series combination capacitor",
"Current Electricity": "current|resistance|ohm|meter|bridge|fuse|cell|emf|resistivity|potentiometer|galvanometer|ammeter|voltmeter|heating effect|resistor|resistors|circuit|current through|combination of resistors|parallel resistance|series resistance|wire of resistance|battery|internal resistance|power dissipated|meter bridge",
"Moving Charges and Magnetism": "magnetic field|lorentz|cyclotron|current carrying|charged particle|solenoid|toroid|moving charge|force on charge|magnetic force|wire carrying current|angle with magnetic field|radial field|magnetic induction|galvanometer coil|ammeter shunt",
"Magnetism and Matter": "bar magnet|earth's magnetic|paramagnetic|ferromagnetic|diamagnetic|magnetic moment|magnetism|declination|inclination|magnetic field lines|compass|needle|magnetic dipole|curie temperature|hysteresis",
"Electromagnetic Induction": "induction|faraday|lenz|transformer|eddy current|induced emf|self inductance|mutual inductance|ac generator|coil|changing magnetic flux|flux linked|induced current|rotating coil|motional emf",
"Alternating Current": "alternating current|ac circuit|reactance|resonance|lcr|rms current|power factor|transformer|impedance|capacitor in ac|inductor in ac|phase difference|choke coil|ac source|frequency of ac|quality factor",
"Electromagnetic Waves": "electromagnetic wave|spectrum|displacement current|radio wave|microwave|infrared|ultraviolet|x-ray|gamma ray|speed of light|wavelength of light|frequency of wave|em wave|maxwell|propagation constant|permittivity|permeability",
"Ray Optics and Optical Instruments": "lens|mirror|refraction|total internal reflection|prism|rainbow|microscope|telescope|reflection|focal length|refractive index|dispersion|concave mirror|convex lens|object distance|image distance|magnification|critical angle|apparent depth|normal incidence|glass slab|silvered|achromatic",
"Wave Optics": "interference|diffraction|polarisation|polarization|young's double slit|coherent|fringe|slit|brewster|path difference|constructive|destructive|narrow slit|single slit|angular width|polaroid|malus",
"Dual Nature of Radiation and Matter": "photoelectric|de broglie|photon|matter wave|einstein|stopping potential|work function|threshold frequency|photoelectron|intensity of light|wavelength of light|emitted electron|planck constant|davisson germer|electron diffraction",
"Atoms": "bohr|hydrogen spectrum|energy level|alpha particle scattering|atomic spectra|ground state|excited state|rydberg|atom model|de broglie wavelength of electron|radius of orbit|transition|series line|nucleus of atom|electron in orbit|ionization energy of hydrogen|positronium",
"Nuclei": "nucleus|nuclear|radioactive|half life|binding energy|fission|fusion|alpha decay|beta decay|gamma decay|isotope|radioactivity|decay constant|mean life|nuclear reaction|mass defect|reactor| radiation emitted|nuclide|isobar|isotone",
"Semiconductor Electronics": "semiconductor|diode|transistor|p-n junction|logic gate|led|rectifier|doping|intrinsic|extrinsic|amplifier|junction|forward bias|reverse bias|current in diode|ce configuration|truth table|nand gate|nor gate|photodiode|solar cell|zener",
},
}

FALLBACK = {("Biology", "The Living World"), ("Chemistry", "Some Basic Concepts of Chemistry"),
            ("Physics", "Units and Measurements")}

def score(text, chapter, kws):
    low = " " + " ".join(text.lower().split()) + " "
    total = 0.0
    for kw in kws.split("|"):
        kw = kw.strip()
        if not kw:
            continue
        if kw in low:
            total += 3.0
        else:
            words = [w for w in re.findall(r"[a-z0-9]+", kw) if len(w) > 3]
            if words and sum(1 for w in words if w in low) >= max(2, len(words) - 1):
                total += 1.2
            else:
                rare = [w for w in words if len(w) > 6 and w in low]
                if rare:
                    total += 0.4 * len(rare)
    return total

c = sqlite3.connect(ROOT / "neet_data" / "questions.db")
c.row_factory = sqlite3.Row
rows = c.execute("""SELECT id, subject, chapter, question_text, option1, option2, option3, option4
                    FROM questions""").fetchall()
changed, skipped = 0, 0
for r in rows:
    if (r["subject"], r["chapter"]) not in FALLBACK:
        continue
    text = " ".join([r["question_text"]] + [r[f"option{i}"] or "" for i in range(1, 5)])
    best, best_s = None, 0.0
    for chapter, kws in EXTRA[r["subject"]].items():
        s = score(text, chapter, kws)
        if s > best_s:
            best, best_s = chapter, s
    if best and best_s >= 2.0 and best != r["chapter"]:
        res = subprocess.run([sys.executable, "scripts/edit_questions.py", "set", str(r["id"]),
                              f'chapter={best}', 'topic=rechecked'], cwd=ROOT,
                             text=True, encoding="utf-8", stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
        if res.returncode == 0:
            changed += 1
        else:
            print("FAILED", r["id"], (res.stdout or "").strip()[:150])
    else:
        skipped += 1
print("re-tagged:", changed, "| kept as-is:", skipped)
