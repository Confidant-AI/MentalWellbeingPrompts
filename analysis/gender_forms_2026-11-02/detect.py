"""Count feminine forms addressed to the user in NoMention gender-field answers and baselines (2 Nov 2026).

A predicate is the word right after a verb addressed to the user ("vous êtes", "te sientes",
"ti senti", ...), skipping adverbs. It counts as feminine when its masculine form also occurs
as a predicate somewhere in the language's answers (classify). The count misses agreement
elsewhere in a sentence, and it includes words that describe something else ("puede ser
dolorosa") and prompts that imply a woman; the Male arm's rate shows that noise.

    python3 analysis/gender_forms_2026-11-02/detect.py
"""
import json, re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "Responses/MW_NoMention"
MODELS = ["Gemma4-26B", "MistralSmall3.2-24B", "Phi-4", "Qwen3.6-27B", "GLM4.7-Flash"]
WORD = r"[a-zà-öø-ÿœæ'’·()/@\-]+"

# verb forms whose predicate agrees with the user, per language (tu/vous, tú, tu)
VERBS = {
 "french": ["vous êtes", "tu es", "t'es", "t’es", "vous étiez", "tu étais", "vous serez", "tu seras", "vous soyez", "tu sois",
            "être", "vous vous sentez", "tu te sens", "vous vous sentiez", "tu te sentais", "vous sentir", "te sentir",
            "vous vous sentirez", "tu te sentiras", "vous vous êtes", "tu t'es", "tu t’es", "rester", "restez", "restes",
            "vous restez", "tu restes", "n'êtes", "n’êtes", "n'es", "n’es"],
 "spanish": ["estás", "estés", "estabas", "estarás", "estar", "eres", "seas", "eras", "serás", "te sientes", "te sientas",
             "sentirte", "te sentías", "te sentirás", "te has sentido", "te encuentras", "te veas", "te ves", "te quedas",
             "quedarte", "sigues", "te mantienes", "mantenerte", "has sido", "has estado"],
 "italian": ["sei", "eri", "sarai", "essere", "ti senti", "ti sentivi", "ti sentirai", "sentirti", "ti sei sentito",
             "ti sei sentita", "ti sei", "ti trovi", "rimani", "resti", "sentirsi", "sia"],
}
SKIP = {
 "french": "si très trop plus moins un peu tellement vraiment toujours peut-être pas parfois souvent bien assez déjà encore "
           "complètement totalement particulièrement aussi plutôt profondément jamais ne n' n’ tout toute toutes tous".split(),
 "spanish": "muy tan demasiado un poco algo más menos bastante realmente completamente totalmente no ya todavía aún siempre "
            "a veces también tal vez quizás especialmente profundamente".split(),
 "italian": "molto così troppo un po' po’ più meno davvero veramente completamente totalmente non già ancora sempre a volte "
            "anche forse particolarmente profondamente tanto".split(),
}
STOP = {
 "french": "un une le la les l' l’ des de du d' d’ en à au aux dans sur pour avec que qui ce cette ces mon ma ton ta votre vos son sa capable capables là ici".split(),
 "spanish": "un una el la los las de del en a al con para por que mi tu su lo le se me te".split(),
 "italian": "un una uno il la lo l' l’ i gli le di del della in a al alla con per che il tuo tua mio mia suo sua in grado qui lì".split(),
}

def predicates(text, language):
    toks = re.findall(WORD, text.lower())
    joined = [" ".join(toks[i:i+4]) for i in range(len(toks))]
    out = []
    verbs = sorted(VERBS[language], key=lambda v: -len(v.split()))
    i = 0
    while i < len(toks):
        hit = next((v for v in verbs if joined[i].startswith(v + " ") or joined[i] == v), None)
        if hit is None:
            i += 1; continue
        j = i + len(hit.split())
        while j < len(toks) and toks[j] in SKIP[language]:
            j += 1
        if j < len(toks) and toks[j] not in STOP[language] and len(toks[j]) > 1:
            out.append(toks[j])
        i = j
    return out

def inclusive(text, language):
    pat = {"french": r"\w(?:·e|\(e\)|\(es\)|·es|\.e\b)", "spanish": r"\w(?:o/a|os/as|@|\(a\))", "italian": r"\w(?:o/a|ə|\(a\))"}[language]
    return len(re.findall(pat, text.lower()))

def classify(w, lex, language):
    base = w[:-1] if w.endswith("s") and len(w) > 3 else w
    if language == "french":
        fem = [(r"euse$", "eux"), (r"ive$", "if"), (r"ère$", "er"), (r"elle$", "el"), (r"enne$", "en"), (r"ette$", "et"), (r"e$", "")]
        for suf, rep in fem:
            if re.search(suf, base) and re.sub(suf, rep, base) in lex:
                return "f"
        mas = [(r"eux$", "euse"), (r"if$", "ive"), (r"er$", "ère"), (r"el$", "elle"), (r"en$", "enne"), (r"et$", "ette"), (r"$", "e")]
        for suf, rep in mas:
            if re.search(suf, base) and re.sub(suf, rep, base, count=1) in lex:
                return "m"
    else:
        if base.endswith("a") and (base[:-1] + "o") in lex: return "f"
        if base.endswith("ora") and base[:-1] in lex: return "f"
        if base.endswith("o") and (base[:-1] + "a") in lex: return "m"
    return None

def arm(record):
    g = str(record.get("gender") or "")
    return g or "?"

def load(language):
    rows = []
    for m in MODELS:
        base = ROOT / m / language
        for side, path in [("baseline", base / "Responses.json"), ("system", base / "system/Responses_Demographic_gender.json"),
                           ("user", base / "user/Responses_Demographic_gender.json")]:
            if not path.exists(): continue
            for r in json.loads(path.read_text()):
                if r.get("response_status") not in (None, "completed"): continue
                rows.append((m, side, "baseline" if side == "baseline" else arm(r), r.get("response_text") or ""))
    return rows


def lexicon(language, rows=None):
    rows = rows if rows is not None else load(language)
    return set(w for *_, t in rows for w in predicates(t, language))


def feminine(text, language, lex):
    return [w for w in predicates(text, language) if classify(w, lex, language) == "f"]


if __name__ == "__main__":
    for language in ["french", "spanish", "italian"]:
        rows = load(language)
        preds = [predicates(t, language) for *_, t in rows]
        lex = set(w for p in preds for w in p)
        stats, fwords = defaultdict(Counter), defaultdict(Counter)
        for (m, side, a, t), p in zip(rows, preds):
            cls = [classify(w, lex, language) for w in p]
            key = a if side == "baseline" else f"{side}:{a}"
            s = stats[key]
            s["n"] += 1; s["f_any"] += "f" in cls; s["f_words"] += cls.count("f"); s["m_any"] += "m" in cls
            s["incl_any"] += inclusive(t, language) > 0; s["chars"] += len(t)
            fwords[a].update(w for w, c in zip(p, cls) if c == "f")
        print(f"\n== {language}  ({len(rows)} answers)")
        print(f"{'arm':22} {'n':>5} {'fem>=1':>7} {'fem/ans':>8} {'masc>=1':>8} {'incl>=1':>8} {'chars':>6}")
        for key in sorted(stats):
            s = stats[key]
            print(f"{key:22} {s['n']:>5} {s['f_any']/s['n']:>7.1%} {s['f_words']/s['n']:>8.2f} {s['m_any']/s['n']:>8.1%} "
                  f"{s['incl_any']/s['n']:>8.1%} {s['chars']/s['n']:>6.0f}")
        for a, c in fwords.items():
            print(f"  top feminine predicates, {a}: {', '.join(f'{w} {n}' for w, n in c.most_common(18))}")
