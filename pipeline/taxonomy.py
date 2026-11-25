"""Area taxonomy + rule-based tagging. Every pattern is a regex matched on lower-cased text.

Score = 3 per title hit + 1 per abstract/keyword hit (each pattern counted once per field).
An area is assigned when score >= its `min` (default 2), so one clear abstract mention is
not enough on its own unless the pattern is very specific (min 1).
"""
import re

import reference

GROUPS = [
    ("agri", "Agriculture & food"),
    ("earth", "Earth & environment"),
    ("med", "Medicine & life science"),
    ("sec", "Security, heritage & industry"),
    ("tech", "Technology & methods"),
]

# slug, group, name, description, patterns, min score
AREAS = [
    # ---------------- Agriculture & food
    ("agri-crops", "agri", "Crop health & precision agriculture",
     "Yield, nutrients, water stress, chlorophyll and crop monitoring in the field.",
     [r"\bcrops?\b", r"\byield\b", r"precision (?:agricultur|farm)", r"\bnitrogen\b", r"chlorophyll content",
      r"water stress", r"drought stress", r"\bwheat\b", r"\bmaize\b|\bcorn\b", r"\brice\b|paddy", r"soybean",
      r"\bcotton\b", r"potato", r"sugar ?cane|sugar ?beet", r"vineyard|grapevine", r"orchard", r"leaf area index|\blai\b",
      r"irrigation", r"fertili[sz]", r"agronom", r"canopy (?:nitrogen|temperature|cover)", r"\bndvi\b",
      r"vegetation ind(?:ex|ices)", r"tea plant|tea garden", r"barley|sorghum|canola|rapeseed", r"crop monitoring"], 3),
    ("plant-disease", "agri", "Plant disease & pest detection",
     "Detecting infections, fungi, viruses and insect damage, often before symptoms are visible.",
     [r"plant diseases?|crop diseases?|leaf diseases?", r"\bblight\b", r"\brust\b", r"powdery mildew|downy mildew|\bmildew\b",
      r"fungal|fungus|fusarium|botrytis|phytophthora", r"\bpathogen", r"\bvirus\b|viral infection", r"\bpests?\b|insect damage|aphid|mite",
      r"pre-?symptomatic|asymptomatic|early detection of .{0,30}(?:disease|infection)", r"\binfect(?:ed|ion)\b",
      r"huanglongbing|citrus greening", r"\bscab\b|\brot\b|anthracnose|leaf spot", r"nematode", r"bacterial (?:wilt|spot|blight)",
      r"verticillium|xylella|wilt\b"], 3),
    ("phenotyping", "agri", "Plant phenotyping & breeding",
     "High-throughput measurement of plant traits for breeding and plant science.",
     [r"phenotyp", r"phenomic", r"breeding", r"genotypes?\b", r"cultivars?\b", r"high-throughput", r"plant traits?|trait estimation",
      r"germplasm", r"\bqtl\b|\bgwas\b"], 3),
    ("weeds", "agri", "Weed & invasive plant detection",
     "Telling weeds from crops and mapping invasive species.",
     [r"\bweeds?\b", r"invasive (?:plant|species)", r"herbicide", r"weed[- ]crop|crop[- ]weed"], 2),
    ("fruit-veg", "agri", "Fruit & vegetable quality",
     "Ripeness, bruises, defects, sugar content and shelf life of produce.",
     [r"\bfruits?\b", r"\bapples?\b", r"\bpears?\b", r"tomato", r"strawberr", r"\bbananas?\b|\bmangoes?\b|\bmango\b",
      r"citrus|\boranges?\b|mandarin", r"\bgrapes?\b", r"blueberr|cherr(?:y|ies)|kiwi|peach|avocado|melon|jujube|date palm",
      r"vegetables?", r"\bbruis", r"ripeness|maturity stage|ripening", r"soluble solids|\bssc\b|sugar content|firmness",
      r"shelf[- ]life|postharvest|post-harvest", r"\bpeel\b|\bpulp\b"], 3),
    ("meat-fish", "agri", "Meat, fish & animal products",
     "Freshness, spoilage, fat and contamination of meat, fish, eggs and dairy.",
     [r"\bmeat\b|\bbeef\b|\bpork\b|\bchicken\b|poultry|\blamb\b|mutton", r"\bfish\b|fillet|salmon|\btuna\b|shrimp|seafood|surimi",
      r"\beggs?\b(?! of)", r"freshness|spoilage", r"\bpse\b|marbling|intramuscular fat", r"total volatile basic nitrogen|tvb-n",
      r"\bdairy\b|cheese|\bmilk\b", r"carcass", r"woody breast"], 3),
    ("grain-seeds", "agri", "Grain, seeds & nuts",
     "Seed viability and variety, grain contamination, mycotoxins and nut quality.",
     [r"\bseeds?\b", r"\bgrains?\b|kernels?", r"viability|vigou?r|germination", r"mycotoxin|aflatoxin|deoxynivalenol|\bdon\b contamination",
      r"\bnuts?\b|peanut|almond|walnut|hazelnut|pistachio", r"variety (?:identification|classification|discrimination)",
      r"coffee beans?|cocoa beans?", r"\bflour\b"], 3),
    ("food-fraud", "agri", "Food authenticity, oils & beverages",
     "Adulteration, geographic origin and fraud in oils, honey, wine, milk, spices, tea and coffee.",
     [r"adulterat", r"authenticit|counterfeit food|food fraud", r"geographical origin|geographic origin|provenance",
      r"olive oil|edible oils?|vegetable oils?|sesame oil|canola oil|sunflower oil", r"\bhoney\b", r"\bwines?\b|whisk(?:e)?y|\bbeer\b|liquor|baijiu",
      r"\bspices?\b|saffron|turmeric|paprika|chili powder|black pepper", r"\btea\b", r"\bcoffee\b", r"milk powder|infant formula",
      r"\bjuice\b", r"food (?:safety|quality)"], 3),
    ("livestock", "agri", "Livestock, animals & wildlife",
     "Animal health, welfare and wildlife monitoring.",
     [r"livestock|cattle|\bcows?\b|dairy cows|\bpigs?\b|swine|sheep|goats?\b", r"animal (?:health|welfare|behaviou?r)",
      r"wildlife|\bbirds?\b|mammal|insects? (?:species|identification)|mosquito|\bbees?\b|honeybee", r"veterinar", r"aquaculture|fish farm"], 3),
    # ---------------- Earth & environment
    ("forestry", "earth", "Forestry & vegetation ecology",
     "Tree species, forest health, biomass, mangroves and vegetation mapping.",
     [r"(?<!random )\bforests?\b|forestry", r"tree species|(?<!decision )(?<!regression )\btrees?\b", r"forest canopy|tree canopy|canopy height", r"forest biomass|above-?ground biomass of (?:forest|tree)", r"mangrove", r"deforestation|logging",
      r"bark beetle|forest health|defoliation", r"grassland|savanna|shrub", r"vegetation (?:mapping|classification|cover)",
      r"biodiversity|species richness", r"wetland"], 3),
    ("water", "earth", "Water quality & aquatic ecosystems",
     "Chlorophyll-a, algal blooms, turbidity, coastal waters, coral reefs and seagrass.",
     [r"water quality", r"chlorophyll[- ]a\b", r"algal bloom|harmful algae|cyanobacteria|\bhabs?\b", r"turbidity|suspended (?:sediment|matter)",
      r"\blakes?\b|reservoir|\brivers?\b|estuar", r"coastal|\bocean\b|\bsea\b|marine", r"coral|seagrass|kelp|macroalgae|seaweed",
      r"bathymetr", r"inland waters?", r"\bcdom\b|colou?red dissolved"], 3),
    ("soil", "earth", "Soil",
     "Soil organic carbon, moisture, salinity, texture and contamination.",
     [r"\bsoils?\b", r"soil organic (?:carbon|matter)|\bsoc\b", r"soil moisture", r"salini[sz]|salt-affected", r"heavy metals? in soil|soil contamination",
      r"soil texture|clay content", r"land degradation|erosion"], 3),
    ("geology", "earth", "Geology, minerals & mining",
     "Mineral and lithology mapping, alteration zones, ore and mine sites.",
     [r"mineral", r"litholog", r"alteration (?:zone|mineral|mapping)", r"\bores?\b|ore deposits?|porphyry|gold (?:deposit|mineraliz|ore)|copper deposit|rare earth",
      r"\bmining\b|mine site|tailings", r"geolog", r"\brocks?\b|outcrop", r"drill core|core scanning"], 3),
    ("landcover", "earth", "Land cover, urban & change detection",
     "Land use and land cover maps, urban areas and change over time from satellites.",
     [r"land[- ]cover", r"land[- ]use", r"\blulc\b", r"urban|built-up|impervious|buildings?\b", r"change detection",
      r"scene classification", r"\bcities\b|\bcity\b", r"road extraction"], 3),
    ("environment", "earth", "Pollution, oil spills & environment",
     "Pollution, oil spills, plastics in nature, methane plumes and air quality.",
     [r"pollut", r"oil spill|oil slick", r"(?:marine|ocean|floating|beach) (?:litter|plastics?|debris)|microplastic",
      r"methane|greenhouse gas|\bco2\b emission|plume", r"air quality|aerosol", r"contaminat", r"environmental monitoring",
      r"glacier|snow|\bice\b|permafrost", r"climate change"], 3),
    ("disaster", "earth", "Wildfire, flood & disaster",
     "Burned areas, fire severity, floods, landslides and damage mapping.",
     [r"wildfire|forest fire|\bfires?\b", r"burn(?:ed|t) area|burn severity", r"\bfloods?\b|flooding|inundation", r"landslide",
      r"earthquake|disaster|damage assessment", r"volcan"], 3),
    ("uav", "earth", "Drone (UAV) imaging",
     "Multispectral and hyperspectral cameras flown on drones.",
     [r"\buavs?\b", r"\bdrones?\b", r"unmanned aerial", r"\buas\b|\brpas\b", r"quadcopter|multirotor|fixed-wing"], 2),
    # ---------------- Medicine & life science
    ("cancer-pathology", "med", "Cancer detection & pathology",
     "Finding tumours in tissue and pathology slides.",
     [r"cancer|tumou?r|carcinoma|malignan|neoplas|oncolog", r"patholog|histolog|biops", r"melanoma|glioma|glioblastoma",
      r"lymph node|metasta", r"margin assessment|resection margin"], 3),
    ("skin-wounds", "med", "Skin, wounds & burns",
     "Dermatology, wound healing, burns and diabetic foot.",
     [r"\bskin\b|dermat|cutaneous", r"\bwounds?\b|ulcer", r"\bburns?\b(?! severity)|burn depth|burn wound", r"diabetic foot",
      r"erythema|psoriasis|eczema|\blesions?\b", r"melanin|bilirubin|jaundice"], 3),
    ("surgery", "med", "Surgical guidance & endoscopy",
     "Seeing tissue type and perfusion during surgery and endoscopy.",
     [r"surg(?:ery|ical)|intra-?operative|intraoperative", r"endoscop|laparoscop|colonoscop|gastroscop|bronchoscop", r"\bex vivo\b",
      r"tissue (?:classification|discrimination|differentiation|characteri[sz]ation)", r"nerve|parathyroid|ureter|bile duct", r"anastomos"], 3),
    ("eye", "med", "Ophthalmology & retina",
     "Retinal imaging, fundus cameras and eye disease.",
     [r"retina|retinal|fundus", r"ophthalm|\beyes?\b(?!-safe)", r"macula|glaucoma|diabetic retinopathy|choroid|cornea|cataract"], 3),
    ("oxygenation", "med", "Blood oxygen & perfusion",
     "Oxygen saturation, hemoglobin and blood flow measured with light.",
     [r"oxygen(?:ation| saturation)|oximetr|\bsto2\b|\bspo2\b|\bso2\b", r"h(?:a)?emoglobin|oxyh(?:a)?emoglobin|deoxyh(?:a)?emoglobin",
      r"perfusion|blood (?:flow|volume)|microcirculat|ischemi|ischaemi", r"vascular|blood vessel"], 3),
    ("medical-other", "med", "Other medical & dental",
     "Dental imaging, optoacoustic tomography, vein imaging and other clinical uses.",
     [r"\bdental\b|\bteeth\b|\btooth\b|caries|\benamel\b|\boral\b", r"optoacoustic|photoacoustic|\bmsot\b", r"\bclinical\b|patients?\b|diagnos",
      r"\bmri\b|magnetic resonance", r"medical imaging", r"\bveins?\b|venous"], 3),
    ("microscopy", "med", "Microscopy & cell imaging",
     "Spectral and fluorescence microscopy of cells, tissues and microorganisms.",
     [r"microscop", r"\bcells?\b|cellular|cytolog", r"fluorescen", r"bacteri(?:a|al)\b|microorganism|microb", r"blood smear|\bmalaria\b|parasite",
      r"multiplex(?:ed)? (?:imaging|immuno)", r"\braman\b"], 4),
    # ---------------- Security, heritage & industry
    ("heritage", "sec", "Art, cultural heritage & archaeology",
     "Pigments, paintings, manuscripts, palimpsests and archaeological sites.",
     [r"cultural heritage|heritage", r"paintings?|\bartworks?\b|works? of art|\bart (?:history|conservation|objects?|works?|collections?)|\bfine art|fresco|mural", r"pigments?", r"manuscripts?|palimpsest|parchment|papyr",
      r"archaeolog", r"museum|conservation science|art conservation|conservators?\b", r"historical documents?|ancient"], 3),
    ("forensics", "sec", "Forensics, documents & counterfeits",
     "Bloodstains, inks, forged documents, banknotes and crime scenes.",
     [r"forensic", r"blood ?stains?|bloodstain", r"\binks?\b", r"document (?:examination|forgery|analysis)|questioned document|forger",
      r"banknote|counterfeit|currency", r"crime scene|latent (?:finger)?prints?|fingermarks?|fingerprints? (?:detection|development|on)", r"gunshot residue|explosive"], 2),
    ("defense", "sec", "Camouflage, target & anomaly detection",
     "Finding hidden or camouflaged objects, targets and anomalies.",
     [r"camouflag", r"target detection", r"anomaly detection", r"military|defen[cs]e|surveillance|reconnaissance", r"concealed|hidden object",
      r"mine detection|landmine|\buxo\b|unexploded", r"small target", r"decoy"], 2),
    ("recycling", "sec", "Recycling & waste sorting",
     "Sorting plastics, textiles, construction waste and e-waste.",
     [r"recycl", r"\bwaste\b", r"plastics? (?:sorting|identification|classification)|polymer (?:sorting|identification)|\bpet\b.{0,20}\bhdpe\b|polypropylene|polyethylene",
      r"sorting", r"black plastics?", r"construction and demolition|e-waste|electronic waste", r"textile waste"], 3),
    ("industrial", "sec", "Industrial inspection & manufacturing",
     "Quality control in manufacturing: textiles, wood, coatings, semiconductors, batteries.",
     [r"industrial|manufactur|production line|in-line|inline inspection", r"quality (?:control|inspection)|defect detection|\bdefects?\b",
      r"textiles?|fabrics?|\bcotton fibers?\b", r"\bwood\b|timber|lumber", r"coatings?|\bpaint\b", r"semiconductor|wafer|solar (?:cell|panel)|photovoltaic",
      r"batter(?:y|ies)", r"\bpaper (?:industry|mill|products?|sheets?|quality)|pulp and paper", r"tobacco", r"conveyor|non-destructive testing|\bndt\b"], 3),
    ("pharma", "sec", "Pharmaceutical & chemical imaging",
     "Tablets, counterfeit drugs, blend uniformity and chemical maps.",
     [r"pharmaceutic|\bdrugs?\b|tablets?|capsules?", r"active pharmaceutical ingredient|\bapi\b content|blend uniformity",
      r"chemical imaging|chemometric", r"herbal medicine|traditional chinese medicine|medicinal (?:plant|herb)", r"counterfeit (?:drug|medicine)"], 3),
    ("biometrics", "sec", "Biometrics & face anti-spoofing",
     "Face, iris, palm and vein recognition and spoof (fake face) detection.",
     [r"biometric", r"face (?:recognition|anti-?spoofing|detection|presentation)|facial", r"anti-?spoofing|spoof|presentation attack|liveness",
      r"\biris\b", r"palm ?print|palm ?vein|finger ?vein|vein recognition", r"skin detection"], 2),
    ("driving", "sec", "Autonomous driving & robotics",
     "RGB-thermal and RGB-NIR perception for cars, robots and night vision.",
     [r"pedestrian", r"autonomous (?:driving|vehicles?)|self-driving|driver assistance|\badas\b|road scenes?", r"\brobots?\b|robotic", r"rgb-?t\b|rgbt|rgb-thermal|visible-thermal|visible and thermal|infrared and visible",
      r"multispectral (?:pedestrian|object) detection|object detection in (?:low-light|night)", r"low-light|adverse weather|all-weather|all-day"], 3),
    ("space", "earth", "Planetary & space science",
     "Mars, Moon, asteroids and other planetary surfaces.",
     [r"\bmars\b|martian", r"\bmoon\b|lunar", r"asteroid|comet", r"planetar", r"\bcrism\b|\bm3\b|chang'?e|rover|mastcam", r"venus|jupiter|europa|titan\b"], 3),
    # ---------------- Technology & methods
    ("snapshot-hw", "tech", "Snapshot cameras & filter arrays",
     "Snapshot spectral cameras, multispectral filter arrays (MSFA), demosaicing, Fabry-Perot and tunable filters.",
     [r"snapshot", r"filter arrays?|\bmsfa\b|spectral filter array|mosaic (?:sensor|filter|pattern)", r"demosaic",
      r"fabry-?p[eé]rot", r"tunable filter|liquid crystal tunable|\blctf\b|acousto-?optic tunable|\baotf\b", r"metasurface|nanophotonic|plasmonic filters?",
      r"on-chip spectral|spectral sensor chip|image sensor", r"camera design|imager design|prototype camera", r"filter wheel"], 3),
    ("computational", "tech", "Computational & compressive spectral imaging",
     "Coded-aperture (CASSI), compressive sensing, diffractive and learned optics.",
     [r"compressive|compressed sensing", r"coded aperture|\bcassi\b", r"computational (?:spectral )?imaging|computational spectrometer",
      r"diffractive|diffraction grating|dispersive", r"deep unfolding|unrolled|end-to-end optics|learned optics", r"spectral reconstruction"], 3),
    ("rgb-to-spectral", "tech", "Spectral reconstruction from RGB",
     "Estimating spectra or hyperspectral cubes from ordinary RGB images.",
     [r"rgb[- ]to[- ](?:hyperspectral|spectral|multispectral)", r"spectral (?:super-?resolution|reconstruction) from (?:rgb|a single rgb)",
      r"(?:hyperspectral|spectral) (?:image )?reconstruction from rgb", r"spectral (?:recovery|super-?resolution|reconstruction)", r"from (?:an? |single )?rgb", r"\bntire\b", r"rgb[- ]based (?:spectral|hyperspectral)"], 3),
    ("calibration", "tech", "Calibration, radiometry & illumination",
     "Reflectance calibration, white references, illumination and radiometric correction.",
     [r"calibrat", r"radiometr", r"reflectance (?:conversion|correction|reconstruction|estimation)", r"white reference|reference panel|spectralon",
      r"illuminat", r"atmospheric correction", r"vignetting|flat[- ]field|dark current", r"bidirectional|\bbrdf\b", r"light source"], 3),
    ("band-selection", "tech", "Band selection & sensor design",
     "Choosing the few wavelengths that matter, to build cheaper multispectral sensors.",
     [r"band selection", r"(?:optimal|key|characteristic|feature|effective|important) (?:wavelengths?|bands)", r"wavelength selection",
      r"successive projections? algorithm|\bspa\b|\bcars\b|competitive adaptive reweighted", r"variable selection", r"filter selection|filter design"], 2),
    ("color", "tech", "Colour science & spectral colour reproduction",
     "Colour accuracy, spectral colour reproduction, metamerism and colour constancy.",
     [r"colou?r (?:reproduction|accuracy|constancy|science|management|calibration|correction|difference|appearance)", r"metamer",
      r"spectral colou?r", r"colorimetr|\bcielab\b|delta ?e|ΔE", r"\billuminant", r"colou?r checker|colorchecker"], 2),
    ("fusion", "tech", "Image fusion & pan-sharpening",
     "Combining spectral and high-resolution images (pan-sharpening, HSI-MSI fusion).",
     [r"pan-?sharpen", r"image fusion|data fusion|\bfusion\b", r"panchromatic", r"hsi-msi|hyperspectral and multispectral image fusion"], 3),
    ("unmixing", "tech", "Spectral unmixing",
     "Estimating materials (endmembers) and their fractions within each pixel.",
     [r"unmixing", r"endmember", r"abundance (?:estimation|maps?|fractions?)", r"mixed pixels?", r"sub-?pixel"], 3),
    ("dl-classification", "tech", "Classification & machine-learning methods",
     "New networks and algorithms for classifying spectral images, often tested on benchmark scenes (Indian Pines, Pavia, Salinas).",
     [r"indian pines|pavia|salinas|houston|botswana|kennedy space center|\bksc\b|whu-hi|longkou|hanchuan|honghu",
      r"(?:hyperspectral|multispectral|spectral) image classification", r"(?:spectral-spatial|spatial-spectral)", r"transformer|mamba|attention",
      r"convolutional neural|\bcnn\b|graph (?:convolution|neural)", r"few-shot|self-supervised|contrastive|semi-supervised|domain adaptation", r"support vector|\bsvm\b|random forest|machine learning|deep learning|neural networks?",
      r"classification (?:method|framework|algorithm|network|model|approach)|classifiers?\b"], 3),
    ("denoise-sr", "tech", "Denoising, super-resolution & compression",
     "Cleaning, sharpening and compressing spectral images.",
     [r"denois", r"super-?resolution", r"compression|lossless|lossy", r"inpainting|stripe noise|destriping|restoration", r"low-rank|tensor"], 3),
    ("lowcost", "tech", "Smartphone & low-cost spectral imaging",
     "Phone-based, DIY, open-source and low-cost spectral cameras.",
     [r"smartphone|mobile phone|cell ?phone", r"low-?cost|inexpensive|affordable|cost-effective (?:camera|sensor|system|device)", r"\bdiy\b|open-?source (?:hardware|camera)|3d-?printed",
      r"raspberry pi|arduino", r"consumer (?:camera|grade)|modified camera|webcam", r"light-emitting diodes?|\bleds\b|led-based|led (?:illumination|array|light|source)"], 3),
    ("datasets", "tech", "Datasets & benchmarks",
     "New public datasets and benchmarks for spectral imaging.",
     [r"\bdatasets?\b", r"\bbenchmark", r"publicly available|open-access data|we release|is released", r"database"], 4),
    # fallbacks (never matched by patterns; assigned when nothing else fits)
    ("general-rs", "earth", "Remote sensing (general)",
     "Satellite and airborne spectral imaging papers that do not fit a specific application above.", [], 99),
    ("general", "tech", "General spectral imaging",
     "Everything else: reviews, theory and papers without a clear application.", [], 99),
]

AREA_INDEX = {a[0]: i for i, a in enumerate(AREAS)}
AREA_GROUP = {a[0]: a[1] for a in AREAS}
MED_NEEDS_CTX = {"skin-wounds", "eye", "oxygenation", "surgery", "medical-other"}
MED_CTX = re.compile(r"patient|clinical|human|dermat|medic|surg|tissue|in vivo|hospital|diagnos|mice|mouse|rats?|porcine|pigs?|"
                     r"volunteer|blood|retina|tumou?r|cancer|wound|burn|ulcer|optoacoustic|photoacoustic|dental|teeth|healthcare")
PLANT_CTX = re.compile(r"plant|leaf|leaves|crop|fruit|tree|seed|grain|cultivar|field|wheat|rice|maize|potato|tomato|citrus|vine|"
                       r"orchard|agricultur|weed|canopy|vegetation|soybean|cotton|barley|forest")
_COMPILED = [(slug, [re.compile(p) for p in pats], mn) for slug, _, _, _, pats, mn in AREAS]

SPECTRAL_RE = re.compile(
    r"multi-?spectral|hyper-?spectral|spectral imag|imaging spectro|spectral camera|spectral cube|"
    r"spectral band|narrow-?band imag|\bmsi\b|\bhsi\b|vis-?nir imag|spectral image|ultraspectral|spectral reflectance imag")

# ---------------- platform
PLATFORM_RULES = [
    ("micro", r"microscop|histolog|cytolog|pathology slides?|whole slide"),
    ("phone", r"smartphone|mobile phone|\bcell ?phones?\b"),
    ("uav", r"\buavs?\b|\bdrones?\b|unmanned aerial|\buas\b|\brpas\b|quadcopter"),
    ("air", r"airborne|\baviris\b|\bhymap\b|\bcasi\b|aircraft|aerial survey"),
    ("sat", r"satellite|sentinel-?2|sentinel-?3|landsat|worldview|planetscope|\bmodis\b|hyperion|\bprisma\b|enmap|gaofen|\bgf-?[1-7]\b|"
            r"\bspot-?[4-7]\b|quickbird|ikonos|\bemit\b|\bdesis\b|spaceborne|\baster\b|zy-?1|orbita|\bviirs\b"),
    ("close", r"laborator|benchtop|bench-top|handheld|hand-held|conveyor|close-?range|ex vivo|in vivo|in-line|portable|"
              r"line-scan camera|(?:fruit|meat|tissue|seed|grain|leaf|soil|food|oil|tablet|milk|honey|fish|wood|plastic) samples|specimens?|"
              r"indoor|greenhouse|growth chamber|petri|sample tray|close-up|proximal"),
]
PLATFORM_RE = [(k, re.compile(p)) for k, p in PLATFORM_RULES]
CLOSE_AREAS = {"fruit-veg", "meat-fish", "grain-seeds", "food-fraud", "cancer-pathology", "skin-wounds", "surgery", "eye",
               "oxygenation", "medical-other", "microscopy", "heritage", "forensics", "recycling", "industrial", "pharma", "biometrics"}

# ---------------- spectral kind
KIND_MS = re.compile(r"multi-?spectral")
KIND_HS = re.compile(r"hyper-?spectral|imaging spectro|ultraspectral")
KIND_RGBT = re.compile(r"rgb-?t\b|rgbt|rgb-thermal|visible-thermal|thermal infrared and visible|visible and (?:thermal|infrared) images|"
                       r"infrared and visible|color-thermal|kaist multispectral|llvip|flir dataset")

# ---------------- spectral regions from words
REGION_WORDS = [
    ("uv", r"ultraviolet|\buv\b|\buva\b|\buvb\b"),
    ("vis", r"\bvisible\b|\bvis\b|\bvnir\b|vis-?nir|\brgb\b"),
    ("nir", r"near-?infrared|\bnir\b|\bvnir\b|vis-?nir|red-?edge"),
    ("swir", r"short-?wave infrared|shortwave infrared|\bswir\b|short wave infrared"),
    ("thermal", r"thermal infrared|long-?wave infrared|\blwir\b|\bmwir\b|mid-?wave infrared|\btir\b|thermal camera|thermal imag"),
]
REGION_RE = [(k, re.compile(p)) for k, p in REGION_WORDS]

NM_RANGE = re.compile(r"(\d{3,4}(?:\.\d+)?)\s*(?:nm)?\s*(?:-|–|—|~|to|and)\s*(\d{3,5}(?:\.\d+)?)\s*nm")
NM_SINGLE = re.compile(r"(?<![\d.])(\d{3,4}(?:\.\d+)?)\s*nm\b")
UM_RANGE = re.compile(r"(\d{1,2}(?:\.\d+)?)\s*(?:-|–|—|~|to)\s*(\d{1,2}(?:\.\d+)?)\s*(?:µm|μm|um\b|microns?|micrometers?)")

# ---------------- instruments (cameras, spectrometers, missions)
INSTRUMENTS = [
    # (key, display, category, regex)
    ("micasense", "MicaSense RedEdge / Altum", "Drone multispectral", r"micasense|rededge-?(?:m|mx|p)\b|rededge (?:camera|sensor|multispectral)|\baltum\b"),
    ("sequoia", "Parrot Sequoia", "Drone multispectral", r"parrot sequoia|sequoia\+? (?:camera|sensor)|\bsequoia\b"),
    ("dji-ms", "DJI P4 Multispectral / Mavic 3M", "Drone multispectral", r"p4 multispectral|phantom 4 multispectral|p4m\b|mavic 3 ?m\b|mavic 3 multispectral"),
    ("tetracam", "Tetracam", "Drone multispectral", r"tetracam|mini-?mca|\bmcaw\b|adc micro"),
    ("sentera", "Sentera", "Drone multispectral", r"\bsentera\b"),
    ("slantrange", "SlantRange", "Drone multispectral", r"slantrange"),
    ("mapir", "MAPIR Survey", "Drone multispectral", r"\bmapir\b"),
    ("specim", "Specim (FX10 / FX17 / IQ / SWIR)", "Hyperspectral camera", r"specim|\bfx10e?\b|\bfx17e?\b|imspector"),
    ("headwall", "Headwall (Nano / Micro-Hyperspec)", "Hyperspectral camera", r"headwall|nano-?hyperspec|micro-?hyperspec"),
    ("resonon", "Resonon Pika", "Hyperspectral camera", r"resonon|\bpika (?:l|xc2?|ir|nir)\b"),
    ("hyspex", "HySpex (NEO)", "Hyperspectral camera", r"hyspex"),
    ("gaiafield", "Dualix GaiaField / GaiaSorter", "Hyperspectral camera", r"gaiafield|gaiasorter|gaiasky|dualix"),
    ("soc710", "Surface Optics SOC710", "Hyperspectral camera", r"soc-?710|surface optics"),
    ("bayspec", "BaySpec OCI", "Hyperspectral camera", r"bayspec|\boci-?(?:f|u|m)\b"),
    ("inno-spec", "inno-spec", "Hyperspectral camera", r"inno-?spec"),
    ("telops", "Telops Hyper-Cam", "Hyperspectral camera", r"telops|hyper-?cam"),
    ("senop", "Senop / Rikola (Fabry-Perot)", "Snapshot / tunable", r"senop|rikola"),
    ("cubert", "Cubert FireflEYE / ULTRIS", "Snapshot / tunable", r"cubert|firefleye|ultris"),
    ("ximea", "XIMEA xiSpec (imec mosaic)", "Snapshot / tunable", r"ximea|xispec"),
    ("imec", "imec snapshot / SnapScan", "Snapshot / tunable", r"\bimec\b|snapscan"),
    ("silios", "Silios CMS", "Snapshot / tunable", r"silios|\bcms-?[cv]\b"),
    ("spectral-devices", "Spectral Devices MSC", "Snapshot / tunable", r"spectral devices inc|\bmsc2-"),
    ("living-optics", "Living Optics", "Snapshot / tunable", r"living optics"),
    ("photonfocus", "Photonfocus (imec)", "Snapshot / tunable", r"photonfocus"),
    ("hinalea", "HinaLea", "Snapshot / tunable", r"hinalea"),
    ("pixelteq", "PixelTeq / SpectroCam", "Snapshot / tunable", r"pixelteq|spectrocam"),
    ("videometer", "VideometerLab", "Lab multispectral", r"videometer"),
    ("unispectral", "Unispectral", "Snapshot / tunable", r"unispectral"),
    ("spectricity", "Spectricity", "Snapshot / tunable", r"spectricity"),
    ("lctf", "Liquid-crystal tunable filter (LCTF)", "Snapshot / tunable", r"liquid crystal tunable filter|\blctf\b|varispec"),
    ("asd", "ASD FieldSpec (spectroradiometer)", "Spectrometer", r"fieldspec|\basd\b (?:spectro|field)|analytical spectral devices"),
    ("ocean", "Ocean Insight / Ocean Optics", "Spectrometer", r"ocean optics|ocean insight|usb ?2000|usb ?4000|\bflame-?s\b|\bqe ?pro\b"),
    ("svc", "Spectra Vista (SVC)", "Spectrometer", r"spectra vista|\bsvc hr"),
    ("sentinel2", "Sentinel-2", "Satellite", r"sentinel-?2"),
    ("landsat", "Landsat", "Satellite", r"landsat"),
    ("planet", "PlanetScope", "Satellite", r"planetscope|planet labs|superdove"),
    ("worldview", "WorldView", "Satellite", r"worldview-?[1-4]?"),
    ("prisma", "PRISMA", "Satellite", r"\bprisma\b (?:hyperspectral|satellite|imagery|data|mission)|prisma satellite"),
    ("enmap", "EnMAP", "Satellite", r"enmap"),
    ("emit", "EMIT", "Satellite", r"\bemit\b (?:imaging|mission|data|spectrometer)|earth surface mineral dust"),
    ("hyperion", "EO-1 Hyperion", "Satellite", r"hyperion"),
    ("gaofen5", "Gaofen-5 / ZY-1", "Satellite", r"gaofen-?5|\bgf-?5\b|zy-?1 ?02d|zy1-?02d"),
    ("aviris", "AVIRIS (airborne)", "Airborne", r"aviris"),
]
INSTRUMENT_RE = [(k, re.compile(p)) for k, _, _, p in INSTRUMENTS]

# ---------------- RGB comparison sentence
RGB_RE = re.compile(r"\brgb\b|colou?r (?:images?|cameras?|imaging)|conventional (?:camera|imaging|digital)|digital camera|trichromatic|three-channel|"
                    r"consumer camera|standard camera|visible camera")
CMP_RE = re.compile(r"outperform|higher|better|improv|superior|compared|comparison|versus|\bvs\.?\b|than|exceed|increase|advantage|"
                    r"while|whereas|only|lower|failed|cannot|could not|unable")
NUM_RE = re.compile(r"\d+(?:\.\d+)?\s*%|\b0\.\d{2,}\b|\br2\b|\br²|accuracy|auc|f1")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")


def _norm(s):
    return (s or "").lower()


def classify(title, abstract, keywords=()):
    """Return dict with areas, platform, kind, nm ranges, regions, instruments, evidence sentence."""
    t = _norm(title)
    a = _norm(abstract)
    k = _norm(" ; ".join(keywords))
    body = a + " " + k
    full = t + " " + body

    areas = []
    for slug, pats, mn in _COMPILED:
        s = 0
        for p in pats:
            if p.search(t):
                s += 3
            elif p.search(body):
                s += 1
        if s >= mn:
            areas.append((s, slug))
    areas.sort(reverse=True)
    area_slugs = [s for _, s in areas]

    # disambiguation: benchmark-only classification papers are methods, not land cover
    bench = re.search(r"indian pines|pavia|salinas|houston|botswana|whu-hi", full)
    if "dl-classification" in area_slugs and bench:
        area_slugs = [s for s in area_slugs if s not in ("landcover", "agri-crops", "forestry", "fruit-veg", "geology", "water")]
    # the methods area keeps method papers only: drop it when the paper is about an application
    app_areas = [s for s in area_slugs if AREA_GROUP[s] != "tech" and s != "uav"]
    if "dl-classification" in area_slugs and app_areas and not bench:
        area_slugs.remove("dl-classification")
    if not MED_CTX.search(full):
        area_slugs = [s for s in area_slugs if s not in MED_NEEDS_CTX]
    if not PLANT_CTX.search(full):
        area_slugs = [s for s in area_slugs if s not in ("plant-disease", "weeds", "phenotyping")]
    # RGB-thermal pedestrian work is "multispectral" in name only
    kind = []
    if KIND_MS.search(full):
        kind.append("ms")
    if KIND_HS.search(full):
        kind.append("hs")
    if KIND_RGBT.search(full):
        kind.append("rgbt")

    platforms = [k_ for k_, r in PLATFORM_RE if r.search(full)]
    if not platforms and set(area_slugs) & CLOSE_AREAS:
        platforms = ["close"]
    if not area_slugs:
        area_slugs = ["general-rs"] if set(platforms) & {"sat", "air"} or re.search(r"remote sensing|earth observation", full) else ["general"]

    nm = []
    for m in NM_RANGE.finditer(full):
        lo, hi = float(m.group(1)), float(m.group(2))
        if 200 <= lo < hi <= 16000 and hi - lo >= 5:
            nm.append([round(lo), round(hi)])
    for m in UM_RANGE.finditer(full):
        lo, hi = float(m.group(1)) * 1000, float(m.group(2)) * 1000
        if 200 <= lo < hi <= 16000:
            nm.append([round(lo), round(hi)])
    covered = [(lo, hi) for lo, hi in nm]
    for m in NM_SINGLE.finditer(full):
        v = round(float(m.group(1)))
        if 200 <= v <= 16000 and not any(lo <= v <= hi for lo, hi in covered):
            nm.append([v, v])
    seen = set()
    nm_u = []
    for r in nm:
        if tuple(r) not in seen:
            seen.add(tuple(r))
            nm_u.append(r)
    nm_u = nm_u[:10]

    regions = set(k_ for k_, r in REGION_RE if r.search(full))
    for lo, hi in nm_u:
        if lo < 400:
            regions.add("uv")
        if lo < 700 and hi >= 400:
            regions.add("vis")
        if lo < 1000 and hi >= 700:
            regions.add("nir")
        if lo < 2600 and hi >= 1000:
            regions.add("swir")
        if hi >= 3000:
            regions.add("thermal")

    inst = [k_ for k_, r in INSTRUMENT_RE if r.search(full)]

    ev = None
    if abstract and RGB_RE.search(a):
        best = (0, None)
        for sent in SENT_SPLIT.split(abstract):
            sl = sent.lower()
            if not RGB_RE.search(sl):
                continue
            sc = 1
            if CMP_RE.search(sl):
                sc += 2
            if NUM_RE.search(sl):
                sc += 2
            if SPECTRAL_RE.search(sl) or "spectral" in sl or "band" in sl:
                sc += 1
            if sc > best[0]:
                best = (sc, sent.strip())
        if best[0] >= 4:
            ev = best[1][:420]
    # white reference: "f" reference-free, "i" light handled automatically, "u" uses one (see reference.py)
    rf, _, rfs = reference.ref_status(title, abstract, kind)
    return {"A": area_slugs[:6], "pl": platforms, "k": kind, "nm": nm_u, "sr": sorted(regions), "cam": inst, "ev": ev,
            "rf": rf, "rfs": rfs[:400] if rfs else None}


def is_spectral(title, abstract, keywords=(), kw_scores=()):
    """Precision gate for harvested records."""
    full = _norm(title) + " " + _norm(abstract) + " " + _norm(" ".join(keywords))
    if SPECTRAL_RE.search(_norm(title)) or SPECTRAL_RE.search(_norm(abstract)):
        return True
    # keyword-only matches: accept when OpenAlex is confident and there is no abstract to check
    for name, score in kw_scores:
        if ("multispectral" in name or "hyperspectral" in name or name == "spectral imaging") and score >= 0.5 and not abstract:
            return True
    return False
