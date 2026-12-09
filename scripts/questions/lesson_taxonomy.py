"""Medical curriculum taxonomy for mapping Ain Shams MCQs to exact active modules, subjects, and lessons.

Covers:
  - year2-blood (35 active lessons)
  - year2-respiratory (54 theory lessons + assessment/practical routing)
  - year2-cvs (58 theory lessons + assessment/practical routing)
  - year1-* modules (subject-level classification for module banks)
"""
from __future__ import annotations

import re

# Module-level detection patterns (used when source metadata lacks moduleId)
MODULE_PATTERNS: dict[str, list[str]] = {
    "year2-blood": [
        r"\b(erythropoiesis|hematopoiesis|haematopoiesis|hemoglobin|haemoglobin|thalassemia|sickle\s*cell|heme\s+synth|porphyria|bilirubin|hepcidin|ferritin|transferrin|megaloblastic|pernicious|g6pd|heinz\s+bod|hemostasis|coagulation|hemophilia|haemophilia|warfarin|heparin|clopidogrel|streptokinase|plasmin|fibrinolysis|platelet|thrombocyt|leukemia|leukaemia|lymphoma|hodgkin|reed.?sternberg|multiple\s+myeloma|bence\s+jones|splenomegaly|thymoma|hassall|plasmodium|malaria|chloroquine|primaquine|artemisinin|trypanosoma|chagas|leishmania|kala.?azar|toxoplasma|wuchereria|filariasis|anopheles|sandfly|tsetse|yersinia\s+pestis|plague|tularemia|borrelia|lyme\s+disease|relapsing\s+fever|rickettsia|ebola|dengue|epstein.?barr|mononucleosis|blood\s+group|abo\s+blood|rh\s+factor|erythroblastosis|transfusion|plasma\s+protein|reticulocyte|bone\s+marrow|agranulocytosis|pancytopenia|polycythemia)\b",
    ],
    "year2-respiratory": [
        r"\b(alveol|surfactant|pneumocyte|spirometr|tidal\s+volume|vital\s+capacity|residual\s+volume|functional\s+residual|fev1|fvc|dead\s+space|ventilation.?perfusion|v/q\s+ratio|bohr\s+effect|haldane\s+effect|oxyhemoglobin|carbon\s+dioxide\s+transport|hypoxia|cyanosis|chemoreceptor|carotid\s+body|hering.?breuer|pneumotaxic|apneustic|bohr|asthma|salbutamol|albuterol|ipratropium|tiotropium|montelukast|zafirlukast|theophylline|aminophylline|cromolyn|nedocromil|omalizumab|budesonide|fluticasone|beclomethasone|dextromethorphan|codeine|bromhexine|ambroxol|acetylcysteine|antitussive|expectorant|mucolytic|isoniazid|rifampin|rifampicin|pyrazinamide|ethambutol|streptomycin|tuberculosis|mycobacterium|ghon|caseous|copd|emphysema|chronic\s+bronchitis|bronchiectasis|pneumoconiosis|silicosis|asbestosis|sarcoidosis|idiopathic\s+pulmonary\s+fibrosis|atelectasis|ards|hyaline\s+membrane|pneumothorax|pleural\s+effusion|mesothelioma|bronchogenic|small\s+cell\s+carcinoma|squamous\s+cell.*lung|pneumonia|streptococcus\s+pneumoniae|legionella|mycoplasma\s+pneumoniae|chlamydophila|bordetella\s+pertussis|whooping\s+cough|corynebacterium\s+diphtheriae|paragonimus|loeffler|house\s+dust\s+mite|larynx|vocal\s+cord|cricoid|arytenoid|thyroid\s+cartilage|epiglottis|trachea|bronchus|bronchiol|clara\s+cell|club\s+cell|paranasal\s+sinus|nasal\s+cavity|nasal\s+septum|concha|meatus|olfactory\s+epith|diaphragm|phrenic\s+nerve|intercostal|thoracic\s+wall|mediastinum|pleura|lung\s+fissure|hilum\s+of\s+the\s+lung|krebs\s+cycle|citric\s+acid\s+cycle|tca\s+cycle|electron\s+transport\s+chain|oxidative\s+phosphorylation|cytochrome|atp\s+synthase|uncoupler|phospholipid|dipalmitoyl|lecithin|sphingomyelin|malate.?aspartate|glycerol.?phosphate\s+shuttle)\b",
    ],
    "year2-cvs": [
        r"\b(cardiac\s+cycle|cardiac\s+output|stroke\s+volume|preload|afterload|frank.?starling|ejection\s+fraction|isovolumetric|heart\s+sound|s1|s2|s3|s4|murmur|ecg|ekg|p\s+wave|qrs|t\s+wave|pr\s+interval|qt\s+interval|st\s+segment|sa\s+node|av\s+node|purkinje|bundle\s+of\s+his|pacemaker\s+potential|funny\s+current|plateau\s+phase|baroreceptor|carotid\s+sinus|aortic\s+arch|arterial\s+blood\s+pressure|mean\s+arterial|pulse\s+pressure|windkessel|poiseuille|starling\s+forces|capillary\s+filtration|venous\s+return|central\s+venous|jugular\s+venous|coronary\s+circulation|coronary\s+artery|coronary\s+sinus|myocardial\s+infarction|angina|ischemic\s+heart|atherosclerosis|foam\s+cell|fatty\s+streak|aneurysm|aortic\s+dissection|vasculitis|takayasu|kawasaki|polyarteritis\s+nodosa|giant\s+cell\s+arteritis|rheumatic\s+fever|aschoff|anitschkow|jones\s+criteria|infective\s+endocarditis|vegetation|libman.?sacks|pericarditis|cardiac\s+tamponade|cardiomyopathy|myocarditis|arrhythmia|atrial\s+fibrillation|ventricular\s+tachycardia|torsades|wolff.?parkinson|digoxin|dobutamine|milrinone|amiodarone|lidocaine|quinidine|procainamide|flecainide|propafenone|verapamil|diltiazem|adenosine|nifedipine|amlodipine|captopril|enalapril|lisinopril|losartan|valsartan|propranolol|metoprolol|atenolol|carvedilol|labetalol|prazosin|hydralazine|nitroprusside|nitroglycerin|isosorbide|furosemide|hydrochlorothiazide|spironolactone|acetazolamide|mannitol|amiloride|statin|atorvastatin|simvastatin|ezetimibe|cholestyramine|niacin|fenofibrate|gemfibrozil|pcsk9|ldl|hdl|vldl|chylomicron|apoprotein|apo\s*b|cholesterol\s+synth|hmg.?coa|fatty\s+acid\s+synth|acetyl.?coa\s+carboxylase|pericardium|epicardium|myocardium|endocardium|intercalated\s+disc|tunica\s+intima|tunica\s+media|tunica\s+adventitia|vasa\s+vasorum|foramen\s+ovale|ductus\s+arteriosus|ductus\s+venosus|truncus\s+arteriosus|bulbus\s+cordis|sinus\s+venosus|aortic\s+arches|fetal\s+circulation|tetralogy\s+of\s+fallot|brachial\s+artery|femoral\s+artery|popliteal|carotid\s+artery|subclavian|azygos|thoracic\s+aorta|great\s+saphenous|cardiogenic\s+shock|hypovolemic\s+shock)\b",
    ],
    "year1-introduction": [
        r"\b(dna\s+replication|dna\s+repair|dna\s+polymerase|okazaki|helicase|topoisomerase|xeroderma\s+pigmentosum|mismatch\s+repair|nucleotide\s+excision|transcription|translation|codon|mrna|trna|rrna|amino\s+acid|peptide\s+bond|protein\s+structure|enzyme\s+kinetics|michaelis|lineweaver|allosteric|cell\s+membrane|phospholipid\s+bilayer|resting\s+membrane\s+potential|action\s+potential|homeostasis|autonomic\s+nervous|epithelium|epithelial\s+tissue|connective\s+tissue|cartilage|bone\s+histology|muscle\s+tissue|anatomical\s+position|planes\s+of\s+body|synovial\s+joint|embryology|gametogenesis|fertilization|implantation|gastrulation|bilaminar|trilaminar|innate\s+immunity|adaptive\s+immunity|immunoglobulin|complement\s+system|mhc\s+class|hypersensitivity)\b",
    ],
}

# Lesson-level keyword/regex taxonomy: lesson_id -> (moduleId, subject, [weighted_regexes])
# Each entry is (pattern, weight). Higher weight = more specific to that lesson.
LESSON_RULES: dict[str, tuple[str, str, list[tuple[str, int]]]] = {
    # ==================== YEAR 2 BLOOD ====================
    "year2-blood-lymph-nodes-spleen-thymus": (
        "year2-blood", "Anatomy",
        [
            (r"\b(thoracic\s+duct|cisterna\s+chyli|right\s+lymphatic\s+duct)\b", 6),
            (r"\b(spleen|splenic\s+artery|splenic\s+vein|lienorenal|gastrosplenic|gastrolienal|hilum\s+of\s+spleen|9th.*11th\s+rib)\b", 5),
            (r"\b(thymus\s+(?:gland|artery|blood\s+supply|relation|mediastinum)|superior\s+mediastinum.*thymus)\b", 5),
            (r"\b(lymph\s+node|axillary\s+lymph|cervical\s+lymph|inguinal\s+lymph|mediastinal\s+lymph|lymphatic\s+drainage)\b", 4),
        ],
    ),
    "year2-blood-heme-structure-and-synthesis": (
        "year2-blood", "Biochemistry",
        [
            (r"\b(heme\s+synth|ala\s+synthase|ala\s+dehydratase|porphobilinogen|uroporphyrinogen|coproporphyrinogen|protoporphyrin|ferrochelatase|porphyria|acute\s+intermittent\s+porphyria)\b", 7),
            (r"\b(bilirubin|biliverdin|heme\s+oxygenase|udp.?glucuronyl|crigler.?najjar|gilbert|dubin.?johnson|rotor\s+syndrome|urobilinogen|stercobilin|jaundice.*bilirubin|van\s+den\s+bergh)\b", 6),
            (r"\b(lead\s+poisoning.*(?:ala|heme|ferrochelatase)|succinyl.?coa.*glycine|pyridoxal\s+phosphate.*heme)\b", 6),
        ],
    ),
    "year2-blood-hemoglobinopathies": (
        "year2-blood", "Biochemistry",
        [
            (r"\b(hemoglobinopath|hb\s*electrophoresis|hbs|hba2|hbf|hbc|hbh|bart'?s\s+hb|sickle\s+cell.*(?:glutam|valine|beta\s+chain|point\s+mutation)|thalassemia.*(?:chain|gene|deletion|alpha|beta))\b", 7),
            (r"\b(methemoglobin|carboxyhemoglobin|sulfhemoglobin|glycosylated\s+hb|hba1c|2,3.?bpg|2,3.?dpg|bohr\s+effect|taut\s+form|relaxed\s+form|allosteric.*hemoglobin|cooperativity.*hemoglobin|myoglobin.*hemoglobin)\b", 6),
        ],
    ),
    "year2-blood-iron-homeostasis": (
        "year2-blood", "Biochemistry",
        [
            (r"\b(hepcidin|ferroportin|dmt.?1|duodenal\s+cytochrome|hephaestin|ceruloplasmin|transferrin|ferritin|hemosiderin|apoferritin|tibc|iron\s+absorption|iron\s+transport|iron\s+storage|iron\s+homeostasis|hemochromatosis|ire.?bp|irp)\b", 7),
        ],
    ),
    "year2-blood-folic-acid-b12": (
        "year2-blood", "Biochemistry",
        [
            (r"\b(folic\s+acid|folate|tetrahydrofolate|thf|methyl.?thf|folate\s+trap|figlu|formiminoglutam)\b", 7),
            (r"\b(vitamin\s*b12|cobalamin|methylmalonyl|methylmalonic|homocysteine|methionine\s+synthase|intrinsic\s+factor|transcobalamin|haptocorrin|schilling\s+test|adenosylcobalamin)\b", 7),
        ],
    ),
    "year2-blood-rbc-metabolism": (
        "year2-blood", "Biochemistry",
        [
            (r"\b(g6pd|glucose.?6.?phosphate\s+dehydrogenase|hmp\s+(?:shunt|pathway)|pentose\s+phosphate|glutathione\s+reductase|glutathione\s+peroxidase|heinz\s+bod|favism)\b", 7),
            (r"\b(rapoport.?luebering|bisphosphoglycerate\s+mutase|pyruvate\s+kinase\s+deficien|rbc\s+metabolism|erythrocyte\s+metabolism|methemoglobin\s+reductase|cytochrome\s+b5|hexokinase.*rbc)\b", 7),
        ],
    ),
    "year2-blood-wbc-metabolism": (
        "year2-blood", "Biochemistry",
        [
            (r"\b(respiratory\s+burst|nadph\s+oxidase|myeloperoxidase|\bmpo\b|chronic\s+granulomatous\s+disease|\bcgd\b|nitroblue\s+tetrazolium|\bnbt\b|hypochlorous\s+acid|superoxide\s+dismutase|wbc\s+metabolism|leukocyte\s+metabolism|lactoferrin|lysozyme.*granule)\b", 7),
        ],
    ),
    "year2-blood-rbcs-platelets": (
        "year2-blood", "Histology",
        [
            (r"\b(biconcave|spectrin|ankyrin|band\s+3|glycophorin|rouleaux|reticulocyte.*(?:cresyl|supravital|ribosome)|normochromic|anisocytosis|poikilocytosis)\b", 6),
            (r"\b(platelet|thrombocyte|hyalomere|granulomere|alpha\s+granule|dense\s+(?:body|delta)\s+granule|open\s+canalicular|dense\s+tubular|marginal\s+bundle)\b", 6),
        ],
    ),
    "year2-blood-bone-marrow-structure": (
        "year2-blood", "Histology",
        [
            (r"\b(bone\s+marrow|red\s+marrow|yellow\s+marrow|marrow\s+sinusoid|stromal\s+cell|hematopoiesis|haematopoiesis|erythropoiesis.*(?:proerythroblast|basophilic|polychromatophilic|orthochromatic|normoblast)|megakaryocyte|megakaryoblast|myeloblast|promyelocyte|myelocyte|metamyelocyte|band\s+cell|demarcation\s+membrane)\b", 7),
        ],
    ),
    "year2-blood-structure-of-wbcs": (
        "year2-blood", "Histology",
        [
            (r"\b(neutrophil|eosinophil|basophil|monocyte|lymphocyte|granulocyte|agranulocyte|azurophilic\s+granule|specific\s+granule|barr\s+body|drumstick|major\s+basic\s+protein|internum|externum|crystalloid\s+core|kidney.?shaped\s+nucleus|bilobed\s+nucleus|multilobed|polymorphonuclear)\b", 6),
        ],
    ),
    "year2-blood-lymphoid-organs": (
        "year2-blood", "Histology",
        [
            (r"\b(hassall'?s?\s+corpuscle|thymic\s+corpuscle|blood.?thymic\s+barrier|epithelioreticular|thymus\s+(?:cortex|medulla|lobule))\b", 7),
            (r"\b(white\s+pulp|red\s+pulp|\bpals\b|periarteriolar\s+lymphoid|splenic\s+cord|billroth|sheathed\s+capillar|ellipsoid|marginal\s+zone.*spleen|open\s+circulation.*spleen)\b", 7),
            (r"\b(lymph\s+node.*(?:cortex|paracortex|medulla|sinus|germinal|capsule|trabecul)|high\s+endothelial\s+venule|\bhev\b|peyer'?s?\s+patch|palatine\s+tonsil|pharyngeal\s+tonsil|lingual\s+tonsil|waldeyer|malt|m\s+cell)\b", 7),
        ],
    ),
    "year2-blood-viral-hemorrhagic-fevers": (
        "year2-blood", "Microbiology",
        [
            (r"\b(hemorrhagic\s+fever|ebola|marburg|filovir|lassa|arenavir|dengue|breakbone|yellow\s+fever|councilman\s+bod|rift\s+valley\s+fever|crimean.?congo|hantavirus|bunyavir|flavivir.*(?:dengue|yellow))\b", 7),
        ],
    ),
    "year2-blood-viral-infections-blood-cells": (
        "year2-blood", "Microbiology",
        [
            (r"\b(hiv|aids|htlv|retrovir|gp120|gp41|reverse\s+transcriptase|p24\s+antigen|cd4\s+count|ebv|epstein.?barr|infectious\s+mononucleosis|paul.?bunnell|heterophile|downey\s+cell|cmv|cytomegalovirus|owl'?s?\s+eye|parvovirus\s+b19|aplastic\s+crisis|erythema\s+infectiosum|hhv.?8)\b", 7),
        ],
    ),
    "year2-blood-bacteremia-septicemia-sepsis": (
        "year2-blood", "Microbiology",
        [
            (r"\b(bacteremia|septica?emia|sepsis|septic\s+shock|blood\s+culture|castaneda|brucella|brucellosis|undulant\s+fever|malta\s+fever|rose\s+bengal|2.?mercaptoethanol|salmonella\s+typhi|enteric\s+fever|widal|endotoxin.*(?:shock|sepsis|lps)|sirs)\b", 7),
        ],
    ),
    "year2-blood-tularemia-plague": (
        "year2-blood", "Microbiology",
        [
            (r"\b(yersinia\s+pestis|plague|bubonic|pneumonic\s+plague|wayson\s+stain|bipolar\s+staining|safety\s+pin|stalactite\s+growth|f1\s+antigen|francisella\s+tularensis|tularemia|rabbit\s+fever|ulceroglandular|pasteurella\s+multocida)\b", 7),
        ],
    ),
    "year2-blood-relapsing-fever-lyme": (
        "year2-blood", "Microbiology",
        [
            (r"\b(borrelia|recurrentis|relapsing\s+fever|burgdorferi|lyme\s+disease|erythema\s+(?:chronicum\s+)?migrans|ixodes|jarisch.?herxheimer|antigenic\s+variation.*borrelia|leptospira|weil'?s?\s+disease)\b", 7),
        ],
    ),
    "year2-blood-rickettsial-mycosis": (
        "year2-blood", "Microbiology",
        [
            (r"\b(rickettsia|prowazekii|typhi|rickettsii|epidemic\s+typhus|endemic\s+typhus|murine\s+typhus|rocky\s+mountain\s+spotted|brill.?zinsser|weil.?felix|coxiella\s+burnetii|q\s+fever|ehrlichia|anaplasma|orientia\s+tsutsugamushi|scrub\s+typhus|systemic\s+mycos|histoplasma|blastomyces|coccidioides|paracoccidioides|candida.*blood)\b", 7),
        ],
    ),
    "year2-blood-malaria": (
        "year2-blood", "Parasitology",
        [
            (r"\b(plasmodium|falciparum|vivax|ovale|malariae|knowlesi|malaria|sporozoite|merozoite|schizont|trophozoite|gametocyte|hypnozoite|exoerythrocytic|schuffner|maurer|ziemann|james\s+dots|blackwater\s+fever|cerebral\s+malaria|crescent.*gametocyte|quartan|tertian|duffy\s+antigen)\b", 7),
        ],
    ),
    "year2-blood-important-mosquitoes": (
        "year2-blood", "Parasitology",
        [
            (r"\b(anopheles|culex|aedes|mosquito|culicidae|siphon|breathing\s+tube|palp|plumose|pilose|egg\s+raft|air\s+float|spotted\s+wing|resting\s+position|45\s+degree|tiger\s+mosquito)\b", 7),
        ],
    ),
    "year2-blood-trypanosomiasis": (
        "year2-blood", "Parasitology",
        [
            (r"\b(trypanosoma|trypanosomiasis|brucei|gambiense|rhodesiense|cruzi|chagas|sleeping\s+sickness|tsetse|glossina|reduviid|triatoma|kissing\s+bug|winged\s+bug|romana'?s?\s+sign|chagoma|winterbottom|kerandel|chancre.*trypanosom|megacolon|megaesophagus|xenodiagnosis|trypomastigote|epimastigote)\b", 7),
        ],
    ),
    "year2-blood-toxoplasmosis": (
        "year2-blood", "Parasitology",
        [
            (r"\b(toxoplasma|toxoplasmosis|tachyzoite|bradyzoite|oocyst.*cat|sabin.?feldman|dye\s+test|congenital\s+toxoplasm|chorioretinitis.*hydrocephalus|intracranial\s+calcif|pseudocyst.*toxoplasma)\b", 7),
        ],
    ),
    "year2-blood-leishmaniasis": (
        "year2-blood", "Parasitology",
        [
            (r"\b(leishmania|leishmaniasis|donovani|tropica|major|braziliensis|infantum|kala.?azar|visceral\s+leish|cutaneous\s+leish|oriental\s+sore|espundia|sandfly|phlebotomus|lutzomyia|amastigote|promastigote|ld\s+bod|montenegro|nnn\s+medium|post.?kala.?azar|formol\s+gel)\b", 7),
        ],
    ),
    "year2-blood-lymphatic-filariasis": (
        "year2-blood", "Parasitology",
        [
            (r"\b(wuchereria|bancrofti|brugia\s+malayi|filariasis|elephantiasis|microfilaria|nocturnal\s+periodicity|chyluria|hydrocele.*filar|diethylcarbamazine|\bdec\b|sheathed\s+microfilaria|loa\s+loa|onchocerca|knott'?s?\s+technique|mansonella)\b", 7),
        ],
    ),
    "year2-blood-vector-borne-diseases": (
        "year2-blood", "Parasitology",
        [
            (r"\b(vector.?borne|biological\s+transmission|propagative|cyclopropagative|cyclodevelopmental|transovarial|mechanical\s+transmission|xenopsylla|rat\s+flea|pediculus|body\s+louse|ixodid|argasid|hard\s+tick|soft\s+tick|babesia|maltese\s+cross|chrysops|simulium|black\s+fly)\b", 6),
        ],
    ),
    "year2-blood-anemias-polycythemia": (
        "year2-blood", "Pathology",
        [
            (r"\b(iron\s+deficiency\s+anemia|plummer.?vinson|koilonychia|megaloblastic\s+anemia|pernicious\s+anemia|hypersegmented\s+neutrophil|aplastic\s+anemia|pancytopenia|hemolytic\s+anemia|hereditary\s+spherocytosis|osmotic\s+fragility|sickle\s+cell.*(?:autosplenectomy|dactylitis|crisis|infarct)|thalassemia.*(?:crew.?cut|chipmunk|target\s+cell)|polycythemia\s+vera|jak2|howell.?jolly|basophilic\s+stippling|schistocyte|bite\s+cell|coombs\s+test|sideroblastic|ringed\s+sideroblast)\b", 6),
        ],
    ),
    "year2-blood-pathological-wbcs": (
        "year2-blood", "Pathology",
        [
            (r"\b(leukemia|leukaemia|\ball\b|\baml\b|\bcll\b|\bcml\b|auer\s+rod|philadelphia\s+chromosome|bcr.?abl|t\(9;22\)|smudge\s+cell|basket\s+cell|hairy\s+cell|tartrate.?resistant|multiple\s+myeloma|bence\s+jones|m.?spike|rouleaux.*myeloma|punched.?out|russell\s+bod|waldenstrom|leukemoid\s+reaction|lap\s+score|agranulocytosis|myelodysplastic|monoclonal\s+gammopathy)\b", 7),
        ],
    ),
    "year2-blood-pathology-lymph-spleen-thymus": (
        "year2-blood", "Pathology",
        [
            (r"\b(hodgkin|reed.?sternberg|lacunar\s+cell|popcorn\s+cell|nodular\s+sclerosis|mixed\s+cellularity|non.?hodgkin|burkitt|starry\s+sky|t\(8;14\)|c.?myc|follicular\s+lymphoma|bcl.?2|t\(14;18\)|mantle\s+cell|cyclin\s+d1|diffuse\s+large\s+b|mycosis\s+fungoides|sezary|lymphadenitis|cat\s+scratch|splenomegaly|gamna.?gandy|thymoma|myasthenia\s+gravis|thymic\s+hyperplasia)\b", 7),
        ],
    ),
    "year2-blood-drug-therapy-anemia": (
        "year2-blood", "Pharmacology",
        [
            (r"\b(ferrous\s+(?:sulfate|fumarate|gluconate)|iron\s+(?:dextran|sucrose|carboxymaltose|sorbitol|toxicity)|deferoxamine|deferasirox|deferiprone|epoetin|darbepoetin|erythropoietin\s+(?:alpha|alfa|therapy|drug)|cyanocobalamin|hydroxocobalamin|folic\s+acid\s+(?:therapy|supplem|dose)|filgrastim|pegfilgrastim|sargramostim|g.?csf|gm.?csf|eltrombopag|romiplostim|oprelvekin)\b", 7),
        ],
    ),
    "year2-blood-drug-therapy-malaria": (
        "year2-blood", "Pharmacology",
        [
            (r"\b(chloroquine|hydroxychloroquine|primaquine|artemisinin|artesunate|artemether|lumefantrine|quinine|quinidine.*malaria|mefloquine|atovaquone|proguanil|pyrimethamine|sulfadoxine|fansidar|amodiaquine|halofantrine|cinchonism|blood\s+schizonticid|tissue\s+schizonticid|radical\s+cure.*malaria|chemoprophylaxis.*malaria|antimalarial)\b", 7),
        ],
    ),
    "year2-blood-coagulation-disorders-therapy": (
        "year2-blood", "Pharmacology",
        [
            (r"\b(heparin|enoxaparin|dalteparin|lmwh|fondaparinux|protamine\s+sulfate|warfarin|dicumarol|vitamin\s*k\s+antagonist|phytonadione|dabigatran|rivaroxaban|apixaban|edoxaban|argatroban|bivalirudin|idarucizumab|andexanet|aspirin.*(?:platelet|txa2|cox)|clopidogrel|prasugrel|ticagrelor|ticlopidine|dipyridamole|cilostazol|abciximab|eptifibatide|tirofiban|streptokinase|urokinase|alteplase|reteplase|tenecteplase|\btpa\b|fibrinolytic|thrombolytic|tranexamic|aminocaproic|anticoagulant|antiplatelet)\b", 7),
        ],
    ),
    "year2-blood-blood-properties-components": (
        "year2-blood", "Physiology",
        [
            (r"\b(plasma\s+protein|albumin/globulin|a/g\s+ratio|colloid\s+osmotic|oncotic\s+pressure|blood\s+volume|hematocrit|haematocrit|\bpcv\b|packed\s+cell\s+volume|\besr\b|erythrocyte\s+sedimentation|blood\s+viscosity|specific\s+gravity\s+of\s+blood|blood\s+ph|buffering.*hemoglobin|serum\s+(?:vs|versus|differs|lacks)\s+plasma)\b", 6),
        ],
    ),
    "year2-blood-erythropoiesis-anemia-polycythemia": (
        "year2-blood", "Physiology",
        [
            (r"\b(erythropoiesis|erythropoietin.*(?:kidney|peritubular|hypoxia|regulate)|reticulocyte\s+count|rbc\s+(?:count|lifespan|life\s+span|fragility|indices)|mcv|mch|mchc|color\s+index|normocytic|microcytic|macrocytic|polycythemia.*(?:altitude|secondary|viscosity)|intrinsic\s+factor.*b12)\b", 6),
        ],
    ),
    "year2-blood-blood-groups-transfusion": (
        "year2-blood", "Physiology",
        [
            (r"\b(abo\s+(?:blood|system|group)|blood\s+group|rh\s+(?:factor|antigen|incompatib|negative|positive)|agglutinogen|agglutinin|landsteiner|erythroblastosis\s+fetalis|anti.?d\s+(?:immunoglobulin|antibod)|rhogam|cross.?match|universal\s+(?:donor|recipient)|transfusion\s+reaction|bombay\s+blood)\b", 7),
        ],
    ),
    "year2-blood-hemostasis-and-bleeding-disorders": (
        "year2-blood", "Physiology",
        [
            (r"\b(hemostasis|haemostasis|platelet\s+(?:plug|adhesion|aggregation|release)|von\s+willebrand|\bvwf\b|thromboxane\s+a2|\btxa2\b|prostacyclin|\bpgi2\b|intrinsic\s+pathway|extrinsic\s+pathway|common\s+pathway|prothrombin\s+time|aptt|ptt|bleeding\s+time|clotting\s+time|coagulation\s+factor|factor\s+(?:i|ii|v|vii|viii|ix|x|xi|xii|xiii)\b|hemophilia|haemophilia|christmas\s+disease|hageman|plasminogen|plasmin|fibrinolysis|antithrombin\s+iii|protein\s+c|protein\s+s|thrombomodulin|clot\s+retraction|purpura)\b", 7),
        ],
    ),
    "year2-blood-functions-of-wbcs": (
        "year2-blood", "Physiology",
        [
            (r"\b(chemotaxis|diapedesis|margination|pavementing|phagocytosis|opsonization|wbc\s+count|leukocytosis|leukopenia|neutrophilia|eosinophilia|basophilia|lymphocytosis|monocytosis|tissue\s+macrophage|reticuloendothelial|kupffer|t.?lymphocyte|b.?lymphocyte|humoral\s+immunity|cell.?mediated\s+immunity|cytotoxic\s+t|helper\s+t|natural\s+killer|immunoglobulin|complement\s+activation)\b", 6),
        ],
    ),

    # ==================== YEAR 2 RESPIRATORY ====================
    "year2-resp-anat-nose-paranasal-sinuses": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(nasal\s+(?:cavity|septum|wall|roof|floor|bone|concha|meatus|vestibule)|kiesselbach|little'?s?\s+area|woodruff|sphenopalatine|anterior\s+ethmoidal|paranasal\s+sinus|maxillary\s+sinus|frontal\s+sinus|ethmoid(?:al)?\s+(?:sinus|air\s+cell|bulla)|sphenoid(?:al)?\s+sinus|hiatus\s+semilunaris|nasolacrimal\s+duct|sphenoethmoidal\s+recess|cribriform\s+plate|vomer)\b", 7),
        ],
    ),
    "year2-resp-anat-larynx-trachea": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(larynx|laryngeal|thyroid\s+cartilage|cricoid\s+cartilage|arytenoid|corniculate|cuneiform|epiglottis|vocal\s+(?:cord|fold|ligament)|vestibular\s+fold|rima\s+glottidis|cricothyroid|posterior\s+cricoarytenoid|lateral\s+cricoarytenoid|thyroarytenoid|recurrent\s+laryngeal|superior\s+laryngeal|internal\s+laryngeal|external\s+laryngeal|quadrangular\s+membrane|conus\s+elasticus|piriform\s+fossa|trachea.*(?:c6|t4|carina|bifurcat|length|relation))\b", 7),
        ],
    ),
    "year2-resp-anat-thoracic-cage-joints": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(thoracic\s+(?:cage|inlet|outlet|vertebra)|sternum|manubrium|sternal\s+angle|angle\s+of\s+louis|xiphoid|typical\s+rib|atypical\s+rib|first\s+rib|1st\s+rib|floating\s+rib|false\s+rib|true\s+rib|costal\s+cartilage|costovertebral|costotransverse|sternocostal|manubriosternal|pump.?handle|bucket.?handle|suprapleural\s+membrane|sibson'?s?\s+fascia)\b", 7),
        ],
    ),
    "year2-resp-anat-thoracic-wall": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(intercostal\s+(?:space|muscle|nerve|artery|vein)|external\s+intercostal|internal\s+intercostal|innermost\s+intercostal|transversus\s+thoracis|subcostalis|internal\s+thoracic\s+artery|internal\s+mammary|musculophrenic|superior\s+epigastric|azygos\s+vein|hemiazygos|accessory\s+hemiazygos|neurovascular\s+bundle.*(?:rib|costal\s+groove)|thoracic\s+wall|endothoracic\s+fascia)\b", 7),
        ],
    ),
    "year2-resp-anat-diaphragm": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(diaphragm|central\s+tendon|right\s+crus|left\s+crus|median\s+arcuate|medial\s+arcuate|lateral\s+arcuate|caval\s+opening|esophageal\s+hiatus|aortic\s+hiatus|t8|t10|t12|phrenic\s+nerve|c3.*c5|foramen\s+of\s+morgagni|foramen\s+of\s+bochdalek|diaphragmatic\s+hernia)\b", 7),
        ],
    ),
    "year2-resp-anat-pleura": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(pleura|pleural\s+(?:cavity|cupola|reflection|recess|dome)|visceral\s+pleura|parietal\s+pleura|costodiaphragmatic\s+recess|costomediastinal\s+recess|pulmonary\s+ligament|cervical\s+pleura|mediastinal\s+pleura|8th.*10th.*12th\s+rib|6th.*8th.*10th\s+rib)\b", 7),
        ],
    ),
    "year2-resp-anat-lung-anatomy": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(right\s+lung|left\s+lung|oblique\s+fissure|horizontal\s+fissure|lingula|cardiac\s+notch|hilum\s+of\s+(?:the\s+)?lung|root\s+of\s+(?:the\s+)?lung|eparterial\s+bronchus|hyparterial|bronchopulmonary\s+segment|pulmonary\s+artery|pulmonary\s+vein|bronchial\s+artery|bronchial\s+tree|right\s+main\s+bronchus|left\s+main\s+bronchus|mediastinal\s+surface.*lung)\b", 7),
        ],
    ),
    "year2-resp-anat-respiratory-development": (
        "year2-respiratory", "Anatomy",
        [
            (r"\b(respiratory\s+diverticulum|lung\s+bud|tracheoesophageal\s+(?:septum|fistula)|laryngotracheal\s+groove|pseudoglandular|canalicular|terminal\s+sac|saccular|alveolar\s+period|development\s+of\s+(?:lung|larynx|trachea|diaphragm|respiratory)|septum\s+transversum|pleuroperitoneal\s+membrane|4th\s+(?:and\s+6th\s+)?pharyngeal\s+arch|congenital\s+diaphragmatic)\b", 7),
        ],
    ),
    "year2-resp-biochem-glucose-oxidation": (
        "year2-respiratory", "Biochemistry",
        [
            (r"\b(glycolysis|hexokinase|glucokinase|pfk.?1|phosphofructokinase|pyruvate\s+kinase|pyruvate\s+dehydrogenase|\bpdh\b|malate.?aspartate\s+shuttle|glycerol.?3.?phosphate\s+shuttle|glycerophosphate\s+shuttle|substrate.?level\s+phosphorylation|pasteur\s+effect|warburg|lactic\s+acidosis|cori\s+cycle|thiamine\s+pyrophosphate|lipoic\s+acid|arsenite)\b", 7),
        ],
    ),
    "year2-resp-biochem-krebs-cycle-1-2": (
        "year2-respiratory", "Biochemistry",
        [
            (r"\b(krebs\s+cycle|citric\s+acid\s+cycle|tca\s+cycle|tricarboxylic|citrate\s+synthase|aconitase|fluoroacetate|isocitrate\s+dehydrogenase|alpha.?ketoglutarate|succinyl.?coa\s+synthetase|succinate\s+dehydrogenase|malonate|fumarase|malate\s+dehydrogenase|oxaloacetate|anaplerotic|amphibolic|pyruvate\s+carboxylase)\b", 7),
        ],
    ),
    "year2-resp-biochem-krebs-molecular-basis": (
        "year2-respiratory", "Biochemistry",
        [
            (r"\b(alpha.?1.?antitrypsin|cystic\s+fibrosis|\bcftr\b|elastase|molecular\s+basis\s+of\s+lung|surfactant\s+protein|sp.?a|sp.?b|sp.?c|sp.?d|l/s\s+ratio|lecithin/sphingomyelin|respiratory\s+distress\s+syndrome.*biochem)\b", 7),
        ],
    ),
    "year2-resp-biochem-biological-oxidation": (
        "year2-respiratory", "Biochemistry",
        [
            (r"\b(biological\s+oxidation|electron\s+transport\s+chain|respiratory\s+chain|oxidative\s+phosphorylation|complex\s+(?:i|ii|iii|iv|v)\b|coenzyme\s+q|ubiquinone|cytochrome\s+(?:c|b|a|a3|oxidase)|atp\s+synthase|chemiosmotic|rotenone|amytal|antimycin|cyanide|carbon\s+monoxide.*cytochrome|azide|oligomycin|atractyloside|uncoupler|2,4.?dnp|dinitrophenol|thermogenin|ucp.?1|brown\s+adipose|p/o\s+ratio|redox\s+potential)\b", 7),
        ],
    ),
    "year2-resp-biochem-phospholipid-metabolism": (
        "year2-respiratory", "Biochemistry",
        [
            (r"\b(phospholipid|lecithin|phosphatidylcholine|dipalmitoyl|dppc|phosphatidylethanolamine|cephalin|phosphatidylserine|phosphatidylinositol|cardiolipin|plasmalogen|sphingomyelin|ceramide|phospholipase|niemann.?pick|tay.?sachs|gaucher|cdp.?choline|cdp.?diacylglycerol|lysophospholipid)\b", 7),
        ],
    ),
    "year2-resp-histo-nose-paranasal-sinuses": (
        "year2-respiratory", "Histology",
        [
            (r"\b(nasal\s+vestibule|vibrissae|nasal\s+fossae|olfactory\s+epith|olfactory\s+(?:cell|vesicle|knob|gland)|bowman'?s?\s+gland|sustentacular\s+cell|basal\s+cell.*olfactory|swell\s+bod|paranasal\s+sinus.*(?:epith|goblet|lamina))\b", 7),
        ],
    ),
    "year2-resp-histo-conductive-portion": (
        "year2-respiratory", "Histology",
        [
            (r"\b(conducting\s+portion|conductive\s+portion|respiratory\s+epithelium|pseudostratified\s+ciliated|goblet\s+cell|brush\s+cell|kulchitsky|dnES|small\s+granule\s+cell|bronchus.*(?:cartilage\s+plate|smooth\s+muscle|gland)|bronchiole|terminal\s+bronchiole|clara\s+cell|club\s+cell|uteroglobin|cc16|reisseisen)\b", 7),
        ],
    ),
    "year2-resp-histo-larynx-trachea": (
        "year2-respiratory", "Histology",
        [
            (r"\b(trachealis|c.?shaped\s+(?:rings?|hyaline\s+cartilage)|reinke'?s?\s+space|trachea.*(?:cartilage|epith|mucosa|submucosa|adventitia|lamina|ring|goblet)|larynx.*(?:epith|stratified\s+squamous|true\s+vocal|false\s+vocal|elastic\s+cartilage)|epiglottis.*(?:elastic\s+cartilage|epith|histol)|vocal\s+(?:cord|fold).*(?:stratified\s+squamous|epith))\b", 7),
            (r"\b(trachea|epiglottis|vocal\s+fold)\b", 5),
        ],
    ),
    "year2-resp-histo-respiratory-portion": (
        "year2-respiratory", "Histology",
        [
            (r"\b(respiratory\s+portion|respiratory\s+bronchiole|alveolar\s+duct|alveolar\s+sac|type\s*(?:i|1)\s+pneumocyte|type\s*(?:ii|2)\s+pneumocyte|lamellar\s+bod|blood.?air\s+barrier|interalveolar\s+septum|pores\s+of\s+kohn|alveolar\s+macrophage|dust\s+cell|heart\s+failure\s+cell|surfactant.*pneumocyte)\b", 7),
        ],
    ),
    "year2-resp-histo-pleura": (
        "year2-respiratory", "Histology",
        [
            (r"\b(pleura.*(?:mesothelium|mesothelial|simple\s+squamous|submesothelial|elastic\s+fiber|visceral|parietal|histol|serous|connective\s+tissue|cavity|fluid)|mesothelial\s+cell|mesothelium|visceral\s+pleura|parietal\s+pleura|pleural\s+mesothelium)\b", 7),
        ],
    ),
    "year2-resp-micro-urti": (
        "year2-respiratory", "Microbiology",
        [
            (r"\b(streptococcus\s+pyogenes|group\s+a\s+strep|bacitracin|aso\s+titer|m\s+protein|corynebacterium\s+diphtheriae|diphtheria|elek\s+test|albert\s+stain|loeffler'?s?\s+serum|metachromatic\s+granule|babes.?ernst|schick\s+test|chinese\s+letter|haemophilus\s+influenzae|epiglottitis|satellitism|x\s+and\s+v\s+factor|rhinovirus|adenovirus|parainfluenza|croup|vincent'?s?\s+angina|fusobacterium|moraxella\s+catarrhalis|upper\s+respiratory\s+tract\s+infect|normal\s+flora.*(?:throat|pharynx|nose))\b", 7),
        ],
    ),
    "year2-resp-micro-whooping-cough-bronchitis": (
        "year2-respiratory", "Microbiology",
        [
            (r"\b(bordetella\s+pertussis|whooping\s+cough|pertussis|bordet.?gengou|regan.?lowe|mercury\s+drop|paroxysmal\s+stage|catarrhal\s+stage|pertussis\s+toxin|rsv|respiratory\s+syncytial|bronchiolitis|palivizumab|acute\s+bronchitis)\b", 7),
        ],
    ),
    "year2-resp-micro-tb": (
        "year2-respiratory", "Microbiology",
        [
            (r"\b(mycobacterium\s+tuberculosis|tubercle\s+bacill|ziehl.?neelsen|acid.?fast|auramine|lowenstein.?jensen|mycolic\s+acid|cord\s+factor|tuberculin|mantoux|ppd|igra|quantiferon|bcg\s+vaccine|non.?tuberculous\s+mycobacter|m\.\s*avium|m\.\s*bovis|genexpert|naat.*tb)\b", 7),
        ],
    ),
    "year2-resp-micro-pneumonia": (
        "year2-respiratory", "Microbiology",
        [
            (r"\b(streptococcus\s+pneumoniae|pneumococcus|optochin|bile\s+solub|quellung|lancet.?shaped|draughtsman|klebsiella\s+pneumoniae|currant\s+jelly|friedlander|staphylococcus\s+aureus.*pneumonia|pseudomonas\s+aeruginosa.*pneumonia|typical\s+pneumonia|lobar\s+pneumonia.*micro|community.?acquired\s+pneumonia)\b", 7),
        ],
    ),
    "year2-resp-micro-atypical-pneumonia": (
        "year2-respiratory", "Microbiology",
        [
            (r"\b(atypical\s+pneumonia|walking\s+pneumonia|mycoplasma\s+pneumoniae|fried\s+egg|cold\s+agglutinin|eaton\s+agent|legionella\s+pneumophila|bcys|bcye|charcoal\s+yeast|air\s+condition|chlamydophila\s+pneumoniae|chlamydia\s+psittaci|psittacosis|coxiella.*pneumonia|influenza\s+virus|orthomyxovir|hemagglutinin|neuraminidase|antigenic\s+shift|antigenic\s+drift|coronavirus|sars.?cov|mers)\b", 7),
        ],
    ),
    "year2-resp-micro-fungal-infections": (
        "year2-respiratory", "Microbiology",
        [
            (r"\b(aspergillus|aspergilloma|aspergillosis|fungus\s+ball|45\s+degree.*hyphae|septate\s+hyphae|pneumocystis\s+jirovecii|pcp|silver\s+stain|histoplasma\s+capsulatum|coccidioides|spherule|blastomyces|broad.?based\s+bud|cryptococcus\s+neoformans|india\s+ink|mucor|rhizopus|zygomycosis|non.?septate|fungal.*(?:lung|respiratory))\b", 7),
        ],
    ),
    "year2-resp-para-paragonimus-westermani": (
        "year2-respiratory", "Parasitology",
        [
            (r"\b(paragonimus|westermani|lung\s+fluke|crab|crayfish|metacercaria.*crab|rusty\s+sputum|operculated\s+egg|praziquantel.*lung|melania|semisulcospira)\b", 7),
        ],
    ),
    "year2-resp-para-mites-loefflers": (
        "year2-respiratory", "Parasitology",
        [
            (r"\b(house\s+dust\s+mite|dermatophagoides|loeffler'?s?\s+syndrome|ascaris.*lung|strongyloides.*lung|ancylostoma.*lung|hookworm.*lung|visceral\s+larva\s+migrans|toxocara|tropical\s+pulmonary\s+eosinophilia|hydatid\s+cyst.*lung|echinococcus.*lung|entamoeba.*lung)\b", 7),
        ],
    ),
    "year2-resp-patho-urtd": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(rhinitis|allergic\s+rhinitis|nasal\s+polyp|rhinoscleroma|mikulicz\s+cell|russell\s+bod.*nose|klebsiella\s+rhinoscleromatis|nasopharyngeal\s+carcinoma|angiofibroma|sinusitis|laryngitis|vocal\s+cord\s+(?:nodule|polyp)|singer'?s?\s+nodule|laryngeal\s+papilloma|papillomatosis|laryngeal\s+carcinoma|wegener|granulomatosis\s+with\s+polyangiitis|inverted\s+papilloma|olfactory\s+neuroblastoma)\b", 7),
        ],
    ),
    "year2-resp-patho-pleural-diseases": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(pleural\s+effusion|hydrothorax|hemothorax|chylothorax|empyema|pyothorax|pleurisy|pleuritis|pneumothorax|tension\s+pneumothorax|ball\s+and\s+valve|mesothelioma|calretinin|psammoma.*pleura|solitary\s+fibrous\s+tumor)\b", 7),
        ],
    ),
    "year2-resp-patho-atelectasis-ards": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(atelectasis|lung\s+collapse|resorption\s+atelectasis|compression\s+atelectasis|contraction\s+atelectasis|ards|acute\s+respiratory\s+distress|diffuse\s+alveolar\s+damage|\bdad\b|hyaline\s+membrane|neonatal\s+rds)\b", 7),
        ],
    ),
    "year2-resp-patho-obstructive-lung-diseases": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(obstructive\s+lung|copd|emphysema|centriacinar|centrilobular|panacinar|panlobular|paraseptal|pink\s+puffer|barrel\s+chest|chronic\s+bronchitis|reid\s+index|blue\s+bloater|bronchial\s+asthma.*(?:curschmann|charcot.?leyden|creola|basement\s+membrane|goblet\s+cell|eosinophil)|bronchiectasis|kartagener|signet\s+ring\s+sign)\b", 7),
        ],
    ),
    "year2-resp-patho-restrictive-lung-diseases": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(restrictive\s+lung|interstitial\s+lung|idiopathic\s+pulmonary\s+fibrosis|usual\s+interstitial\s+pneumonia|\buip\b|honeycomb\s+lung|pneumoconiosis|coal\s+worker|anthracosis|caplan\s+syndrome|silicosis|eggshell\s+calcif|asbestosis|ferruginous\s+bod|asbestos\s+bod|pleural\s+plaque|berylliosis|sarcoidosis|non.?caseating\s+granuloma|schaumann|asteroid\s+bod|hypersensitivity\s+pneumonitis|cryptogenic\s+organizing|goodpasture|desquamative\s+interstitial)\b", 7),
        ],
    ),
    "year2-resp-patho-pulmonary-tb": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(pulmonary\s+tb|primary\s+tb|secondary\s+tb|ghon\s+(?:focus|complex)|ranke\s+complex|simon\s+focus|assmann\s+focus|miliary\s+tb|caseous\s+necrosis|langhans\s+giant\s+cell|epithelioid\s+histiocyte|cavitary\s+tb|rasmussen\s+aneurysm|pott'?s?\s+disease|tuberculous\s+bronchopneumonia|cold\s+abscess)\b", 7),
        ],
    ),
    "year2-resp-patho-lung-infections": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(lobar\s+pneumonia|red\s+hepatization|gray\s+hepatization|grey\s+hepatization|stage\s+of\s+congestion|stage\s+of\s+resolution|bronchopneumonia|interstitial\s+pneumonia|lung\s+abscess|putrid\s+sputum|aspiration\s+pneumonia|necrotizing\s+pneumonia)\b", 7),
        ],
    ),
    "year2-resp-patho-lung-tumors-1": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(bronchogenic\s+carcinoma|lung\s+cancer|lung\s+tumor|squamous\s+cell\s+carcinoma.*(?:lung|bronch|keratin|pthrp)|adenocarcinoma.*(?:lung|kras|egfr|alk|peripheral|mucin)|small\s+cell\s+(?:lung\s+)?carcinoma|oat\s+cell|kulchitsky|large\s+cell\s+carcinoma|pancoast\s+tumor|horner\s+syndrome|superior\s+vena\s+cava\s+syndrome|paraneoplastic.*(?:siadh|acth|lambert.?eaton|pthrp))\b", 7),
        ],
    ),
    "year2-resp-patho-lung-tumors-2-vascular": (
        "year2-respiratory", "Pathology",
        [
            (r"\b(bronchial\s+carcinoid|carcinoid\s+tumor|hamartoma.*lung|metastatic.*lung|cannonball|pulmonary\s+embolism|saddle\s+embolus|pulmonary\s+infarction|wedge.?shaped.*lung|pulmonary\s+hypertension|plexiform\s+lesion|cor\s+pulmonale|pulmonary\s+edema.*(?:patho|heart\s+failure\s+cell)|diffuse\s+pulmonary\s+hemorrhage)\b", 7),
        ],
    ),
    "year2-resp-pharm-bronchial-asthma": (
        "year2-respiratory", "Pharmacology",
        [
            (r"\b(asthma|bronchodilator|salbutamol|albuterol|terbutaline|salmeterol|formoterol|ipratropium|tiotropium|theophylline|aminophylline|methylxanthine|phosphodiesterase|cromolyn|nedocromil|ketotifen|mast\s+cell\s+stabiliz|montelukast|zafirlukast|zileuton|leukotriene|omalizumab|mepolizumab|dupilumab|budesonide|fluticasone|beclomethasone|inhaled\s+corticosteroid|status\s+asthmaticus|oropharyngeal\s+candidiasis|beta.?2\s+agonist)\b", 7),
        ],
    ),
    "year2-resp-pharm-drugs-of-tb": (
        "year2-respiratory", "Pharmacology",
        [
            (r"\b(isoniazid|\binh\b|rifampin|rifampicin|pyrazinamide|ethambutol|streptomycin|bedaquiline|linezolid.*tb|kanamycin.*tb|capreomycin|cycloserine|para.?aminosalicylic|ethionamide|anti.?tb|antitubercul|dots|optic\s+neuritis.*ethambutol|peripheral\s+neuropathy.*(?:isoniazid|b6|pyridoxine)|red.?orange.*rifamp|hyperuricemia.*pyrazinamide|chemoprophylaxis\s+of\s+tb|mdr.?tb)\b", 7),
        ],
    ),
    "year2-resp-pharm-treatment-infection-1-2": (
        "year2-respiratory", "Pharmacology",
        [
            (r"\b(penicillin|amoxicillin|clavulan|ampicillin|cephalosporin|ceftriaxone|cefuroxime|cefotaxime|macrolide|azithromycin|clarithromycin|erythromycin|fluoroquinolone|levofloxacin|moxifloxacin|ciprofloxacin|doxycycline|tetracycline|vancomycin|clindamycin|linezolid|carbapenem|imipenem|meropenem|oseltamivir|zanamivir|amantadine|ribavirin|voriconazole|amphotericin|cap\s+treatment|respiratory\s+infection.*drug)\b", 6),
        ],
    ),
    "year2-resp-pharm-treatment-infection-3": (
        "year2-respiratory", "Pharmacology",
        [
            (r"\b(oseltamivir|zanamivir|amantadine|rimantadine|ribavirin|palivizumab|remdesivir|paxlovid|nirmatrelvir|antiviral.*(?:influenza|rsv|covid)|amphotericin\s+b|voriconazole|itraconazole|fluconazole|caspofungin|cotrimoxazole|trimethoprim.?sulfamethoxazole.*pcp|pentamidine)\b", 7),
        ],
    ),
    "year2-resp-clinical-chest-examination": (
        "year2-respiratory", "Clinical",
        [
            (r"\b(chest\s+examination|tactile\s+vocal\s+fremitus|vocal\s+resonance|bronchophony|egophony|whispering\s+pectoriloquy|stony\s+dullness|hyperresonance|vesicular\s+breath\s+sound|bronchial\s+breathing|wheeze|rhonchi|crackles|crepitations|pleural\s+rub|tracheal\s+shift|barrel\s+chest.*exam|clubbing.*respiratory|percussion.*(?:pleural\s+effusion|pneumothorax|consolidation))\b", 7),
        ],
    ),
    "year2-respiratory-clinical-85340c5b22b4dd78": (
        "year2-respiratory", "Clinical",
        [
            (r"\b(epistaxis|little'?s?\s+area.*bleed|nasal\s+packing|quinsy|peritonsillar\s+abscess|retropharyngeal\s+abscess|ludwig'?s?\s+angina|stridor|hoarseness|tracheostomy|cricothyrotomy|acute\s+tonsillitis|adenoid\s+hypertrophy|deviated\s+nasal\s+septum|nasal\s+polyposis|sinusitis.*(?:maxillary|frontal|ethmoid|transillumination))\b", 7),
        ],
    ),
    "year2-resp-pharm-drug-therapy-cough": (
        "year2-respiratory", "Pharmacology",
        [
            (r"\b(antitussive|cough\s+(?:center|centre|suppressant|therapy)|dextromethorphan|codeine|noscapine|pholcodine|benzonatate|expectorant|guaifenesin|potassium\s+iodide|ammonium\s+chloride|mucolytic|bromhexine|ambroxol|n.?acetylcysteine|acetylcysteine|carbocisteine|erdosteine|dornase\s+alfa|demulcent|decongestant|oxymetazoline|pseudoephedrine|phenylephrine|rhinitis\s+medicamentosa)\b", 7),
        ],
    ),
    "year2-resp-physio-mechanics-breathing": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(mechanics\s+of\s+breathing|intrapleural\s+pressure|intra.?alveolar\s+pressure|transpulmonary\s+pressure|boyle'?s?\s+law|muscles\s+of\s+(?:inspiration|expiration)|quiet\s+inspiration|forced\s+expiration|accessory\s+muscles|non.?respiratory\s+function\s+of\s+(?:the\s+)?lung|ace.*lung|pneumothorax.*intrapleural)\b", 7),
        ],
    ),
    "year2-resp-physio-airway-resistance": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(airway\s+resistance|poiseuille.*airway|medium.?sized\s+bronchi|laminar\s+flow|turbulent\s+flow|reynolds\s+number|dynamic\s+(?:airway\s+)?compression|equal\s+pressure\s+point|radial\s+traction|effort.?independent|flow.?volume\s+loop|bronchoconstriction.*parasympathetic)\b", 7),
        ],
    ),
    "year2-resp-physio-elastic-behavior-surfactant": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(compliance|lung\s+compliance|chest\s+wall\s+compliance|hysteresis|elastic\s+recoil|surface\s+tension|laplace'?s?\s+law|pulmonary\s+surfactant|surfactant.*(?:tension|compliance|laplace|collapse|edema|premature)|work\s+of\s+breathing|elastic\s+work|resistive\s+work)\b", 7),
        ],
    ),
    "year2-resp-physio-lung-volumes-capacities": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(spirometr|tidal\s+volume|inspiratory\s+reserve|expiratory\s+reserve|residual\s+volume|vital\s+capacity|inspiratory\s+capacity|functional\s+residual\s+capacity|\bfrc\b|total\s+lung\s+capacity|\btlc\b|fev1|fvc|fev1/fvc|timed\s+vital\s+capacity|maximum\s+voluntary\s+ventilation|helium\s+dilution|body\s+plethysmograph|nitrogen\s+washout|dead\s+space|anatomic\s+dead\s+space|physiologic\s+dead\s+space|bohr\s+equation|alveolar\s+ventilation|minute\s+ventilation)\b", 7),
        ],
    ),
    "year2-resp-physio-ventilation-perfusion": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(ventilation.?perfusion|v/q\s+(?:ratio|mismatch|inequality)|va/q|west\s+zone|zone\s+[123]\s+of|apex.*base.*lung|base\s+of\s+the\s+lung|hypoxic\s+pulmonary\s+vasoconstriction|physiologic\s+shunt|right.?to.?left\s+shunt|alveolar\s+dead\s+space|a.?a\s+gradient)\b", 7),
        ],
    ),
    "year2-resp-physio-gas-exchange": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(gas\s+exchange|fick'?s?\s+law|diffusion\s+capacity|dlco|carbon\s+monoxide.*diffus|diffusion.?limited|perfusion.?limited|respiratory\s+membrane|alveolar\s+gas\s+equation|partial\s+pressure.*(?:o2|co2|pao2|paco2)|dalton'?s?\s+law|henry'?s?\s+law|solubility.*co2.*o2|nitrous\s+oxide.*perfusion)\b", 7),
        ],
    ),
    "year2-resp-physio-o2-transport": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(oxygen\s+transport|o2\s+transport|oxyhemoglobin|o2.?hb\s+dissociation|oxygen.?hemoglobin\s+dissociation|p50|shift\s+to\s+the\s+(?:right|left)|bohr\s+effect|oxygen\s+carrying\s+capacity|1\.34\s*ml|dissolved\s+o2|2,3.?dpg.*(?:shift|hb)|fetal\s+hemoglobin.*(?:left|affinity)|myoglobin.*hyperbolic|co\s+poisoning.*(?:left|saturation))\b", 7),
        ],
    ),
    "year2-resp-physio-co2-transport": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(co2\s+transport|carbon\s+dioxide\s+transport|carbaminohemoglobin|bicarbonate.*co2|chloride\s+shift|hamburger\s+phenomenon|band\s+3.*chloride|carbonic\s+anhydrase|haldane\s+effect|co2\s+dissociation\s+curve)\b", 7),
        ],
    ),
    "year2-resp-physio-hypoxia-cyanosis": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(hypoxia|hypoxic\s+hypoxia|anemic\s+hypoxia|stagnant\s+hypoxia|ischemic\s+hypoxia|histotoxic\s+hypoxia|cyanosis|central\s+cyanosis|peripheral\s+cyanosis|5\s*g.*reduced\s+hb|oxygen\s+therapy|o2\s+therapy|hyperbaric\s+oxygen|oxygen\s+toxicity|retrolental\s+fibroplasia|asphyxia|dyspnea|hypercapnia|hypocapnia|decompression\s+sickness|caisson)\b", 7),
        ],
    ),
    "year2-resp-physio-neural-control": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(neural\s+control\s+of\s+respiration|respiratory\s+center|dorsal\s+respiratory\s+group|\bdrg\b|ventral\s+respiratory\s+group|\bvrg\b|pre.?botzinger|pneumotaxic|apneustic|pontine\s+respiratory|hering.?breuer|inflation\s+reflex|deflation\s+reflex|j.?receptor|juxtapulmonary|irritant\s+receptor|cheyne.?stokes|biot'?s?\s+breathing|apneusis|vagotomy)\b", 7),
        ],
    ),
    "year2-resp-physio-regulation-respiration": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(chemical\s+regulation|chemoreceptor|central\s+chemoreceptor|peripheral\s+chemoreceptor|carotid\s+bod|aortic\s+bod|glomus\s+cell|hyperventilation|hypoventilation|csf\s+h\+|pco2.*ventilation|po2.*(?:60\s*mmhg|carotid)|respiratory\s+acidosis|respiratory\s+alkalosis|non.?chemical\s+regulation|cough\s+reflex|sneeze\s+reflex|yawning|swallowing\s+apnea)\b", 7),
        ],
    ),
    "year2-resp-physio-exercise-altitude": (
        "year2-respiratory", "Physiology",
        [
            (r"\b(high\s+altitude|acclimatization|mountain\s+sickness|hape|hace|barometric\s+pressure.*altitude|exercise.*(?:ventilation|respiration|o2\s+consumption|anaerobic\s+threshold)|deep\s+sea\s+diving|nitrogen\s+narcosis|scuba|boyle.*diving)\b", 7),
        ],
    ),

    # ==================== YEAR 2 CVS ====================
    "year2-cvs-anat-l-pericardium-heart": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(pericardium|fibrous\s+pericardium|serous\s+pericardium|transverse\s+pericardial\s+sinus|oblique\s+pericardial\s+sinus|base\s+of\s+the\s+heart|apex\s+of\s+the\s+heart|sternocostal\s+surface|diaphragmatic\s+surface|left\s+5th\s+intercostal|right\s+border\s+of\s+(?:the\s+)?heart|left\s+border\s+of\s+(?:the\s+)?heart)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-heart-2": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(right\s+atrium|left\s+atrium|right\s+ventricle|left\s+ventricle|crista\s+terminalis|sulcus\s+terminalis|musculi\s+pectinati|fossa\s+ovalis|limbus\s+fossae|moderator\s+band|septomarginal\s+trabecula|papillary\s+muscle|chordae\s+tendineae|trabeculae\s+carneae|infundibulum|conus\s+arteriosus|tricuspid\s+valve|mitral\s+valve|bicuspid\s+valve|aortic\s+valve|pulmonary\s+valve|fibrous\s+skeleton|triangle\s+of\s+koch|membranous\s+septum)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-heart-embryology-1": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(heart\s+tube|cardiogenic\s+(?:field|area|plate)|cardiac\s+looping|truncus\s+arteriosus|bulbus\s+cordis|primitive\s+ventricle|primitive\s+atrium|sinus\s+venosus|dextrocardia|situs\s+inversus|endocardial\s+cushion)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-heart-embryology-2-3": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(septum\s+primum|septum\s+secundum|ostium\s+primum|ostium\s+secundum|foramen\s+ovale|atrial\s+septal\s+defect|\basd\b|ventricular\s+septal\s+defect|\bvsd\b|aorticopulmonary\s+septum|spiral\s+septum|neural\s+crest.*heart|tetralogy\s+of\s+fallot|transposition\s+of\s+great|persistent\s+truncus|ebstein\s+anomaly)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-thoracic-vessels": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(ascending\s+aorta|arch\s+of\s+(?:the\s+)?aorta|descending\s+thoracic\s+aorta|brachiocephalic\s+(?:trunk|artery|vein)|superior\s+vena\s+cava|inferior\s+vena\s+cava.*thorax|pulmonary\s+trunk|ligamentum\s+arteriosum|azygos\s+arch)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-head-neck-vessels": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(common\s+carotid|external\s+carotid|internal\s+carotid|facial\s+artery|lingual\s+artery|maxillary\s+artery|superficial\s+temporal|occipital\s+artery|superior\s+thyroid|vertebral\s+artery|subclavian\s+artery|thyrocervical|costocervical|internal\s+jugular\s+vein|external\s+jugular|retromandibular|carotid\s+sheath)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-coronary-vessels": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(right\s+coronary\s+artery|left\s+coronary\s+artery|\brca\b|\blca\b|\blad\b|anterior\s+interventricular|posterior\s+interventricular|circumflex\s+artery|marginal\s+artery|coronary\s+sinus|great\s+cardiac\s+vein|middle\s+cardiac\s+vein|small\s+cardiac\s+vein|anterior\s+cardiac\s+vein|thebesian|venae\s+cordis\s+minimae|coronary\s+dominance|aortic\s+sinus)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-limb-vessels-1-2": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(axillary\s+artery|brachial\s+artery|profunda\s+brachii|radial\s+artery|ulnar\s+artery|superficial\s+palmar\s+arch|deep\s+palmar\s+arch|cephalic\s+vein|basilic\s+vein|median\s+cubital|femoral\s+artery|profunda\s+femoris|femoral\s+triangle|adductor\s+canal|popliteal\s+artery)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-limb-vessels-3": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(anterior\s+tibial|posterior\s+tibial|fibular\s+artery|peroneal\s+artery|dorsalis\s+pedis|plantar\s+arch|great\s+saphenous|small\s+saphenous|short\s+saphenous|perforating\s+vein|varicose.*saphenous)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-vessel-embryology": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(aortic\s+arch\s+deriv|pharyngeal\s+arch\s+arter|3rd\s+aortic\s+arch|4th\s+aortic\s+arch|6th\s+aortic\s+arch|vitelline\s+(?:artery|vein)|umbilical\s+(?:artery|vein)|cardinal\s+vein|subcardinal|supracardinal|coarctation\s+of\s+(?:the\s+)?aorta|double\s+aortic\s+arch|right\s+aortic\s+arch|aberrant\s+subclavian)\b", 7),
        ],
    ),
    "year2-cvs-anat-l-fetal-circulation": (
        "year2-cvs", "Anatomy & Embryology",
        [
            (r"\b(fetal\s+circulation|ductus\s+venosus|ligamentum\s+venosum|ductus\s+arteriosus|ligamentum\s+arteriosum|ligamentum\s+teres|medial\s+umbilical\s+ligament|patent\s+ductus\s+arteriosus|\bpda\b|fossa\s+ovalis.*birth|umbilical\s+vein.*oxygenated)\b", 7),
        ],
    ),
    "year2-cvs-bio-l-cardiac-fuels": (
        "year2-cvs", "Biochemistry",
        [
            (r"\b(cardiac\s+fuel|heart\s+muscle\s+(?:fuel|metabolism|substrate)|beta.?oxidation|carnitine\s+(?:shuttle|palmitoyltransferase|\bcpt\b)|ketone\s+bod.*heart|creatine\s+kinase|ck.?mb|troponin|ldh\s+isoenzyme|cardiac\s+biomarker|myocardial\s+metabolism)\b", 7),
        ],
    ),
    "year2-cvs-bio-l-fatty-acid-synthesis": (
        "year2-cvs", "Biochemistry",
        [
            (r"\b(fatty\s+acid\s+synth|acetyl.?coa\s+carboxylase|malonyl.?coa|fatty\s+acid\s+synthase|citrate\s+shuttle|atp.?citrate\s+lyase|palmitate|desaturase|elongase|essential\s+fatty\s+acid|linoleic|linolenic|arachidonic|de\s+novo\s+lipogenesis)\b", 7),
        ],
    ),
    "year2-cvs-bio-l-cholesterol-metabolism": (
        "year2-cvs", "Biochemistry",
        [
            (r"\b(cholesterol\s+(?:synth|metabolism|catabolism)|hmg.?coa\s+reductase|mevalonate|squalene|lanosterol|isoprenoid|farnesyl|bile\s+acid\s+synth|7.?alpha.?hydroxylase|srebp|acat|lcat)\b", 7),
        ],
    ),
    "year2-cvs-bio-l-lipoprotein-metabolism": (
        "year2-cvs", "Biochemistry",
        [
            (r"\b(lipoprotein|chylomicron|\bvldl\b|\bidl\b|\bldl\b|\bhdl\b|apoprotein|apo\s*(?:a.?i|b.?48|b.?100|c.?ii|e)\b|lipoprotein\s+lipase|\blpl\b|hepatic\s+lipase|cetp|reverse\s+cholesterol\s+transport|familial\s+hypercholesterolemia|fredrickson|hyperlipoproteinemia|tangier\s+disease|abetalipoproteinemia)\b", 7),
        ],
    ),
    "year2-cvs-cardiology-l-arrhythmias": (
        "year2-cvs", "Cardiology",
        [
            (r"\b(atrial\s+fibrillation|atrial\s+flutter|sawtooth|svt|supraventricular\s+tachycardia|ventricular\s+tachycardia|ventricular\s+fibrillation|torsades\s+de\s+pointes|wpw|wolff.?parkinson|delta\s+wave|av\s+block|wenckebach|mobitz|complete\s+heart\s+block|sick\s+sinus|cardioversion|defibrillation)\b", 6),
        ],
    ),
    "year2-cvs-cardiology-l-heart-failure": (
        "year2-cvs", "Cardiology",
        [
            (r"\b(heart\s+failure|congestive\s+heart\s+failure|left.?sided\s+heart\s+failure|right.?sided\s+heart\s+failure|orthopnea|paroxysmal\s+nocturnal\s+dyspnea|bnp|nt.?probnp|framingham\s+criteria|nyha\s+class|hfref|hfpef|jugular\s+venous\s+distension|hepatojugular|gallop\s+rhythm)\b", 6),
        ],
    ),
    "year2-cvs-clinical-presentations": (
        "year2-cvs", "Cardiology",
        [
            (r"\b(chest\s+pain|angina\s+pectoris|levine'?s?\s+sign|syncope|palpitation|cardiac\s+dyspnea|intermittent\s+claudication|ankle.?brachial|cardiac\s+auscultation|mitral\s+stenosis|aortic\s+stenosis|mitral\s+regurgitation|aortic\s+regurgitation|opening\s+snap|austin\s+flint|corrigan\s+pulse|water.?hammer)\b", 6),
        ],
    ),
    "year2-cvs-histo-l-heart-wall": (
        "year2-cvs", "Histology",
        [
            (r"\b(endocardium|myocardium|epicardium|subendocardial|purkinje\s+fiber.*(?:glycogen|large|pale|histol)|intercalated\s+disc|fascia\s+adherens|macula\s+adherens|gap\s+junction.*cardiac|cardiac\s+muscle.*(?:central\s+nucleus|branched|dyad|lipofuscin)|atrial\s+natriuretic.*granule|annulus\s+fibrosus|cardiac\s+valve.*histol)\b", 7),
        ],
    ),
    "year2-cvs-histo-l-vessel-structure": (
        "year2-cvs", "Histology",
        [
            (r"\b(tunica\s+intima|tunica\s+media|tunica\s+adventitia|internal\s+elastic\s+lamina|external\s+elastic\s+lamina|elastic\s+artery|conducting\s+artery|muscular\s+artery|distributing\s+artery|arteriole|metarteriole|continuous\s+capillary|fenestrated\s+capillary|sinusoid|discontinuous\s+capillary|pericyte|weibel.?palade|vasa\s+vasorum|nervi\s+vasorum|venule|valve.*vein|lymphatic\s+capillary)\b", 7),
        ],
    ),
    "year2-cvs-micro-l-infective-endocarditis": (
        "year2-cvs", "Microbiology",
        [
            (r"\b(infective\s+endocarditis|viridans\s+streptococ|streptococcus\s+mutans|streptococcus\s+sanguis|streptococcus\s+bovis|streptococcus\s+gallolyticus|staphylococcus\s+aureus.*endocard|staphylococcus\s+epidermidis.*prosthetic|enterococcus.*endocard|hacek|duke\s+criteria|coxiella.*endocard|subacute\s+bacterial\s+endocarditis|acute\s+bacterial\s+endocarditis)\b", 7),
        ],
    ),
    "year2-cvs-micro-l-rheumatic-fever": (
        "year2-cvs", "Microbiology",
        [
            (r"\b(rheumatic\s+fever.*(?:strep|pyogenes|aso|anti.?dnase|molecular\s+mimicry|m\s+protein|benzathine|penicillin|throat\s+culture|rapid\s+antigen)|group\s+a.*rheumatic)\b", 7),
        ],
    ),
    "year2-cvs-path-l-rheumatic-fever": (
        "year2-cvs", "Pathology",
        [
            (r"\b(rheumatic\s+(?:fever|heart\s+disease)|aschoff\s+(?:body|nodule)|anitschkow\s+cell|caterpillar\s+cell|mac.?callum\s+patch|bread.?and.?butter\s+pericarditis|fish.?mouth\s+stenosis|buttonhole\s+stenosis|verrucous\s+vegetation|jones\s+criteria|pancarditis|sydenham\s+chorea|erythema\s+marginatum|subcutaneous\s+nodule)\b", 7),
        ],
    ),
    "year2-cvs-path-l-endocardium-pericardium": (
        "year2-cvs", "Pathology",
        [
            (r"\b(endocarditis.*(?:vegetation|friable|osler|janeway|roth|splinter|marantic|nbte|libman.?sacks|calcific\s+aortic|mitral\s+valve\s+prolapse|myxomatous)|pericarditis|fibrinous\s+pericarditis|serofibrinous|purulent\s+pericarditis|hemorrhagic\s+pericarditis|constrictive\s+pericarditis|cardiac\s+tamponade|beck'?s?\s+triad|hemopericardium|hydropericardium)\b", 7),
        ],
    ),
    "year2-cvs-path-l-myocardium": (
        "year2-cvs", "Pathology",
        [
            (r"\b(myocarditis|coxsackie.*myocard|fiddler|giant\s+cell\s+myocarditis|cardiomyopathy|dilated\s+cardiomyopathy|hypertrophic\s+cardiomyopathy|asymmetric\s+septal\s+hypertrophy|myofiber\s+disarray|restrictive\s+cardiomyopathy|amyloidosis.*heart|endomyocardial\s+fibrosis|cardiac\s+myxoma|rhabdomyoma|left\s+ventricular\s+hypertrophy)\b", 7),
        ],
    ),
    "year2-cvs-path-l-atherosclerosis": (
        "year2-cvs", "Pathology",
        [
            (r"\b(atherosclerosis|atheroma|fatty\s+streak|fibrous\s+plaque|foam\s+cell|oxidized\s+ldl|endothelial\s+injury|plaque\s+rupture|monckeberg|medial\s+calcific\s+sclerosis|arteriolosclerosis|hyaline\s+arteriolosclerosis|hyperplastic\s+arteriolosclerosis|onion.?skin)\b", 7),
        ],
    ),
    "year2-cvs-path-l-ischemic-heart": (
        "year2-cvs", "Pathology",
        [
            (r"\b(myocardial\s+infarction|ischemic\s+heart\s+disease|transmural\s+infarct|subendocardial\s+infarct|coagulative\s+necrosis.*myocard|contraction\s+band\s+necrosis|wavy\s+fiber|dressler\s+syndrome|ventricular\s+aneurysm|cardiac\s+rupture|papillary\s+muscle\s+rupture|fibrinous\s+pericarditis.*mi|reperfusion\s+injury|prinzmetal|unstable\s+angina|sudden\s+cardiac\s+death)\b", 7),
        ],
    ),
    "year2-cvs-path-l-aneurysm": (
        "year2-cvs", "Pathology",
        [
            (r"\b(aneurysm|true\s+aneurysm|false\s+aneurysm|pseudoaneurysm|saccular|fusiform|abdominal\s+aortic\s+aneurysm|\baaa\b|syphilitic\s+aneurysm|tree.?bark|endarteritis\s+obliterans|berry\s+aneurysm|mycotic\s+aneurysm|aortic\s+dissection|dissecting\s+aneurysm|cystic\s+medial\s+degeneration|marfan.*aorta|stanford\s+type|debakey)\b", 7),
        ],
    ),
    "year2-cvs-path-l-vasculitis": (
        "year2-cvs", "Pathology",
        [
            (r"\b(vasculitis|giant\s+cell\s+arteritis|temporal\s+arteritis|takayasu|pulseless\s+disease|polyarteritis\s+nodosa|fibrinoid\s+necrosis|kawasaki|mucocutaneous\s+lymph\s+node|buerger|thromboangiitis\s+obliterans|c.?anca|p.?anca|microscopic\s+polyangiitis|churg.?strauss|eosinophilic\s+granulomatosis|henoch.?schonlein|iga\s+vasculitis|behcet|raynaud|kaposi\s+sarcoma|hemangioma|angiosarcoma)\b", 7),
        ],
    ),
    "year2-cvs-bio-lipids": (
        "year2-cvs", "Biochemistry",
        [
            (r"\b(triacylglycerol|triglyceride|free\s+fatty\s+acid|lipolysis|hormone.?sensitive\s+lipase|adipose\s+tissue.*lipolysis|beta.?oxidation.*(?:mitochondria|peroxisome)|ketogenesis|ketolysis|hmg.?coa\s+lyase|beta.?hydroxybutyrate|acetoacetate|lipid\s+profile|friedewald)\b", 7),
        ],
    ),
    "year2-cvs-path-cardiovascular": (
        "year2-cvs", "Pathology",
        [
            (r"\b(congenital\s+heart\s+disease|left.?to.?right\s+shunt|right.?to.?left\s+shunt|eisenmenger\s+syndrome|coarctation.*(?:rib\s+notching|hypertension)|hypertensive\s+heart\s+disease|concentric\s+hypertrophy|cor\s+pulmonale.*heart|deep\s+vein\s+thrombosis|varicose\s+vein|thrombophlebitis|lymphedema)\b", 7),
        ],
    ),
    "year2-cvs-pharm-l-arrhythmia-drugs": (
        "year2-cvs", "Pharmacology",
        [
            (r"\b(antiarrhythmic|vaughan\s+williams|class\s+(?:i|ia|ib|ic|ii|iii|iv)\b|quinidine|procainamide|disopyramide|lidocaine|mexiletine|phenytoin.*arrhyth|flecainide|propafenone|amiodarone|sotalol|dofetilide|ibutilide|dronedarone|adenosine|verapamil.*arrhyth|diltiazem.*arrhyth|esmolol|cinchonism.*quinidine|lupus.*procainamide|pulmonary\s+fibrosis.*amiodarone|corneal\s+microdeposit|torsades.*class)\b", 7),
        ],
    ),
    "year2-cvs-pharm-l-diuretics": (
        "year2-cvs", "Pharmacology",
        [
            (r"\b(diuretic|loop\s+diuretic|furosemide|bumetanide|torsemide|ethacrynic\s+acid|thiazide|hydrochlorothiazide|chlorthalidone|indapamide|metolazone|potassium.?sparing|spironolactone|eplerenone|amiloride|triamterene|carbonic\s+anhydrase\s+inhibitor|acetazolamide|osmotic\s+diuretic|mannitol|tolvaptan|conivaptan|ototoxicity.*furosemide|gynecomastia.*spironolactone|nkcc2|ncc\s+cotransporter)\b", 7),
        ],
    ),
    "year2-cvs-pharm-l-heart-failure-drugs": (
        "year2-cvs", "Pharmacology",
        [
            (r"\b(digoxin|digitoxin|cardiac\s+glycoside|na\+/k+\s+atpase|digibind|digoxin\s+immune\s+fab|dobutamine|dopamine.*heart\s+failure|milrinone|inamrinone|bipyridine|pde.?3\s+inhibitor|sacubitril|neprilysin|entresto|ivabradine|hydralazine.*isosorbide|carvedilol.*heart\s+failure|bisoprolol|heart\s+failure.*(?:drug|therapy|mortality|inotrop)|xanthopsia|yellow.?green\s+halo)\b", 7),
        ],
    ),
    "year2-cvs-pharm-l-hyperlipidemia-drugs": (
        "year2-cvs", "Pharmacology",
        [
            (r"\b(statin|atorvastatin|simvastatin|rosuvastatin|pravastatin|lovastatin|fluvastatin|hmg.?coa\s+reductase\s+inhibitor|rhabdomyolysis|myopathy.*statin|ezetimibe|npc1l1|cholestyramine|colestipol|colesevelam|bile\s+acid\s+sequestrant|niacin|nicotinic\s+acid|flushing.*niacin|fibrate|gemfibrozil|fenofibrate|ppar.?alpha|evolocumab|alirocumab|pcsk9\s+inhibitor|lomitapide|mipomersen|hyperlipidemia|dyslipidemia)\b", 7),
        ],
    ),
    "year2-cvs-pharm-l-ihd-drugs": (
        "year2-cvs", "Pharmacology",
        [
            (r"\b(antianginal|nitroglycerin|glyceryl\s+trinitrate|isosorbide\s+(?:dinitrate|mononitrate)|amyl\s+nitrite|nitrate\s+tolerance|monday\s+disease|sildenafil.*nitrate|ranolazine|trimetazidine|nicorandil|ivabradine.*angina|variant\s+angina.*(?:calcium|nitrate)|prinzmetal.*drug|angina.*(?:drug|beta\s+blocker|nitrate|verapamil))\b", 7),
        ],
    ),
    "year2-cvs-pharm-l-hypertension-drugs": (
        "year2-cvs", "Pharmacology",
        [
            (r"\b(antihypertensive|ace\s+inhibitor|captopril|enalapril|lisinopril|ramipril|bradykinin.*cough|angioedema.*ace|arb|losartan|valsartan|candesartan|irbesartan|aliskiren|calcium\s+channel\s+blocker|amlodipine|nifedipine|nicardipine|felodipine|clevidipine|alpha.?1\s+blocker|prazosin|terazosin|doxazosin|methyldopa|clonidine|guanfacine|reserpine|hydralazine|minoxidil|diazoxide|sodium\s+nitroprusside|thiocyanate|cyanide.*nitroprusside|fenoldopam|labetalol|hypertensive\s+emergency|pregnancy.*hypertension)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-overview": (
        "year2-cvs", "Physiology",
        [
            (r"\b(functional\s+anatomy\s+of\s+cvs|series\s+and\s+parallel|systemic\s+(?:and|vs|versus)\s+pulmonary\s+circulation|pulmonary\s+circulation.*(?:low\s+pressure|resistance)|resistance\s+vessels|capacitance\s+vessels|exchange\s+vessels|windkessel\s+vessels|blood\s+distribution.*veins|60.?70%.*veins|hemodynamics|velocity\s+of\s+blood\s+flow|total\s+cross.?sectional\s+area|cross.?sectional\s+area.*(?:capillar|velocity)|reynolds\s+number.*blood|laminar.*turbulent.*blood|poiseuille'?s?\s+law.*(?:radius|fourth\s+power|resistance)|vascular\s+distensibility|vascular\s+compliance)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-electric-activity": (
        "year2-cvs", "Physiology",
        [
            (r"\b(pacemaker\s+potential|prepotential|funny\s+current|\bif\b|sa\s+node.*(?:rate|discharge|pacemaker)|av\s+nodal\s+delay|purkinje.*conduction\s+velocity|cardiac\s+action\s+potential|phase\s+[01234]\b|plateau\s+phase|l.?type\s+calcium|t.?type\s+calcium|fast\s+response|slow\s+response|overdrive\s+suppression|refractory\s+period.*(?:cardiac|absolute|relative|effective)|tetanization.*cardiac|excitability.*heart|conductivity.*heart|rhythmicity)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-mechanical-activity": (
        "year2-cvs", "Physiology",
        [
            (r"\b(excitation.?contraction\s+coupling.*cardiac|calcium.?induced\s+calcium\s+release|\bcicr\b|ryanodine|serca|phospholamban|frank.?starling\s+law|heterometric\s+autoregulation|homeometric|anrep\s+effect|bowditch|treppe|staircase\s+phenomenon|preload|afterload|contractility|inotropic|lusitropic|all.?or.?none\s+law.*heart|length.?tension.*cardiac)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-ecg": (
        "year2-cvs", "Physiology",
        [
            (r"\b(ecg|ekg|electrocardiogram|einthoven|limb\s+lead|lead\s+(?:i|ii|iii|avr|avl|avf|v1|v2|v3|v4|v5|v6)\b|p\s+wave|qrs\s+complex|t\s+wave|u\s+wave|pr\s+interval|qt\s+interval|st\s+segment|j\s+point|mean\s+electrical\s+axis|left\s+axis\s+deviation|right\s+axis\s+deviation|paper\s+speed.*25\s*mm)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-arrhythmia-mechanisms": (
        "year2-cvs", "Physiology",
        [
            (r"\b(re.?entry|reentry|circus\s+movement|unidirectional\s+block|triggered\s+activity|early\s+afterdepolarization|\bead\b|delayed\s+afterdepolarization|\bdad\b|ectopic\s+focus|extrasystole|premature\s+ventricular|compensatory\s+pause|sinus\s+arrhythmia|heart\s+block.*(?:first|second|third|wenckebach|stokes.?adams))\b", 7),
        ],
    ),
    "year2-cvs-phys-l-cardiac-cycle": (
        "year2-cvs", "Physiology",
        [
            (r"\b(cardiac\s+cycle|isovolumetric\s+contraction|isovolumetric\s+relaxation|rapid\s+ejection|reduced\s+ejection|rapid\s+filling|reduced\s+filling|diastasis|atrial\s+systole|dicrotic\s+notch|incisura|end.?diastolic\s+volume|\bedv\b|end.?systolic\s+volume|\besv\b|ejection\s+fraction|pressure.?volume\s+loop|wiggers|heart\s+sound|first\s+heart\s+sound|second\s+heart\s+sound|third\s+heart\s+sound|fourth\s+heart\s+sound|physiological\s+splitting|jugular\s+venous\s+pulse|[acv]\s+wave.*(?:jvp|venous)|[xy]\s+descent)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-cardiac-output": (
        "year2-cvs", "Physiology",
        [
            (r"\b(cardiac\s+output|\bcop\b|cardiac\s+index|stroke\s+volume|fick\s+principle|indicator\s+dilution|thermodilution|venous\s+return.*(?:cardiac\s+output|curve)|vascular\s+function\s+curve|mean\s+systemic\s+filling\s+pressure|guyton|bainbridge\s+reflex)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-cardiac-reserve": (
        "year2-cvs", "Physiology",
        [
            (r"\b(cardiac\s+reserve|heart\s+rate\s+reserve|stroke\s+volume\s+reserve|systolic\s+reserve|diastolic\s+reserve|venous\s+reserve|athlete'?s?\s+heart.*reserve)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-coronary-circulation": (
        "year2-cvs", "Physiology",
        [
            (r"\b(coronary\s+(?:blood\s+flow|circulation|perfusion|reserve|autoregulation)|adenosine.*coronary|diastole.*coronary|systolic\s+compression.*coronary|subendocardial\s+ischemia|oxygen\s+extraction.*(?:myocard|coronary|70|75))\b", 7),
        ],
    ),
    "year2-cvs-phys-l-control-centers": (
        "year2-cvs", "Physiology",
        [
            (r"\b(vasomotor\s+center|vasoconstrictor\s+area|vasodilator\s+area|cardioinhibitory|cardioacceleratory|rvlm|nucleus\s+tractus\s+solitarius|\bnts\b|nucleus\s+ambiguus|sympathetic\s+vasomotor\s+tone|vagal\s+tone|cushing\s+reflex|cns\s+ischemic\s+response)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-arterial-pressure": (
        "year2-cvs", "Physiology",
        [
            (r"\b(arterial\s+blood\s+pressure|\babp\b|systolic\s+blood\s+pressure|diastolic\s+blood\s+pressure|pulse\s+pressure|mean\s+arterial\s+pressure|\bmap\b|korotkoff|sphygmomanometer|total\s+peripheral\s+resistance|\btpr\b|arterial\s+pulse|dicrotic\s+wave|orthostatic\s+hypotension)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-arterial-regulation": (
        "year2-cvs", "Physiology",
        [
            (r"\b(baroreceptor|carotid\s+sinus|aortic\s+arch\s+baroreceptor|hering'?s?\s+nerve|buffer\s+nerve|short.?term\s+regulation|intermediate.*regulation|long.?term\s+regulation|renin.?angiotensin|\braas\b|angiotensin\s+ii|aldosterone.*blood\s+pressure|pressure\s+natriuresis|stress\s+relaxation|capillary\s+fluid\s+shift|valsalva\s+maneuver|mary'?s?\s+law|marey'?s?\s+law)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-shock": (
        "year2-cvs", "Physiology",
        [
            (r"\b(circulatory\s+shock|hypovolemic\s+shock|hemorrhagic\s+shock|cardiogenic\s+shock|distributive\s+shock|anaphylactic\s+shock|neurogenic\s+shock|septic\s+shock.*physio|compensated\s+shock|progressive\s+shock|irreversible\s+shock|hemorrhage.*(?:compensat|autotransfusion|vasoconstriction))\b", 7),
        ],
    ),
    "year2-cvs-phys-l-exercise": (
        "year2-cvs", "Physiology",
        [
            (r"\b(cvs\s+response.*exercise|exercise.*(?:cardiac\s+output|blood\s+pressure|heart\s+rate|tpr|skeletal\s+muscle\s+blood\s+flow|venous\s+return|diastolic\s+pressure|systolic\s+pressure)|isotonic\s+exercise|isometric\s+exercise|central\s+command|muscle\s+pump.*exercise)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-heart-rate": (
        "year2-cvs", "Physiology",
        [
            (r"\b(regulation\s+of\s+heart\s+rate|chronotropic|sinus\s+bradycardia|sinus\s+tachycardia|bainbridge\s+reflex|marey'?s?\s+law|bezold.?jarisch|oculocardiac\s+reflex|vagal\s+escape|respiratory\s+sinus\s+arrhythmia|right\s+vagus.*sa\s+node|left\s+vagus.*av\s+node)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-arteriolar-diameter": (
        "year2-cvs", "Physiology",
        [
            (r"\b(arteriolar\s+(?:diameter|tone|resistance)|myogenic\s+theory|bayliss\s+effect|active\s+hyperemia|reactive\s+hyperemia|autoregulation\s+of\s+blood\s+flow|nitric\s+oxide|\bedrf\b|endothelin|prostacyclin.*vasodil|histamine.*vasodil|bradykinin.*vasodil|sympathetic\s+cholinergic|axon\s+reflex|triple\s+response|lewis\s+triple)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-venous-circulation": (
        "year2-cvs", "Physiology",
        [
            (r"\b(venous\s+(?:return|pressure|circulation|tone)|central\s+venous\s+pressure|\bcvp\b|skeletal\s+muscle\s+pump|respiratory\s+pump|thoracic\s+pump|hydrostatic\s+indifference|gravity.*venous|valves\s+of\s+veins)\b", 7),
        ],
    ),
    "year2-cvs-phys-l-microcirculation": (
        "year2-cvs", "Physiology",
        [
            (r"\b(microcirculation|starling\s+forces|starling'?s?\s+law\s+of\s+capillar|capillary\s+(?:hydrostatic|filtration|reabsorption|exchange|permeability|pressure|oncotic)|filtration\s+coefficient|reflection\s+coefficient|interstitial\s+fluid\s+pressure|lymphatic\s+(?:flow|drainage|pump)|edema.*(?:starling|oncotic|hydrostatic|lymphatic|capillary)|precapillary\s+sphincter|vasomotion|colloid\s+osmotic\s+pressure.*capillary|net\s+filtration\s+pressure)\b", 7),
        ],
    ),
}

# Precompile regexes for fast classification
_COMPILED_MODULES = {
    mid: [re.compile(p, re.I) for p in pats] for mid, pats in MODULE_PATTERNS.items()
}
_COMPILED_LESSONS: dict[str, tuple[str, str, list[tuple[re.Pattern, int]]]] = {
    lid: (mid, subj, [(re.compile(p, re.I), w) for p, w in rules])
    for lid, (mid, subj, rules) in LESSON_RULES.items()
}

SUBJECT_HINTS = {
    "Anatomy": re.compile(r"\b(anatomy|embryology|anatom|cartilage|muscle|nerve|artery|vein|foramen|sinus|fissure|lobe|hilum|rib|sternum|diaphragm|pleura|larynx|trachea|mediastinum|septum|ventricle|atrium|pericardium|thoracic\s+duct)\b", re.I),
    "Anatomy & Embryology": re.compile(r"\b(anatomy|embryology|aortic\s+arch|heart\s+tube|septum\s+primum|ductus|foramen\s+ovale|coronary\s+sinus|pericardium|brachial|femoral|carotid|saphenous|papillary\s+muscle|crista\s+terminalis)\b", re.I),
    "Biochemistry": re.compile(r"\b(biochem|enzyme|kinase|dehydrogenase|synthase|reductase|pathway|cycle|atp|nadh|nadph|fadh|cytochrome|heme|porphyria|bilirubin|ferritin|hepcidin|folate|cobalamin|g6pd|cholesterol|lipoprotein|fatty\s+acid|phospholipid|glycolysis|krebs)\b", re.I),
    "Histology": re.compile(r"\b(histolog|epithelium|epith|stain|microscop|granule|lamina|tunica|pneumocyte|goblet|cilia|clara\s+cell|hassall|pals|billroth|intercalated\s+disc|endocardium|mesothelium|pericyte|reticulocyte|megakaryocyte|hyalomere|biconcave)\b", re.I),
    "Microbiology": re.compile(r"\b(microbiolog|bacteria|virus|fungus|fungi|gram.?positive|gram.?negative|culture|agar|stain|toxin|vaccine|streptococ|staphylococ|mycobacter|bordetella|legionella|mycoplasma|chlamyd|haemophilus|klebsiella|corynebacter|yersinia|borrelia|rickettsia|brucella|hiv|ebv|cmv|parvovirus|ebola|dengue|aspergillus|pneumocystis)\b", re.I),
    "Parasitology": re.compile(r"\b(parasit|plasmodium|malaria|anopheles|culex|aedes|mosquito|trypanosom|leishmania|toxoplasma|wuchereria|filaria|paragonimus|loeffler|dust\s+mite|sandfly|tsetse|larva|oocyst|cyst|trophozoite|schizont|sporozoite|egg|fluke|vector)\b", re.I),
    "Pathology": re.compile(r"\b(patholog|carcinoma|sarcoma|lymphoma|leukemia|myeloma|aneurysm|vasculitis|atherosclerosis|infarct|necrosis|granuloma|fibrosis|emphysema|bronchiectasis|pneumoconiosis|silicosis|asbestosis|sarcoidosis|mesothelioma|atelectasis|ards|rhinoscleroma|aschoff|reed.?sternberg|auer\s+rod|myocarditis|cardiomyopathy|pericarditis|endocarditis|anemia|polycythemia)\b", re.I),
    "Pharmacology": re.compile(r"\b(pharmacolog|drug|therapy|inhibitor|agonist|antagonist|blocker|receptor|toxicity|side\s+effect|adverse|contraindicat|dose|half.?life|salbutamol|ipratropium|theophylline|montelukast|isoniazid|rifamp|ethambutol|pyrazinamide|digoxin|amiodarone|lidocaine|furosemide|thiazide|spironolactone|captopril|losartan|amlodipine|statin|nitroglycerin|heparin|warfarin|aspirin|clopidogrel|chloroquine|primaquine|artemisinin|deferoxamine)\b", re.I),
    "Physiology": re.compile(r"\b(physiolog|pressure|volume|compliance|resistance|spirometr|ventilation|perfusion|diffusion|dissociation|hypoxia|cyanosis|chemoreceptor|baroreceptor|cardiac\s+cycle|cardiac\s+output|stroke\s+volume|ecg|pacemaker|action\s+potential|starling|hemostasis|clotting|bleeding\s+time|blood\s+group|erythropoiesis|plasma\s+protein|phagocytosis|chemotaxis|vasomotor|shock|exercise)\b", re.I),
    "Cardiology": re.compile(r"\b(cardiology|clinical|nyha|framingham|auscultation|murmur|orthopnea|chest\s+pain|syncope|cardioversion|defibrillation|ecg\s+strip)\b", re.I),
}


def normalize_subject(raw_subject: str, module_id: str) -> str:
    s = (raw_subject or "").strip()
    if not s:
        return ""
    sl = s.lower()
    if "micro" in sl or "immun" in sl:
        return "Immunology" if module_id == "year1-introduction" and "immun" in sl else "Microbiology"
    if "anat" in sl or "embryo" in sl:
        return "Anatomy & Embryology" if module_id == "year2-cvs" else "Anatomy"
    if "phys" in sl:
        return "Physiology"
    if "hist" in sl:
        return "Histology"
    if "biochem" in sl or re.search(r"\bbio\b", sl):
        return "Biochemistry"
    if "path" in sl:
        return "Pathology"
    if "pharm" in sl:
        return "Pharmacology"
    if "para" in sl:
        return "Parasitology"
    if "cardio" in sl:
        return "Cardiology"
    if "genet" in sl:
        return "Genetics"
    return s


def infer_module_from_text(text: str, hint: str = "") -> str:
    if hint and hint in ("year2-blood", "year2-respiratory", "year2-cvs", "year1-introduction",
                         "year1-general-pharmacology", "year1-general-pathology", "year1-infection", "year1-locomotor"):
        return hint
    scores = {}
    for mid, pats in _COMPILED_MODULES.items():
        cnt = sum(len(p.findall(text)) for p in pats)
        if cnt:
            scores[mid] = cnt
    if not scores:
        return hint or ""
    best = max(scores.items(), key=lambda x: x[1])
    return best[0]


def classify_question(
    question_text: str,
    choices_text: str,
    module_hint: str = "",
    subject_hint: str = "",
    lesson_hints: list[str] | None = None,
    title_context: str = "",
) -> tuple[str, str, str | None, int]:
    """Return (moduleId, subject, lessonId_or_None, confidence_score)."""
    combined_q = f"{question_text} {choices_text}"
    combined_all = f"{title_context} {combined_q}"

    # Resolve module
    mod = infer_module_from_text(combined_all, hint=module_hint)
    if not mod:
        return "", "", None, 0

    # Normalize subject hint from title/breadcrumbs if missing
    subj = normalize_subject(subject_hint, mod)
    if not subj and title_context:
        tl = title_context.lower()
        for kw, name in [
            ("pharma", "Pharmacology"),
            ("patho", "Pathology"),
            ("physio", "Physiology"),
            ("histo", "Histology"),
            ("biochem", "Biochemistry"),
            ("micro", "Microbiology"),
            ("para", "Parasitology"),
            ("anat", "Anatomy & Embryology" if mod == "year2-cvs" else "Anatomy"),
            ("embryo", "Anatomy & Embryology" if mod == "year2-cvs" else "Anatomy"),
            ("cardio", "Cardiology"),
        ]:
            if kw in tl:
                subj = name
                break

    # If exact single theory lesson hint is provided (not an -assessments/-finals/-practical bucket), prefer it
    if lesson_hints:
        theory_hints = [
            lid for lid in lesson_hints
            if lid in _COMPILED_LESSONS and _COMPILED_LESSONS[lid][0] == mod
        ]
        if len(theory_hints) == 1:
            lid = theory_hints[0]
            return mod, _COMPILED_LESSONS[lid][1], lid, 20

    # Score candidate lessons inside this module (and subject if known).
    # Weight question stem matches 3x higher than choice matches so distractor options never hijack topic routing!
    best_lid = None
    best_subj = subj
    best_score = 0

    for lid, (lmod, lsubj, rules) in _COMPILED_LESSONS.items():
        if lmod != mod:
            continue
        if subj and lsubj != subj:
            if not (subj == "Cardiology" and lsubj in ("Physiology", "Pathology")):
                continue
        score = 0
        for pat, weight in rules:
            stem_matches = pat.findall(question_text)
            choice_matches = pat.findall(choices_text)
            if stem_matches:
                score += weight * 2 * min(len(stem_matches), 2)
            if choice_matches:
                score += max(2, weight // 2) * min(len(choice_matches), 2)
        # Small boost if title_context explicitly names the lesson topic
        if score == 0 and title_context:
            for pat, weight in rules:
                if pat.search(title_context):
                    score += max(2, weight // 2)
        if score > best_score:
            best_score = score
            best_lid = lid
            best_subj = lsubj

    # Require confident match (>= 8 points with explicit subject, >= 10 without)
    threshold = 8 if subj else 10
    if best_lid and best_score >= threshold:
        return mod, best_subj, best_lid, best_score

    # Fallback subject inference if lesson wasn't confident enough
    if not subj:
        subj_scores = {}
        for sname, pat in SUBJECT_HINTS.items():
            if mod == "year2-cvs" and sname == "Anatomy":
                continue
            if mod != "year2-cvs" and sname in ("Anatomy & Embryology", "Cardiology"):
                continue
            c = len(pat.findall(combined_q))
            if c:
                subj_scores[sname] = c
        if subj_scores:
            subj = max(subj_scores.items(), key=lambda x: x[1])[0]

    return mod, subj, None, best_score
