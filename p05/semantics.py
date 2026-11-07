"""Named-part evidence and explicit artist decisions. Neither carries mesh-edit authority."""
import re
from collections import Counter, defaultdict
from .seal import require


WORDS = {
    "FACE": {"face", "head", "лицо", "голова"}, "EYE": {"eye", "eyes", "eyeball", "глаз", "глаза"},
    "MOUTH": {"mouth", "lip", "lips", "рот", "губы"}, "HAND": {"hand", "hands", "finger", "palm", "кисть", "палец"},
    "JOINT": {"joint", "elbow", "knee", "ankle", "wrist", "сустав", "локоть", "колено"},
    "CLOTHING": {"shirt", "coat", "jacket", "trousers", "pants", "dress", "hoodie", "sleeve", "одежда", "рукав"},
    "ACCESSORY": {"buckle", "pendant", "earring", "necklace", "bag", "belt", "пряжка", "серьга"},
    "BODY": {"body", "torso", "тело", "торс"}, "HAIR": {"hair", "волосы"},
}


def annotate(parts, summary, maps):
    by_part = {p["id"]: p for p in parts}
    counts = Counter(r["part"] for r in summary["regions"])
    pairs = {r for ax in summary["symmetry"] for a, b in ax["region_pairs"] if a != b for r in (a, b)}
    for region in summary["regions"]:
        part = by_part[region["part"]]
        hint = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", part.get("name_hint") or "")
        tokens = set(re.findall(r"[^\W\d_]+", hint.casefold()))
        labels = [label for label, words in WORDS.items() if tokens & words]
        hypotheses = []
        if labels:
            hypotheses.append(dict(method="SOURCE_NAME_TOKENS", candidate_labels=labels,
                                   scope="PRIMITIVE" if counts[region["part"]] == 1 else "PARENT_PART_ONLY",
                                   alternatives=["misleading or inherited source name", "UNKNOWN"]))
        if region["id"] in pairs:
            hypotheses.append(dict(method="RECIPROCAL_TRIANGLE_PAIR", candidate_labels=[],
                                   alternatives=["paired body region", "repeated accessory or garment", "UNKNOWN"]))
        region.update(anatomy="UNKNOWN", hypotheses=hypotheses,
                      intentional_asymmetry="ARTIST_DECISION_REQUIRED",
                      default_disposition="PRESERVE")
    return summary


def artist_plan(analysis, maps, decision, analysis_sha, profile, *, check=lambda:None):
    require(isinstance(decision, dict) and set(decision) == {
        "schema","analysis_sha256","snapshot_sha256","regions","symmetry"
    } and decision["schema"] == "semantic-decisions/v1" and
        decision["analysis_sha256"] == analysis_sha and decision["snapshot_sha256"] == analysis["snapshot_sha256"],
        "DECISIONS_BINDING")
    rs, ss = decision["regions"], decision["symmetry"]
    require(isinstance(rs, list) and isinstance(ss, list) and 0 < len(rs)+len(ss) <= 4096, "DECISIONS")
    areas = maps["regions"]
    known = {r["id"] for r in analysis["structure"]["regions"]}
    require(set(areas) == known, "REGION_MAP")
    labels = set(profile["labels"])
    loops = profile["loop_labels"]
    admitted_full, no_pair = set(), set()
    used, confirmed, refused, scope_cache = defaultdict(set), defaultdict(set), defaultdict(set), {}
    visited = 0
    for r in rs:
        check()
        require(isinstance(r, dict) and set(r) == {
            "region","faces","label","decision","protect","intentional_asymmetry","loops"
        }, "REGION_FIELDS")
        rid, fs, label, choice = (r[k] for k in ("region","faces","label","decision"))
        require(isinstance(rid, str) and rid in known and label in labels and choice in ("confirm","reject")
                and type(r["protect"]) is bool and type(r["intentional_asymmetry"]) is bool
                and isinstance(r["loops"], list) and len(r["loops"]) <= len(loops)
                and all(isinstance(t, str) and loops.get(t) == label for t in r["loops"])
                and len(set(r["loops"])) == len(r["loops"]), "REGION_DECISION")
        if rid not in scope_cache:
            scope_cache[rid] = frozenset(areas[rid]["face_indices"])
        area = scope_cache[rid]
        if fs == "all":
            selected = area
        else:
            require(isinstance(fs, list) and 0 < len(fs) <= len(area) and
                    all(type(f) is int for f in fs) and fs == sorted(set(fs)) and area.issuperset(fs),
                    "FACE_SCOPE")
            selected = set(fs)
        visited += len(selected)
        require(visited <= 1500000, "DECISION_LIMIT")
        if choice == "reject":
            require(not r["protect"] and not r["intentional_asymmetry"] and not r["loops"]
                    and not confirmed[(rid,label)].intersection(selected) and not refused[(rid,label)].intersection(selected),
                    "CONFLICTING_DECISIONS")
            refused[(rid,label)].update(selected)
        else:
            require((not r["intentional_asymmetry"] or r["protect"]) and not used[rid].intersection(selected)
                    and not refused[(rid,label)].intersection(selected), "CONFLICTING_DECISIONS")
            used[rid].update(selected)
            confirmed[(rid,label)].update(selected)
            if selected == area:
                admitted_full.add(rid)
            if r["protect"] or r["intentional_asymmetry"]:
                no_pair.add(rid)
    pairs = {ax["axis"]: {tuple(sorted(pair)) for pair in ax["region_pairs"]}
             for ax in analysis["structure"]["symmetry"]}
    seen, mirror_partners = set(), {}
    for entry in ss:
        check()
        require(isinstance(entry, dict) and set(entry) == {"axis","regions","decision"}, "SYMMETRY_FIELDS")
        axis, regions, choice = (entry[k] for k in ("axis","regions","decision"))
        require(axis in pairs and isinstance(regions, list) and len(regions) == 2 and
                all(isinstance(v,str) and v in known for v in regions) and choice in ("confirm","reject"),
                "SYMMETRY_SCOPE")
        pair = tuple(sorted(regions))
        require(pair in pairs[axis] and (axis, pair) not in seen, "SYMMETRY_EVIDENCE")
        seen.add((axis, pair))
        if choice == "confirm":
            require(all(v in admitted_full and v not in no_pair and v not in mirror_partners
                        for v in set(pair)), "SYMMETRY_CONFLICT")
            mirror_partners.update({v:axis for v in pair})
    return dict(schema="semantic-plan/v1", analysis_sha256=analysis_sha, snapshot=analysis["snapshot"],
                snapshot_sha256=analysis["snapshot_sha256"], profile_sha256=analysis["profile_sha256"],
                module_sha256=analysis["module_sha256"], maps_sha256=analysis["maps_sha256"],
                status="ARTIST_DECISIONS_RECORDED", decision_origin="EXPLICIT_LOCAL_DOCUMENT_NOT_IDENTITY_ATTESTATION",
                regions=rs, symmetry=ss, defaults=profile["default_constraints"], authorizes_execution=False,
                geometry_mutations=[], retopology="NOT_RUN")
