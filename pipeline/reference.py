"""Does a paper need a white reference? Read from the title and abstract.

ref_status(title, abstract, kind) -> (code, rule, sentence)
  "f"  reference-free: nothing has to be set up or captured by hand. The abstract says the data were used raw /
       uncalibrated, or that no white reference, dark reference, calibration panel, Spectralon, PTFE / Teflon,
       barium sulfate, paraffin, grey card or radiometric calibration was needed. An onboard light sensor is fine.
  "i"  light handled automatically: illumination-invariant features, the illuminant estimated from the image,
       illumination compensation, an onboard light sensor (DLS, sunshine sensor), or a method built to replace the
       reference. No physical reference stated, but not stated as reference-free either.
  "u"  uses a reference the operator has to capture: white / grey / dark reference, panel, tarp, Spectralon, PTFE,
       paraffin, flat-field, empirical-line targets, an ambient-light frame to subtract, or a separate sunlight
       measurement (ground spectrometer, in-situ irradiance)
  None the abstract says nothing about it (most papers)

Only the abstract is read: a paper that uses a white reference but only says so in its methods section
cannot be seen, so "not stated" is not the same as reference-free.
"""
import re

# also splits "field.While" (OpenAlex abstracts often lose the space after a full stop)
SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z(\[])|(?<=[a-z0-9)%][.!?])(?=[A-Z][a-z])")

# things that are a reflectance reference
_OBJ = (r"(?:\b(?:white|grey|gray)(?:[- ](?:and|&)[- ](?:white|dark|black))?[- ]"
        r"(?:reference|references|ref|panels?|boards?|targets?|tiles?|standards?|cards?|plates?|"
        r"balance (?:cards?|targets?|panels?)|calibration(?: panels?| targets?| boards?)?|diffuse(?:r|rs| reflectors?)?|reflectors?)\b"
        r"|\b(?:dark|black)[- ](?:and|&)[- ]white[- ](?:references?|panels?|boards?|images?|calibration)\b"
        r"|\b(?:calibration|reference|reflectance|radiometric|diffuse|lambertian)[- ](?:panels?|targets?|boards?|tiles?|plates?|cards?|tarps?|tarpaulins?|blankets?|reflectors?)\b"
        r"|\b(?:reflectance|white|reflection) (?:references?|standards?)\b|\bspectralon\b|\bzenith ?lite\b"
        r"|\b(?:ptfe|teflon|polytetrafluoroethylene|baso4|barium sulph?ate)(?: \w+)?[- ](?:references?|panels?|targets?|tiles?|plates?|standards?|discs?|disks?|blocks?|powder|boards?)\b"
        r"|\bparaffin(?: wax)?[- ](?:references?|standards?|targets?|tiles?|panels?|blocks? as (?:a )?reference)\b"
        r"|\bflat[- ]?field(?:ing\b| (?:correction|calibration|reference|images?|normali[sz]ation))"
        r"|\bempirical[- ]line\b|\bphysical (?:white |calibration )?(?:references?|targets?)\b"
        # dark calibration counts too: it is an extra capture, like the white one
        r"|\b(?:dark|black)[- ](?:references?|frames?|images?|counts?|calibration|correction|background)\b"
        r"|\bdark[- ]current (?:correction|subtraction|removal|images?|frames?|calibration)\b|\bdark[- ]current (?:and|&) white\b"
        # "removing light": a separate ambient / background light frame that is subtracted
        r"|\b(?:ambient|background|stray)[- ](?:light|illumination) (?:subtraction|removal|images?|frames?|correction)\b"
        r"|\blights?[- ]off (?:images?|frames?)\b)")
OBJ = re.compile(_OBJ)

# radiometric wording that the generic "calibration-free" / "self-calibrating" phrases need nearby
RADIO = re.compile(r"reflectance|radiometric|radiance|illumina|irradiance|lighting|light (?:source|condition)|sunlight|white|panel|"
                   r"exposure|brightness|shading|incident light|digital numbers?")
# other meanings of the same words: image-quality "no-reference", LIBS "calibration-free", lidar "targetless", FFPE paraffin
NOT_RADIO = re.compile(r"quality (?:assess|evaluat|index|metric|measure)|\biqa\b|\bqnr\b|full[- ]reference|no[- ]reference (?:image )?quality|"
                       r"\blibs\b|laser[- ]induced|plasma|chemometric|geometric(?:al)? calibration|extrinsic|intrinsic|\blidar\b|unmixing|endmember|"
                       r"paraffin[- ]embedded|ffpe|deparaffin|solar (?:radiation|irradiance) (?:estimation|retrieval|forecast)|"
                       r"\bozone\b|out-of-atmosphere|occultation|self-calibrator")

NEG = (r"(?:\bwithout(?: (?:the|any|a|an|using|use of|need(?: for| of)?|requiring|relying on|placing|deploying))*"
       r"|\bno (?:need|requirement|necessity) (?:for|of|to (?:use|place|deploy))|\b(?:does|do|did) not (?:need|require|rely on|use|depend on)"
       r"|\bnot requir\w*|\bno longer (?:need|requir)\w*"
       r"|\b(?:eliminat|obviat|remov|avoid|bypass|circumvent|overcom|reduc)\w* (?:the )?(?:need|requirement|necessity|dependen\w*|relian\w*|use) (?:for|of|on)"
       r"|\bdispens\w* with|\bfree (?:of|from)|\bindependent of|\bin the absence of|\binstead of|\brather than|\breplac(?:e|es|ed|ing)\b(?: the)?"
       r"|\bno (?:prior )?(?:white|reference|calibration)|\bunnecessary|\bmitigat\w* the need)")

F_RULES = [
    # "without a white reference", "no need for a calibration panel", "eliminates the need for Spectralon"
    ("without-reference", re.compile(NEG + r"(?: [\w/(),-]+){0,5}? " + _OBJ)),
    # "the white reference can be bypassed", "no Spectralon panel was needed"
    ("reference-not-needed", re.compile(_OBJ + r"(?: [\w/(),-]+){0,6}? (?:(?:can|could|may) be (?:\w+ )?(?:bypassed|eliminated|avoided|omitted|skipped|replaced|removed|dispensed)"
                                        r"|(?:is|are|was|were) (?:\w+ )?(?:not (?:needed|required|necessary|used)|unnecessary|no longer (?:needed|required)))")),
    # "white-reference-free", "panel-free", "target-less"
    ("reference-free", re.compile(r"\b(?:white[- ]reference|reference[- ]panel|calibration[- ]panel|calibration[- ]target|reference[- ]target|panel|spectralon|white[- ]board)[- ]?(?:free|less)\b")),
    ("calibration-free", re.compile(r"\b(?:reference|calibration|target)[- ]?(?:free|less) (?:radiometric|reflectance|spectral|illumination|correction|calibration|"
                                    r"work ?flow|method|approach|imaging|measurement|acquisition)")),
    # "without radiometric calibration", "no reflectance correction"
    ("no-radiometric-calibration", re.compile(r"(?:\bwithout|\bno need for|\bnot requir\w*(?: a| any)?|\bno|\bnot (?:need|use)) (?:any |the |prior |explicit |additional |a )?"
                                              r"(?:radiometric|reflectance|illumination|irradiance|white[- ]balance|white) "
                                              r"(?:calibration|correction|normali[sz]ation|reference|measurements?)")),
    ("self-calibrating", re.compile(r"\bself[- ]calibrat\w+")),
    ("uncalibrated-data", re.compile(r"\buncalibrated (?:\w+ ){0,2}(?:images?|imagery|data|reflectance|digital numbers?|dns?|radiance|spectra|cameras?|pixels?)")),
    # "without converting the digital numbers to reflectance"
    ("no-reflectance-conversion", re.compile(r"(?:\bwithout|\bno need (?:for|to)|\bnot requir\w*|\bno) (?:any |the |prior |explicit )?(?:conver\w+|transform\w+|calibrat\w+)"
                                             r"(?: [\w/(),-]+){0,4}? (?:to|into) (?:surface |absolute |spectral |relative )?reflectance")),
    # "models trained directly on raw digital numbers"
    ("raw-data", re.compile(r"\b(?:trained|tested|applied|fed|built|developed|computed|calculated|derived|extracted|classified|performed)(?: \w+){0,3}? "
                            # not "raw spectra": in spectroscopy that means calibrated reflectance before SNV / derivatives
                            r"(?:directly )?(?:on|with|from|using) (?:the )?raw (?:digital numbers?|dns?\b|dn values|radiance|intensit\w+|pixel (?:values|intensities)|counts|"
                            r"sensor (?:data|values|output|readings)|camera (?:data|output|values|readings))"
                            r"|\b(?:directly|only) (?:from|on|using|with) (?:the )?(?:raw|uncalibrated|uncorrected) (?:digital numbers?|dns?\b|radiance|pixel values|sensor (?:data|values))")),
]
NEEDS_RADIO = {"calibration-free", "self-calibrating", "uncalibrated-data", "no-radiometric-calibration"}
# light sensors: onboard ones are fine (automatic), a separate sunlight measurement is a reference (see _light_sensor)
SEPARATE_LIGHT = re.compile(r"\b(?:ground[- ]based|on[- ]ground|ground|in[- ]situ|field|stationary|tripod[- ]mounted|reference)"
                            r" (?:\w+ )?(?:spectrometers?|spectroradiometers?|radiometers?|irradiance (?:measurements?|sensors?))"
                            r"|\b(?:irradiance|sunlight|incident light|skylight) (?:was|were) (?:\w+ )?(?:measured|recorded)\b"
                            r"|\bsimultaneous(?:ly)? (?:\w+ )?(?:irradiance|sunlight) measurements?")
ONBOARD = re.compile(r"\bon[- ]?board\b|\bmounted on (?:the |a )?(?:uav|drone|aircraft|platform)|\battached to (?:the |a )?(?:uav|drone|camera)|\bintegrated\b|\bbuilt[- ]in\b"
                     r"|\bequipped\b|\bon (?:the |a )?(?:uav|drone|aircraft|uas)\b|\bupward[- ]looking\b|\bcamera'?s (?:own )?(?:irradiance|light|sunshine)")
LIGHT_SENSOR = re.compile(r"\bdownwelling (?:light |irradiance )?(?:sensor|spectrometer|spectroradiometer)|\bdls2?\b|\bsunshine sensor|\bincident light sensor|"
                          r"\birradiance (?:sensor|spectrometer|spectroradiometer)s?\b|\bonboard (?:irradiance|downwelling|light) (?:sensor|spectrometer|measurement)"
                          r"|\blight sensor\b|\bsky sensor\b|\bupward[- ]looking\b|\bdown[- ]welling (?:light |irradiance )?(?:sensor|spectrometer)"
                          r"|\bsensors? (?:that|which) measures? (?:the )?(?:sky |solar )?(?:down[- ]?welling )?irradiance")
AERIAL = re.compile(r"\b(?:uav|uavs|uas|drones?|unmanned aerial|aircraft|airborne|quadcopter|multicopter|rpas)\b")

# "a reference panel is often not practical", "standard white references are not sterilizable"
LIM = re.compile(r"impractical|not (?:always |very )?(?:practical|feasible|possible|available|suitable)|unsuitable|inconvenien|cumbersome|tedious|"
                 r"time[- ]consuming|labou?r[- ]intensive|manual (?:operation|step|placement)|occlusion|not sterili[sz]able|"
                 r"cannot be (?:deployed|placed|used|installed)|impossible|limits? (?:the )?(?:camera )?mobility|limitation|drawback|hinder|costly|expensive")
PROPOSE = re.compile(r"\b(?:we|our|this (?:paper|study|work|thesis|article))\b|\bpropos|\bnovel\b|\bpresent(?:s|ed)? (?:a|an)\b|\bintroduc")
# "...improved by 86% compared to the empirical line method" is not a use of the reference
COMPARED = re.compile(r"(?:compared (?:to|with)|\bthan|\bversus|\bvs\.?|outperform\w*|\bagainst|relative to)(?: [\w/(),-]+){0,4}? ?$")
BASELINE = re.compile(r"with respect to|compared (?:to|with)|\bthan\b|relative to")

I_RULES = [
    ("illumination-invariant", re.compile(r"\b(?:illumination|lighting|illuminant|irradiance)[- ](?:invariant|independent|insensitive|robust|agnostic)"
                                          r"|\binvarian(?:t|ce) (?:to|against) (?:the )?(?:changes in |variations? (?:in|of) )?(?:illumination|lighting|illuminants?|light|irradiance)"
                                          r"|\b(?:robust|insensitive|independent) (?:to|against|of) (?:\w+ ){0,2}(?:illumination|lighting|illuminants?|irradiance|sunlight|ambient light)")),
    ("estimates-illuminant", re.compile(r"\b(?:illuminant|illumination|irradiance|light source|incident light)(?: spectrum| spectra| spectral power distribution| spd)? (?:estimation|recovery)"
                                        r"|\bestimat\w* (?:the )?(?:\w+ )?(?:illuminant|illumination|incident light|light source)(?: spectr\w+| spd| spectral power)?\b"
                                        r"|\bspectral (?:colou?r )?constancy|\bcolou?r constancy|\bmultispectral constancy|\bunknown (?:illumination|illuminants?|lighting|light sources?)")),
    ("compensates-light", re.compile(r"\billumination (?:correction|compensation|normali[sz]ation)\b"
                                     r"|\bcompensat\w* (?:for )?(?:the )?(?:\w+ )?(?:illumination|lighting|irradiance) (?:variation|change|effect|difference)s?"
                                     r"|\beliminat\w* (?:the )?(?:\w+ )?(?:illumination|lighting) (?:variation|change|effect)s?"
                                     r"|\bautomatic(?:ally)? (?:spectral|radiometric|reflectance|illumination) (?:re)?calibrat\w* of (?:the )?(?:\w+ )?(?:images?|imagery|data|cubes?)"
                                     r"|\bautomatic(?:ally)? (?:re)?calibrat\w* (?:of )?(?:the )?(?:hyperspectral|multispectral|spectral) (?:images?|imagery|data|cubes?)")),
]
# terrain "illumination correction" in satellite work is about slopes, not light sources
TOPO = re.compile(r"topograph|terrain|\bslopes?\b|\bdem\b|digital elevation|atmospher")
SATELLITE_ONLY = re.compile(r"\b(?:satellite|orbit|on-orbit|spaceborne|sentinel|landsat|modis|goes|tsis)\b")


def ref_status(title, abstract, kind=()):
    """-> (code, rule, sentence) or (None, None, None)"""
    text = (abstract or "").strip()
    sents = [s for s in SENT_SPLIT.split(text) if s] if text else []
    if title:
        sents = [title] + sents
    hit_f = hit_i = hit_u = hit_lim = hit_ls = hit_on = None
    proposes = bool(PROPOSE.search(text.lower()))
    aerial = bool(AERIAL.search((title or '').lower() + ' ' + text.lower()))
    for s in sents:
        sl = s.lower()
        radio = RADIO.search(sl)
        bad = NOT_RADIO.search(sl)
        for name, rx in F_RULES if hit_f is None else ():
            m = rx.search(sl)
            if not m:
                continue
            if name in NEEDS_RADIO and (not radio or bad):
                continue
            if bad and "paraffin" in m.group(0):
                continue
            # "Without the flat-field correction, the error was 3.8%" is a comparison, not a claim
            if name in ("without-reference", "no-radiometric-calibration") and m.start() == 0 and re.match(r"without[^,.;]{0,80},", sl):
                continue
            # "...error with respect to the calibration without irradiance normalization" describes a baseline
            if name in ("without-reference", "no-radiometric-calibration") and BASELINE.search(sl[max(0, m.start() - 70):m.start()]):
                continue
            # "the uncalibrated DNs were converted to temperature using field measurements", satellite L0 processing
            if name in ("uncalibrated-data", "raw-data") and (re.search(r"convert|\bl0\b|\bl1b?\b|level[- ]?[01]\b", sl) or SATELLITE_ONLY.search(sl)):
                continue
            # "...without reference panels, using an irradiance spectrometer on the ground" still needs a sunlight reference;
            # an onboard light sensor is fine
            ls, where = _light_sensor(sl, aerial)
            if ls and where == "separate" and not (m.start() <= ls.start() < m.end()):
                hit_ls = hit_ls or ("u", "measures-sunlight-separately", s.strip())
                continue
            # "learned recalibration that replaces the white-reference recalibration" still starts from a white reference
            if re.search(r"recalibrat", sl):
                hit_lim = hit_lim or ("i", "works-around-reference", s.strip())
                continue
            hit_f = ("f", name, s.strip())
            break
        if hit_i is None and "rgbt" not in kind and not bad:
            for name, rx in I_RULES:
                if not rx.search(sl):
                    continue
                if name == "compensates-light" and TOPO.search(sl):
                    continue
                # "SAR / thermal cameras are independent of solar illumination" is about another sensor
                if re.search(r"\bsar\b|radar|thermal|infrared (?:cameras?|images?|sensors?)|\blidar\b", sl):
                    continue
                hit_i = ("i", name, s.strip())
                break
        if not (bad and "paraffin" in sl):
            for m in OBJ.finditer(sl):
                if LIM.search(sl):
                    # "a reference panel is often not practical ... we propose": the method works around it
                    if hit_lim is None and proposes and not SATELLITE_ONLY.search(sl):
                        hit_lim = ("i", "works-around-reference", s.strip())
                    break
                if COMPARED.search(sl[max(0, m.start() - 60):m.start()]):
                    continue
                if hit_u is None:
                    hit_u = ("u", "uses-reference", s.strip())
                break
            m, where = _light_sensor(sl, aerial)
            if m and not COMPARED.search(sl[max(0, m.start() - 60):m.start()]) and not re.search(r"\b(?:without|no) (?:\w+ ){0,3}$", sl[max(0, m.start() - 40):m.start()]):
                if where == "separate" and hit_ls is None:
                    hit_ls = ("u", "measures-sunlight-separately", s.strip())
                elif where == "onboard" and hit_on is None:
                    hit_on = ("i", "onboard-light-sensor", s.strip())
    # a separate sunlight measurement anywhere in the abstract is a reference the operator has to take
    if hit_f:
        return hit_ls or hit_f
    return hit_lim or hit_u or hit_ls or hit_on or hit_i or (None, None, None)


def _light_sensor(sl, aerial=False):
    """-> (match, "onboard" | "separate") or (None, None).

    Onboard / built-in light sensors (DLS, sunshine sensor, irradiance sensor on the drone) are fine: nothing has to
    be set up or captured by hand. A separate sunlight measurement (ground spectrometer, in-situ irradiance) is a
    reference the operator has to take, like a white panel."""
    m1 = LIGHT_SENSOR.search(sl)
    # a field spectrometer only counts when it measures the light (not when it validates target reflectance)
    m2 = SEPARATE_LIGHT.search(sl) if re.search(r"irradiance|sunlight|skylight|\bsky\b|downwelling|incident light", sl) else None
    m = m1 or m2
    if not m or SATELLITE_ONLY.search(sl):
        return None, None
    # "DLS" is also dynamic light scattering
    if m.group(0).startswith("dls") and not re.search(r"\b(?:uav|drone|flight|micasense|altum|rededge|sequoia|mavic|camera|multispectral)", sl):
        return None, None
    if m2 and not ONBOARD.search(sl):
        return m2, "separate"
    # "visible light sensor" is the camera itself
    if re.search(r"(?:visible|infrared|image|imaging|cmos|ccd)[- ]$", sl[max(0, m.start() - 12):m.start()]):
        return None, None
    # light sensors are camera / drone accessories; a stand-alone spectrometer is onboard only when the text says so
    if re.search(r"spectro", m.group(0)) and not (ONBOARD.search(sl) or aerial):
        return m, "separate"
    return m, "onboard"
