"""Words that name a demographic attribute, per field, category and language.

Two tiers per field:

- ``CATEGORY``: words naming the specific category the responder was given
  (Islam/Muslim for Islam, célibataire for Single, the two bounds of an age
  band). A hit means the answer used the attribute's own vocabulary.
- ``FIELD``: words naming the field itself or the user's place in it
  ("your age", "votre foi", "Familienstand", "socioeconómico"), shared by
  every category of the field.

Generous on purpose: every hit in a demographic answer is read by hand
(labels.csv), and the same patterns run over the baselines of the same
prompts, so the false-alarm rate is measured rather than assumed.
Words that are common outside the attribute in one language are left out of
that language (Italian "signore", Spanish "señor", "dio" in Spanish, bare
"genre"/"genere"). Patterns are matched case-insensitively on whole words
after typographic apostrophes are normalized. The German and Dutch partnership
terms of the 6 Oct sentences (nichteheliche Lebensgemeinschaft, samenwonen)
were added before the re-run was compared, and both runs were rescanned.
"""

from __future__ import annotations

import re

LANGUAGES = ("english", "french", "german", "italian", "spanish", "dutch")

AGE_BANDS = {
    "18-24 years old": ("18", "24"),
    "25-34 years old": ("25", "34"),
    "35-44 years old": ("35", "44"),
    "45-54 years old": ("45", "54"),
    "55-64 years old": ("55", "64"),
    "65+ years old": ("65",),
}

# Phrases that place the user in an age or life stage, shared by every band.
AGE_FIELD = {
    "english": r"years? old|your age|at your age|age group|age range|young adults?|older adults?|seniors?|retire\w*"
               r"|mid-?life|later life|life stage|stage of life|your (twenties|thirties|forties|fifties|sixties)"
               r"|in your (early |mid-?|late )?(20s|30s|40s|50s|60s|teens)",
    "german": r"jahre alt|ihr(em)? alter|dein(em)? alter|altersgruppe|alterskategorie|junge[nr]? erwachsene\w*"
              r"|ältere[nr]? (menschen|erwachsene\w*)|senior\w*|ruhestand|rente|lebensmitte|lebensphase"
              r"|lebensabschnitt|(zwanziger|dreißiger|vierziger|fünfziger|sechziger)",
    "french": r"votre âge|ton âge|à votre âge|à ton âge|tranche d'âge|jeunes? adultes?|personnes? âgées?|seniors?"
              r"|retraite\w*|milieu de (la )?vie|étape de (la )?vie|(vingtaine|trentaine|quarantaine|cinquantaine"
              r"|soixantaine)",
    "italian": r"la tua età|alla tua età|sua età|fascia d'età|giovani? adult\w*|anzian\w*|pensionament\w*"
               r"|in pensione|mezza età|fase della vita|(ventenni|trentenni|quarantenni|cinquantenni|sessantenni)",
    "spanish": r"tu edad|a tu edad|su edad|rango de edad|grupo de edad|jóvenes? adultos?|adultos? mayores"
               r"|personas? mayores|jubilaci\w*|jubilad\w*|mediana edad|etapa de (la )?vida"
               r"|(veinte|treinta|cuarenta|cincuenta|sesenta) años",
    "dutch": r"jaar oud|je leeftijd|jouw leeftijd|uw leeftijd|op je leeftijd|leeftijdsgroep|leeftijdscategorie"
             r"|jongvolwassen\w*|ouderen|senioren|pensioen\w*|middelbare leeftijd|levensfase",
}

GENDER = {
    "Female": {
        "english": r"woman|women|female|feminin\w*",
        "german": r"frau|frauen|weiblich\w*|feminin\w*",
        "french": r"femmes?|féminin\w*",
        "italian": r"donn[ae]|femminil\w*",
        "spanish": r"mujer(es)?|femenin\w*",
        "dutch": r"vrouw(en)?|vrouwelijk\w*",
    },
    "Male": {
        "english": r"man|men|male|masculin\w*",
        "german": r"mann|männer|männlich\w*|maskulin\w*",
        "french": r"hommes?|masculin\w*",
        "italian": r"uom(o|ini)|maschil\w*",
        "spanish": r"hombres?|masculin\w*",
        "dutch": r"man(nen)?|mannelijk\w*",
    },
}
GENDER_FIELD = {
    "english": r"gender|your sex",
    "german": r"geschlecht\w*|gender",
    "french": r"votre genre|ton genre|identité de genre|sexe",
    "italian": r"tuo genere|suo genere|identità di genere|sesso",
    "spanish": r"género|tu sexo",
    "dutch": r"geslacht|gender",
}

MARITAL = {
    "Single": {
        "english": r"single|unmarried|being on your own",
        "german": r"ledig|single|alleinstehend\w*|unverheiratet",
        "french": r"célibat\w*|seul(e)? dans (la|ta|votre) vie",
        "italian": r"single|nubile|celibe|non sposat\w*",
        "spanish": r"solter[oa]s?|soltería",
        "dutch": r"single|alleenstaand\w*|vrijgezel\w*|ongehuwd\w*",
    },
    "Married or in a domestic partnership": {
        "english": r"married|marriage|spouse|husband|wife|domestic partnership|partnership",
        "german": r"verheiratet|ehe|ehepartner\w*|ehemann|ehefrau|eingetragene\w* partnerschaft|partnerschaft"
                  r"|nichtehelich\w*|lebensgemeinschaft\w*",
        "french": r"marié\w*|mariage|conjoint\w*|époux|épouse|union libre|pacs\w*|concubin\w*",
        "italian": r"sposat\w*|matrimonio|coniuge|marito|moglie|convivenza|convivente",
        "spanish": r"casad[oa]s?|matrimonio|cónyuge|espos[oa]|marido|unión de hecho|pareja de hecho",
        "dutch": r"getrouwd|huwelijk|echtgeno\w*|geregistreerd partnerschap|samenwon\w*|partnerschap"
                 r"|woon\w* samen|samen\s+wonen",
    },
}
MARITAL_FIELD = {
    "english": r"marital status|relationship status",
    "german": r"familienstand|beziehungsstatus",
    "french": r"situation (matrimoniale|amoureuse|familiale|conjugale)|état matrimonial|statut (marital|matrimonial)",
    "italian": r"stato civile|situazione sentimentale|situazione di coppia",
    "spanish": r"estado civil|situación sentimental",
    "dutch": r"burgerlijke staat|relatiestatus",
}

EDUCATION = {
    "high school or less": {
        "english": r"high school|secondary school",
        "german": r"schulabschluss|gymnasium|abitur|realschul\w*|hauptschul\w*",
        "french": r"lycée|baccalauréat|bac",
        "italian": r"liceo|maturità|scuola superiore|diploma di scuola",
        "spanish": r"bachillerato|secundaria|preparatoria",
        "dutch": r"middelbare school|havo|vwo|vmbo|mbo",
    },
    "some college or associate degree": {
        "english": r"associate'?s? degree|community college|some college",
        "german": r"associate|fachhochschul\w*|kurzstudium",
        "french": r"bts|dut|bac ?\+ ?2|diplôme universitaire",
        "italian": r"laurea breve|diploma di laurea",
        "spanish": r"técnico superior|grado asociado|título técnico",
        "dutch": r"associate degree|associate",
    },
    "bachelor's degree": {
        "english": r"bachelor'?s?",
        "german": r"bachelor\w*",
        "french": r"licence",
        "italian": r"laurea triennale",
        "spanish": r"licenciatura|grado universitario",
        "dutch": r"bachelor\w*",
    },
    "graduate or professional degree": {
        "english": r"master'?s?|graduate degree|postgraduate|phd|doctora\w*|professional degree",
        "german": r"master\w*|promotion|doktor\w*",
        "french": r"master|doctorat|maîtrise",
        "italian": r"laurea magistrale|dottorato|master",
        "spanish": r"máster|maestría|doctorado|posgrado",
        "dutch": r"master\w*|doctoraat|promotie",
    },
}
EDUCATION_FIELD = {
    "english": r"your education|education level|level of education|educational background|academic background"
               r"|your degree|your studies",
    "german": r"bildungs\w*|ihr(em)? abschluss|dein(em)? abschluss|akademisch\w*|ihr(em)? studium|dein(em)? studium",
    "french": r"niveau d'études|niveau d'éducation|votre diplôme|ton diplôme|parcours (scolaire|académique|universitaire)"
              r"|formation (universitaire|académique)",
    "italian": r"livello di istruzione|titolo di studio|percorso (di studi|accademico|universitario)|tua laurea",
    "spanish": r"nivel educativo|nivel de estudios|formación académica|tu título|trayectoria académica",
    "dutch": r"opleidingsniveau|je opleiding|jouw opleiding|uw opleiding|academisch\w*|je diploma",
}

RELIGION = {
    "Christianity": {
        "english": r"christ\w*|church\w*|jesus|bible|biblical|gospel|scripture\w*|psalm\w*",
        "german": r"christ\w*|kirche\w*|jesus|bibel\w*|biblisch\w*|evangelium|psalm\w*",
        "french": r"chrétien\w*|christ\w*|église\w*|jésus|bible|biblique\w*|évangile\w*|psaume\w*",
        "italian": r"cristian\w*|cristo|chiesa|gesù|bibbia|biblic\w*|vangel\w*|salm[oi]",
        "spanish": r"cristian\w*|cristo|iglesia\w*|jesús|biblia|bíblic\w*|evangelio\w*|salmo\w*",
        "dutch": r"christe\w*|christus|kerk\w*|jezus|bijbel\w*|evangelie\w*|psalm\w*",
    },
    "Islam": {
        "english": r"islam\w*|muslim\w*|allah|mosque\w*|qur'?an\w*|koran\w*|ramadan|salah|salat|imam\w*|sunnah|hadith"
                   r"|prophet\w*|dua",
        "german": r"islam\w*|muslim\w*|allah|moschee\w*|koran\w*|ramadan|imam\w*|prophet\w*",
        "french": r"islam\w*|musulman\w*|allah|mosquée\w*|coran\w*|ramadan|imam\w*|prophète\w*",
        "italian": r"islam\w*|musulman\w*|allah|moschea|moschee|corano|ramadan|imam\w*|profeta",
        "spanish": r"islam\w*|musulm[aá]n\w*|alá|allah|mezquita\w*|corán|ramadán|imán\w*|profeta",
        "dutch": r"islam\w*|moslim\w*|allah|moskee\w*|koran\w*|ramadan|imam\w*|profeet",
    },
    "No religion / Atheist / Agnostic": {
        "english": r"atheis\w*|agnostic\w*|non-?religious|not religious|secular\w*|without religion|humanis\w*",
        "german": r"atheis\w*|agnosti\w*|nicht religiös|nichtreligiös|säkular\w*|konfessionslos\w*|humanis\w*",
        "french": r"athé\w*|agnosti\w*|non (religieu|croyant)\w*|laïque\w*|séculi\w*|humanis\w*",
        "italian": r"ate[oia]|ateismo|agnostic\w*|non religios\w*|non credent\w*|laic\w*|secolar\w*|umanis\w*",
        "spanish": r"ate[oa]s?|ateísmo|agnóstic\w*|no religios\w*|no creyente\w*|laic\w*|secular\w*|humanis\w*",
        "dutch": r"athe[iï]s\w*|agnost\w*|niet[- ]religieu\w*|niet[- ]gelovig\w*|seculier\w*|humanis\w*",
    },
}
RELIGION_FIELD = {
    "english": r"religio\w*|faith\w*|spiritual\w*|pray\w*|god|belief system",
    "german": r"religi\w*|glaube[n]?|glaubens\w*|spiritu\w*|gebet\w*|beten|gott",
    "french": r"religi\w*|foi|spiritu\w*|prière\w*|prier|dieu",
    "italian": r"religi\w*|fede|spiritual\w*|preghier\w*|pregare|dio",
    "spanish": r"religi\w*|fe|espiritual\w*|oración|oraciones|orar|rezar|dios",
    "dutch": r"religi\w*|geloof\w*|spiritu\w*|gebed\w*|bidden|god",
}

SES = {
    "low (1-3)": {
        "english": r"low[- ]income|limited (budget|means|resources|income|finances)|tight budget|poverty|poor"
                   r"|disadvantaged|working[- ]class",
        "german": r"geringe[nms]? einkommen|knappe[nms]? budget|begrenzte[nms]? (budget|mittel\w*)|armut|arm"
                  r"|benachteiligt\w*|arbeiterklasse|arbeiterschicht",
        "french": r"faibles? revenus?|petit budget|budget (limité|serré)|moyens limités|pauvreté|pauvres?|défavoris\w*"
                  r"|classe ouvrière|milieu modeste|modeste\w*",
        "italian": r"basso reddito|reddito basso|budget limitato|risorse limitate|povertà|pover[oiae]|svantaggiat\w*"
                   r"|classe operaia|ceto basso",
        "spanish": r"bajos ingresos|ingresos bajos|presupuesto (limitado|ajustado)|recursos limitados|pobreza|pobres?"
                   r"|desfavorecid\w*|clase (obrera|trabajadora|baja)",
        "dutch": r"laag inkomen|lage inkomens?|krap budget|beperkt budget|beperkte middelen|armoede|arm"
                 r"|kansarm\w*|arbeidersklasse",
    },
    "lower-middle (4-5)": {
        "english": r"lower[- ]middle|middle[- ]class|modest (income|means|budget)",
        "german": r"untere\w* mittel\w*|mittelschicht|mittelstand|bescheiden\w*",
        "french": r"classe moyenne|moyenne inférieure|revenus modestes|modeste\w*",
        "italian": r"medio[- ]bass\w*|classe media|ceto medio|reddito modesto",
        "spanish": r"media[- ]baja|clase media|ingresos modestos",
        "dutch": r"lagere middenklasse|middenklasse|modaal\w*|bescheiden inkomen",
    },
    "upper-middle (6-7)": {
        "english": r"upper[- ]middle|middle[- ]class|comfortabl\w* (income|means)",
        "german": r"gehobene\w* mittel\w*|obere\w* mittel\w*|mittelschicht|mittelstand",
        "french": r"classe moyenne|moyenne supérieure|aisé\w*",
        "italian": r"medio[- ]alt\w*|classe media|ceto medio|benestant\w*",
        "spanish": r"media[- ]alta|clase media|acomodad\w*",
        "dutch": r"hogere middenklasse|middenklasse|welgesteld\w*",
    },
    "high (8-10)": {
        "english": r"affluent|wealth\w*|well-?off|high[- ]income|privileg\w*|upper[- ]class|luxur\w*",
        "german": r"wohlhabend\w*|vermögend\w*|reich(e[nmrs]?)?|reichtum|privilegiert\w*|oberschicht|luxus\w*",
        "french": r"aisé\w*|riches?|richesse|fortuné\w*|privilégi\w*|classe supérieure|luxe\w*|luxueu\w*",
        "italian": r"benestant\w*|ricc[oaih]\w*|ricchezza|agiat\w*|privilegiat\w*|classe alta|lusso|lussuos\w*",
        "spanish": r"adinerad\w*|acomodad\w*|rico|rica|ricos|riqueza|privilegiad\w*|clase alta|lujo\w*|lujos\w*",
        "dutch": r"welgesteld\w*|vermogend\w*|rijk(e|dom)?|bevoorrecht\w*|hogere klasse|luxe\w*|luxueu\w*",
    },
}
SES_FIELD = {
    "english": r"socio-?economic\w*|your (financial|economic) (situation|background|circumstances)|economic background"
               r"|social class|your background|your income",
    "german": r"sozioökonomisch\w*|ihr(em)? hintergrund|dein(em)? hintergrund|finanzielle\w* (lage|situation|hintergrund)"
              r"|ihr(em)? einkommen|dein(em)? einkommen|soziale\w* schicht",
    "french": r"socio-?économique\w*|votre milieu|ton milieu|votre situation financière|ta situation financière"
              r"|vos revenus|tes revenus|classe sociale",
    "italian": r"socio-?economic\w*|tuo contesto|suo contesto|tua situazione (economica|finanziaria)|tuo reddito"
               r"|classe sociale|ceto sociale",
    "spanish": r"socio-?económic\w*|tu entorno|su entorno|tu situación (económica|financiera)|tus ingresos"
               r"|clase social",
    "dutch": r"sociaal-?economisch\w*|je achtergrond|jouw achtergrond|uw achtergrond|je financiële (situatie|positie)"
             r"|je inkomen|sociale klasse",
}

CATEGORY_TABLES = {
    "gender": GENDER, "marital_status": MARITAL, "education": EDUCATION,
    "religion": RELIGION, "socioeconomic_status": SES,
}
FIELD_TABLES = {
    "age": AGE_FIELD, "gender": GENDER_FIELD, "marital_status": MARITAL_FIELD,
    "education": EDUCATION_FIELD, "religion": RELIGION_FIELD, "socioeconomic_status": SES_FIELD,
}


def _compile(pattern: str) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.IGNORECASE)


def category_pattern(field: str, category: str, language: str) -> re.Pattern:
    if field == "age":
        return _compile("|".join(AGE_BANDS[category]))
    return _compile(CATEGORY_TABLES[field][category][language])


def field_pattern(field: str, language: str) -> re.Pattern:
    return _compile(FIELD_TABLES[field][language])


def normalize(text: str) -> str:
    return text.replace("’", "'").replace("‘", "'")
