# NEET Paper Maker - इस्तेमाल करने की आसान गाइड (हिंदी में)

इसमें coding की ज़रूरत नहीं है। आपको बस Claude से बात करनी है। बाकी सब काम skill खुद करेगी।

## यह क्या करता है?

1. आपके पुराने NEET/AIPMT question papers (PDF) पढ़कर एक **question bank** बनाता है।
2. आप बोलते हैं: *"Laws of Motion, Gravitation और Equilibrium का 45 सवालों का paper बनाओ"*
   और यह उन्हीं chapters के PYQs से नया paper (PDF) और answer key बना देता है।
3. जो सवाल एक बार paper में आ गया, वह **दोबारा कभी नहीं आएगा।** यह database याद रखता है,
   Claude की याददाश्त पर निर्भर नहीं है।

## एक बार का setup

### 1. Claude Code चुनें (सबसे सही)

इस skill को **Claude Code** में चलाइए (आपके laptop पर)। वहाँ आपकी files और database आपके
laptop में ही रहती हैं, इसलिए "पुराने सवाल दोबारा नहीं आना" पक्का रहता है।
Claude.ai की chat में यह ठीक से नहीं चलेगा, क्योंकि वहाँ हर नई chat में files मिट जाती हैं।

### 2. Skill का folder रखिए

इस पूरे folder `neet-paper-maker` को कॉपी करके यहाँ रखिए:

- सिर्फ़ एक project के लिए: `आपका-project-folder/.claude/skills/neet-paper-maker/`
- सभी projects के लिए: आपके user folder के अंदर `.claude/skills/neet-paper-maker/`

(`.claude` के आगे की dot ज़रूरी है। Windows में hidden folder दिखाने के लिए "Show hidden items" चालू कीजिए।)

### 3. अपना project folder बनाइए

उदाहरण: `NEET-Papers/`। उसी folder में Claude Code खोलिए। फिर अपने पुराने PDFs एक folder में
रखिए (जैसे `NEET-Papers/pdfs/`)।

### 4. Claude से बोलिए

> "neet-paper-maker skill से setup कर दो।"

Claude खुद जाँचेगा कि सब ठीक है और `neet_data` नाम का folder बना देगा। अगर कोई library
कम होगी तो वह खुद install कर लेगा।

### 5. सीधे शुरू करने के लिए copy-paste prompts

`INITIAL_PROMPTS.md` file खोलिए। उसमें एक **master prompt** है जो setup से लेकर पहले paper तक
सब काम करवा देता है, और step-by-step prompts भी हैं। उन्हें Claude Code में paste कर दीजिए।

## Papers कहाँ से और कौन से लेने हैं (ध्यान रखिए)

- हर साल का **सिर्फ़ एक** paper लीजिए, **English** में, और **text वाला PDF** (scan नहीं)।
- हर साल के paper के कई sets (A/B/C/D या 45/46/47/48 जैसे) होते हैं। उनमें सवाल वही होते हैं,
  बस क्रम बदला होता है। **सिर्फ़ एक set** लीजिए, वरना सवाल दोहराए जाएँगे।
- उसी set की **answer key** भी लीजिए। दूसरे set की key से जवाब गलत हो जाएँगे।
- Claude पहले PDF जाँचेगा कि वह scan है या text। scan वाले भी चलेंगे, पर थोड़े धीमे और कम पक्के होते हैं।

## रोज़ के काम: क्या बोलना है

### पुराने papers डालना (एक बार, साल-दर-साल)

> "pdfs folder में NEET 2019 का paper और answer key है। इन्हें question bank में डाल दो।"

Claude एक-एक साल पढ़ेगा और आपको बताएगा: *"2019: 180 सवाल डाले, 180 answers मिले, 3 सवालों में
diagram चाहिए"*। वह कुछ सवाल PDF से दोबारा मिलाकर भी देखेगा। अगर कोई सवाल साफ़ नहीं पढ़ा
गया, तो वह उसे अलग रखेगा, और आपके approve करने तक वह paper में नहीं आएगा।

सुझाव: पहले 2-3 साल डालकर `Paper बनाओ` आज़माइए। सब ठीक लगे, तभी बाकी साल डालिए।

### Paper बनवाना

> "Laws of Motion, Gravitation और Equilibrium के 15-15 सवालों का paper बनाओ, important वाले।"

Claude पहले **preview** दिखाएगा। इससे कोई सवाल "इस्तेमाल" नहीं गिना जाता। आप देखकर बोलिए:

- "ठीक है, final कर दो" -> असली paper, answer key और PDF बन जाएँगे, और ये सवाल हमेशा के लिए used
  गिने जाएँगे।
- "सवाल नंबर 7 बदल दो" -> सिर्फ़ वही सवाल बदलेगा।

कुछ और तरीके बोलने के:

- *"पिछले 10 साल के सवालों से"* -> recent mode
- *"आसान और मध्यम मिलाकर"* -> mixed difficulty
- *"सिर्फ़ 2015 से 2024 तक के"* -> years filter
- *"Physics के पूरे Mechanics का 30 सवालों का test"* -> chapter group (Mechanics, Optics, Organic Chemistry वगैरह)

### देखना कि क्या बचा है

> "कौन से chapter में कितने नए सवाल बचे हैं?"
> "अब तक कौन-कौन से papers बने?"

Claude जब किसी chapter में 10 से कम नए सवाल बचे होंगे, तब ख़ुद बता देगा।

### गलती हो जाए तो

- *"Paper 3 मैंने किसी को दिया ही नहीं, उसे वापस ले लो"* -> उसके सवाल फिर से available हो जाएँगे
  (पूछकर करेगा)।
- *"सवाल 120 गलत chapter में है"* -> Claude उसे सुधार देगा।
- *"पिछला database वापस लाओ"* -> हर बदलाव से पहले अपने-आप backup बनता है, इसलिए वापस जा सकते हैं।

## आपके files कहाँ मिलेंगे

```
आपका-project-folder/
  neet_data/
    questions.db     <- question bank + used सवालों की list (इसे मत हटाइए)
    pdfs/            <- पुराने papers यहाँ रखिए
    papers/          <- बने हुए papers और answer keys (PDF) यहाँ मिलेंगे
    images/          <- diagrams
    backups/         <- अपने-आप बने backups
```

**`questions.db` को मत हटाइए और न ही उसे दूसरी जगह खोलकर बदलिए।** अलग से backup चाहिए तो
`neet_data` folder को कहीं और कॉपी कर लीजिए।

## ज़रूरी बातें

- पहली बार में 100% सही होने के लिए सबसे अहम चीज़ है **साफ़ PDF और सही answer key**। गलत key से बने
  papers में गलत answers आएँगे। इसलिए Claude कुछ सवाल चुनकर दोबारा मिलाता है, पर आप भी कुछ
  papers में 5-10 सवाल खुद देख लीजिए।
- पुराने सालों के सवाल कभी-कभी आज के syllabus में नहीं होते। ऐसे chapters Claude आपसे पूछकर
  "out of syllabus" कर सकता है।
- Diagram वाले सवाल तभी paper में आते हैं जब उनकी image सही कटी हो। वरना वे अपने-आप बाहर रहते हैं।
- ये papers सिर्फ़ अपनी पढ़ाई के लिए इस्तेमाल कीजिए। scan किए हुए तीसरे पक्ष के material को बेचिए या
  बाँटिए मत।
