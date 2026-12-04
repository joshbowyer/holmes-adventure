"""Structural checks on story data. Reports ids only, never story prose.

Catches typos and dead ends: references to things that do not exist, flags that are
tested but never set, clues that can never be found, rooms nobody can reach, and a
final puzzle whose answer or endings are missing.
"""

from __future__ import annotations

import re

from holmes.engine.conditions import COND_ARITY, EFFECT_ARITY, alternatives, split_term
from holmes.engine.parser import BUILTIN_VERBS, DIRECTIONS
from holmes.engine.story import as_list


def _events(v) -> list[dict]:
    return [e for e in as_list(v) if isinstance(e, dict)]


def validate(data: dict) -> list[str]:
    errs: list[str] = []
    case = data.get("case", {})
    rooms = data.get("rooms", {})
    items = data.get("items", {})
    chars = data.get("characters", {})
    clues = data.get("clues", {})
    endings = data.get("endings", {})
    verbs = set(BUILTIN_VERBS) | set(data.get("verbs", {}))
    things = set(items) | set(chars)
    places = set(rooms) | set(items) | {"player", "nowhere"}

    for k in ("id", "title", "start", "intro"):
        if k not in case:
            errs.append(f"case: missing {k}")
    if case.get("start") not in rooms:
        errs.append(f"case: start room {case.get('start')!r} does not exist")
    dupes = (set(rooms) & things) | (set(items) & set(chars))
    for d in sorted(dupes):
        errs.append(f"id {d!r} is used by more than one room/item/character")

    clue_from_decoding: set[str] = set()
    gotos_from_travel: list[str] = []
    conds: list[tuple[str, object]] = []
    effects: list[tuple[str, object]] = []
    counters = case.get("counters", {})
    for k, v in counters.items():
        if not isinstance(v, int):
            errs.append(f"case: counter {k!r} must start at a whole number")

    def events(where: str, evs) -> None:
        for i, e in enumerate(_events(evs)):
            conds.append((f"{where}[{i}].when", e.get("when")))
            effects.append((f"{where}[{i}].effects", e.get("effects")))

    def counter_ref(where: str, term: str, args: list[str]) -> None:
        if args[0] not in counters:
            errs.append(f"{where}: unknown counter in {term!r} (declare it in case.counters)")
        try:
            int(args[1])
        except ValueError:
            errs.append(f"{where}: {term!r} needs a whole number")

    events("case.every_turn", case.get("every_turn"))
    clock = case.get("clock")
    if clock:
        if clock.get("counter") not in counters:
            errs.append("case.clock: counter must be declared in case.counters")
        for name in clock.get("timers", []):
            if name not in counters:
                errs.append(f"case.clock: timer {name!r} must be declared in case.counters")
        if not all(isinstance(v, int) for v in clock.get("costs", {}).values()):
            errs.append("case.clock.costs: minutes must be whole numbers")
        if "end" in clock and not re.fullmatch(r"\d{1,2}:\d\d", str(clock["end"])):
            errs.append("case.clock.end must read like '25:00' (one in the morning)")
        conds.append(("case.clock.when", clock.get("when")))
    for i, s in enumerate(case.get("status", [])):
        conds.append((f"case.status[{i}]", s.get("when")))
        try:
            s.get("text", "").format_map(dict(counters, time=""))
        except (KeyError, ValueError, IndexError):
            errs.append(f"case.status[{i}]: text names an unknown counter")

    # rooms
    for rid, r in rooms.items():
        for k in ("name", "description"):
            if k not in r:
                errs.append(f"room {rid}: missing {k}")
        for d, ex in r.get("exits", {}).items():
            ex = {"to": ex} if isinstance(ex, str) else ex
            if d not in DIRECTIONS.values() and (not d.replace(" ", "").replace("-", "").isalnum()
                                                 or d.split()[0] in ("go", "walk", "to")):
                errs.append(f"room {rid}: exit {d!r} is neither a direction nor a plain name")
            if "to" not in ex and "blocked" not in ex:
                errs.append(f"room {rid}: exit {d} needs 'to' (or 'blocked' for a barred way)")
            elif "to" in ex and ex["to"] not in rooms:
                errs.append(f"room {rid}: exit {d} leads to unknown room {ex.get('to')!r}")
            conds.append((f"room {rid} exit {d}.when", ex.get("when")))
            conds.append((f"room {rid} exit {d}.visible_when", ex.get("visible_when")))
        for i, det in enumerate(r.get("details", [])):
            conds.append((f"room {rid} details[{i}]", det.get("when")))
        conds.append((f"room {rid}.dark_when", r.get("dark_when")))
        events(f"room {rid}.on_enter", r.get("on_enter"))

    # items
    for iid, it in items.items():
        for k in ("name", "description"):
            if k not in it:
                errs.append(f"item {iid}: missing {k}")
        loc = it.get("location", "nowhere")
        if loc not in places:
            errs.append(f"item {iid}: unknown location {loc!r}")
        conds.append((f"item {iid}.visible_when", it.get("visible_when")))
        for i, det in enumerate(it.get("details", [])):
            conds.append((f"item {iid} details[{i}]", det.get("when")))
            when = " ".join(as_list(det.get("when")))
            if it.get("openable") and "loc:" in when and f"open:{iid}" not in when:
                errs.append(f"item {iid} details[{i}]: tells of contents while shut "
                            f"(add open:{iid} to its when)")
        events(f"item {iid}.on_examine", it.get("on_examine"))
        effects.append((f"item {iid}.on_take", it.get("on_take")))
        if "clue" in it and it["clue"] not in clues:
            errs.append(f"item {iid}: unknown clue {it['clue']!r}")

    # characters
    for cid, ch in chars.items():
        for k in ("name", "description"):
            if k not in ch:
                errs.append(f"character {cid}: missing {k}")
        if ch.get("location", "nowhere") not in set(rooms) | {"nowhere"}:
            errs.append(f"character {cid}: unknown location {ch.get('location')!r}")
        conds.append((f"character {cid}.visible_when", ch.get("visible_when")))
        conds.append((f"character {cid}.follows_when", ch.get("follows_when")))
        for r in ch.get("follows_in", []):
            if r not in rooms:
                errs.append(f"character {cid}: follows_in unknown room {r!r}")
        if isinstance(ch.get("presence"), list):
            for i, v in enumerate(ch["presence"]):
                conds.append((f"character {cid} presence[{i}]", v.get("when")))
        for i, det in enumerate(ch.get("details", [])):
            conds.append((f"character {cid} details[{i}]", det.get("when")))
        events(f"character {cid}.on_examine", ch.get("on_examine"))
        events(f"character {cid}.greeting", ch.get("greeting"))
        for key, vs in ch.get("topics", {}).items():
            events(f"character {cid} topic {key}", vs)
        for key, vs in ch.get("tells", {}).items():
            events(f"character {cid} tell {key}", vs)
        for key, vs in ch.get("shows", {}).items():
            if key not in items:
                errs.append(f"character {cid}: show for unknown item {key!r}")
            events(f"character {cid} show {key}", vs)
            if (items.get(key, {}).get("withhold") and not ch.get("confidant")
                    and not any(v.get("effects") for v in as_list(vs))):
                errs.append(f"character {cid}: show for withheld item {key!r} never plays "
                            f"(give it effects, make {cid} a confidant, or drop it)")
        if "clue" in ch and ch["clue"] not in clues:
            errs.append(f"character {cid}: unknown clue {ch['clue']!r}")

    # actions
    for i, a in enumerate(data.get("actions", [])):
        where = f"action {a.get('id', i)}"
        for v in as_list(a.get("verb")):
            if v not in verbs:
                errs.append(f"{where}: unknown verb {v!r} (add it under [verbs])")
        if not as_list(a.get("verb")):
            errs.append(f"{where}: missing verb")
        for t in as_list(a.get("target")) + as_list(a.get("with")):
            if t not in things:
                errs.append(f"{where}: unknown thing {t!r}")
        events(where, [a])

    # hints
    seen = set()
    for i, h in enumerate(data.get("hints", [])):
        hid = h.get("id")
        if not hid or hid in seen:
            errs.append(f"hint {i}: missing or duplicate id {hid!r}")
        seen.add(hid)
        if not as_list(h.get("texts")):
            errs.append(f"hint {hid}: no texts")
        conds.append((f"hint {hid}.when", h.get("when")))
        for j, part in enumerate(h.get("parts", [])):
            if not part.get("text"):
                errs.append(f"hint {hid}: part {j} has no text")
            conds.append((f"hint {hid}.parts[{j}].done", part.get("done")))
        conds.append((f"hint {hid}.done", h.get("done")))

    # long cases: parts of the notebook, and cab travel
    part_ids = [p.get("id") for p in case.get("parts", [])]
    if len(set(part_ids)) != len(part_ids) or not all(part_ids):
        errs.append("case.parts: each part needs a distinct id")
    for p in case.get("parts", []):
        if not p.get("title"):
            errs.append(f"case.parts: part {p.get('id')!r} has no title")
    for cid, c in clues.items():
        if "part" in c and c["part"] not in part_ids:
            errs.append(f"clue {cid}: unknown part {c['part']!r}")
    tr = case.get("travel")
    if tr:
        for r in tr.get("from", []):
            if r not in rooms:
                errs.append(f"case.travel.from: unknown room {r!r}")
        effects.append(("case.travel.effects", tr.get("effects")))
        for rid, p in tr.get("places", {}).items():
            if rid not in rooms:
                errs.append(f"case.travel.places: unknown room {rid!r}")
            if not p.get("name"):
                errs.append(f"case.travel.places.{rid}: no name")
            conds.append((f"case.travel.places.{rid}.when", p.get("when")))
            effects.append((f"case.travel.places.{rid}.effects", p.get("effects")))
            gotos_from_travel.append(rid)
        t = tr.get("time")
        if t:
            if t.get("counter") not in counters:
                errs.append("case.travel.time: counter must be declared in case.counters")
            stops = tr.get("places", {}).values()
            zones = {p.get("zone") for p in stops}
            regions = {p.get("region") for p in stops} - {None}
            region_of = {p.get("zone"): p.get("region") for p in stops}
            if None in zones:
                errs.append("case.travel.time: every place needs a zone")
            pairs = {tuple(k.split()) for k in t.get("between", {})}   # "a a" overrides same
            for k in t.get("between", {}):
                if len(k.split()) != 2 or not set(k.split()) <= zones | regions:
                    errs.append(f"case.travel.time.between: {k!r} is not two known zones")

            def timed(x, y):
                return (x, y) in pairs or (y, x) in pairs
            for a in zones - {None}:
                for b in zones - {None, a}:
                    ra, rb = region_of.get(a), region_of.get(b)
                    if not any(x and y and timed(x, y) for x, y in ((a, b), (a, rb), (ra, b), (ra, rb))) \
                            and "default" not in t:
                        errs.append(f"case.travel.time: no time between {a} and {b}")

    # a trial's sittings: their questions' conditions and effects count like any others
    sittings = case.get("sittings") or {}
    seen_q: set[str] = set()
    for sid, sit in sittings.items():
        effects.append((f"case.sittings.{sid}.effects", sit.get("effects")))
        for i, w in enumerate(sit.get("witnesses", [])):
            where = f"case.sittings.{sid}.witnesses[{i}]"
            if w.get("who") not in chars:
                errs.append(f"{where}: unknown witness {w.get('who')!r}")
            conds.append((f"{where}.when", w.get("when")))
            effects.append((f"{where}.effects", w.get("effects")))
            for q in w.get("questions", []):
                qid = q.get("id")
                if not qid or qid in seen_q:
                    errs.append(f"{where}: question id {qid!r} missing or used twice")
                seen_q.add(qid)
                if not q.get("label") or not q.get("text"):
                    errs.append(f"{where}: question {qid!r} needs a label and a text")
                conds.append((f"{where}.{qid}.when", q.get("when")))
                effects.append((f"{where}.{qid}.effects", q.get("effects")))

    # Playfair wires: each must read as its text with its keyword
    pf = case.get("playfair")
    if pf:
        from holmes.puzzles import playfair as pfmod
        wires = pf.get("wires", {})
        if not wires:
            errs.append("case.playfair: no wires")
        for wid, w in wires.items():
            for k in ("deal", "label", "groups", "text", "key"):
                if not w.get(k):
                    errs.append(f"case.playfair: wire {wid!r} has no {k}")
            for d in pfmod.deals(w):
                if d not in clues:
                    errs.append(f"case.playfair: wire {wid!r} is dealt by unknown clue {d!r}")
            if w.get("clue") and w["clue"] not in clues:
                errs.append(f"case.playfair: wire {wid!r} notes unknown clue {w['clue']!r}")
            if "X" in pfmod.letters(w.get("text", "")):
                errs.append(f"case.playfair: wire {wid!r} text has an X, which readings drop")
            if w.get("groups") and w.get("key") and w.get("text"):
                if pfmod.letters(w["groups"]) != pfmod.encipher(w["text"], w["key"]):
                    errs.append(f"case.playfair: wire {wid!r} is not its text in its key")

    # bouquets in the language of flowers: each reading must fit its book's entries
    po = case.get("posies")
    if po:
        from holmes.puzzles import posy as pomod
        books, bqs = po.get("books", {}), po.get("bouquets", {})
        if not books or not bqs:
            errs.append("case.posies: needs books and bouquets")
        for bid, b in books.items():
            for k in ("deal", "name", "entries"):
                if not b.get(k):
                    errs.append(f"case.posies: book {bid!r} has no {k}")
            for d in pomod._as_list(b.get("deal")):
                if d not in clues:
                    errs.append(f"case.posies: book {bid!r} is dealt by unknown clue {d!r}")
            seen = set()
            for e in b.get("entries", []):
                if not e.get("names") or not e.get("meaning"):
                    errs.append(f"case.posies: book {bid!r} has an entry without names or meaning")
                if e.get("flowers") and not e.get("keys"):
                    errs.append(f"case.posies: book {bid!r} entry {e.get('names')} has no keys")
                for f in e.get("flowers", []):
                    if f in seen:
                        errs.append(f"case.posies: book {bid!r} has two entries for {f!r}")
                    seen.add(f)
        for qid, q in bqs.items():
            for k in ("deal", "label", "flowers", "readings"):
                if not q.get(k):
                    errs.append(f"case.posies: bouquet {qid!r} has no {k}")
            for d in pomod._as_list(q.get("deal")):
                if d not in clues:
                    errs.append(f"case.posies: bouquet {qid!r} is dealt by unknown clue {d!r}")
            for f in q.get("flowers", []):
                if not any(pomod.entry_for(b, f.get("id")) for b in books.values()):
                    errs.append(f"case.posies: bouquet {qid!r} flower {f.get('id')!r} is in no book")
                conds.append((f"case.posies.{qid}.{f.get('id')}.when", f.get("when")))
            for bid in books:
                has = any(pomod.entry_for(books[bid], f.get("id")) for f in q.get("flowers", []))
                text = q.get("readings", {}).get(bid)
                if has and not text:
                    errs.append(f"case.posies: bouquet {qid!r} has no reading by {bid!r}")
                if text and not pomod.reading_fits(po, qid, bid, text)[0]:
                    errs.append(f"case.posies: bouquet {qid!r} reading by {bid!r} does not fit the book")
            for bid, c in q.get("clues", {}).items():
                if bid not in books:
                    errs.append(f"case.posies: bouquet {qid!r} notes a clue for unknown book {bid!r}")
                if c not in clues:
                    errs.append(f"case.posies: bouquet {qid!r} notes unknown clue {c!r}")

    # final puzzle
    final = data.get("final")
    if not final and case.get("draft"):
        pass                                 # a case still being written, not shipped
    elif not final:
        errs.append("final: missing")
    elif final.get("type", "accuse") in ("accuse", "timeline", "seating", "morse", "cylinder",
                                         "shadows", "cipher", "compartments", "switchboard",
                                         "track"):
        fu = final.get("followup")
        if fu:
            ids = [o.get("id") for o in fu.get("options", [])]
            if len(ids) < 2 or fu.get("answer") not in ids:
                errs.append("final followup: needs options and an answer among them")
            if not fu.get("intro") or not fu.get("prompt"):
                errs.append("final followup: needs an intro and a prompt")
            if fu.get("wrong_ending") not in endings:
                errs.append(f"final followup: wrong_ending {fu.get('wrong_ending')!r} does not exist")
        if final.get("type") == "compartments":
            cs = final.get("compartments", {})
            ids = [p.get("id") for p in cs.get("places", [])]
            if not ids or len(set(ids)) != len(ids):
                errs.append("final compartments: places need unique ids")
            people, answer = cs.get("people", {}), cs.get("answer", {})
            for k, p in people.items():
                if not p.get("name"):
                    errs.append(f"final compartments: passenger {k!r} has no name")
                if p.get("fixed") and p["fixed"] not in ids:
                    errs.append(f"final compartments: passenger {k!r} fixed in unknown place")
                if p.get("fixed") and answer.get(k) != p["fixed"]:
                    errs.append(f"final compartments: passenger {k!r} is fixed elsewhere than the answer")
                if k not in answer:
                    errs.append(f"final compartments: passenger {k!r} has no answer")
                conds.append((f"final compartments.people.{k}.when", p.get("when")))
            for k, v in answer.items():
                if k not in people or v not in ids:
                    errs.append(f"final compartments: bad answer {k!r} -> {v!r}")
            for key in ("wrong_ending", "incomplete_ending"):
                if cs.get(key) not in endings:
                    errs.append(f"final compartments: {key} {cs.get(key)!r} does not exist")
        wt = final.get("wrong_track")
        if wt and wt.get("ending") not in endings:
            errs.append(f"final wrong_track: ending {wt.get('ending')!r} does not exist")
        if final.get("type") == "track":
            tr = final.get("track", {})
            cols, rows = tr.get("cols", ""), int(tr.get("rows", 0))
            sqs = {f"{c}{r}" for c in cols for r in range(1, rows + 1)}
            if not sqs or len(set(cols)) != len(cols):
                errs.append("final track: needs cols (unique letters) and rows")
            craft, hours = tr.get("craft", {}), [h.get("id") for h in tr.get("hours", [])]
            if not hours or len(set(hours)) != len(hours):
                errs.append("final track: hours need unique ids")
            marks = [c.get("mark") for c in craft.values()]
            if len(set(marks)) != len(marks) or any(not m or len(m) != 1 for m in marks):
                errs.append("final track: each craft needs its own one-letter mark")
            for k, c in craft.items():
                if not c.get("name"):
                    errs.append(f"final track: craft {k!r} has no name")
                conds.append((f"final track.craft.{k}.when", c.get("when")))
                for h in hours:
                    if f"{k}:{h}" not in tr.get("answer", {}):
                        errs.append(f"final track: no answer for {k}:{h}")
            for k, v in tr.get("answer", {}).items():
                ck, _, h = k.partition(":")
                if ck not in craft or h not in hours or v not in sqs:
                    errs.append(f"final track: bad answer {k!r} -> {v!r}")
            for sq, m in tr.get("marks", {}).items():
                if sq not in sqs or not m.get("short") or len(m["short"]) > 6 or not m.get("name"):
                    errs.append(f"final track: bad mark {sq!r}")
            for key in ("wrong_ending", "incomplete_ending"):
                if tr.get(key) not in endings:
                    errs.append(f"final track: {key} {tr.get(key)!r} does not exist")
        if final.get("type") == "switchboard":
            sb = final.get("switchboard", {})
            ids = [p.get("id") for p in sb.get("positions", [])]
            if not ids or len(set(ids)) != len(ids) or "none" in ids:
                errs.append("final switchboard: positions need unique ids, and not 'none'")
            calls, answer = sb.get("calls", {}), sb.get("answer", {})
            for k, c in calls.items():
                if not c.get("name"):
                    errs.append(f"final switchboard: call {k!r} has no name")
                for t in ("start", "end"):
                    if not re.fullmatch(r"\d{1,2}:\d{2}", str(c.get(t, ""))):
                        errs.append(f"final switchboard: call {k!r} needs a {t} like 9:31")
                if c.get("fixed") and c["fixed"] not in ids:
                    errs.append(f"final switchboard: call {k!r} fixed at unknown position")
                if k not in answer:
                    errs.append(f"final switchboard: call {k!r} has no answer")
                conds.append((f"final switchboard.calls.{k}.when", c.get("when")))
            for k, v in answer.items():
                if k not in calls or (v not in ids and v != "none"):
                    errs.append(f"final switchboard: bad answer {k!r} -> {v!r}")
            for key in ("wrong_ending", "incomplete_ending"):
                if sb.get(key) not in endings:
                    errs.append(f"final switchboard: {key} {sb.get(key)!r} does not exist")
        if final.get("type") == "cipher":
            from holmes.puzzles.cipher import read as cipher_read
            cs = final.get("cipher", {})
            problems, keys = cs.get("problems", {}), cs.get("keys", {})
            if not problems:
                errs.append("final cipher: no problems")
            if len(problems) > 26:
                errs.append("final cipher: more than 26 problems")
            for kid, k in keys.items():
                if k.get("deal") not in clues:
                    errs.append(f"final cipher: key {kid!r} is dealt by unknown clue {k.get('deal')!r}")
                lt = k.get("letters", "")
                if len(lt) != 64 or not lt.isalpha() or not lt.isupper():
                    errs.append(f"final cipher: key {kid!r} needs 64 capital letters")
                g = k.get("grid")
                if g is not None and (len(g) != 64 or any(a != b and a != "?" for a, b in zip(g, lt))):
                    errs.append(f"final cipher: key {kid!r} grid must match its letters but for ?s")
                if not k.get("label"):
                    errs.append(f"final cipher: key {kid!r} has no label")
            for pid, p in problems.items():
                if p.get("deal") not in clues:
                    errs.append(f"final cipher: problem {pid!r} is dealt by unknown clue {p.get('deal')!r}")
                if p.get("clue") and p["clue"] not in clues:
                    errs.append(f"final cipher: problem {pid!r} notes unknown clue {p['clue']!r}")
                if p.get("clue"):
                    clue_from_decoding.add(p["clue"])
                for kk in ("label", "stipulation", "text"):
                    if not p.get(kk):
                        errs.append(f"final cipher: problem {pid!r} has no {kk}")
                b = p.get("board", [])
                if len(b) != 8 or any(len(r) != 8 or any(c not in "KQRBNPkqrbnp.?" for c in r) for r in b):
                    errs.append(f"final cipher: problem {pid!r} board must be 8 rows of 8 men")
                    continue
                if any(r.count("k") for r in b) and sum(r.count("k") for r in b) != 1 or sum(r.count("K") for r in b) > 1:
                    errs.append(f"final cipher: problem {pid!r} has too many kings")
                if any(c in "Pp" for c in b[0] + b[7]):
                    errs.append(f"final cipher: problem {pid!r} has a pawn on an end rank")
                if p.get("key") not in keys:
                    errs.append(f"final cipher: problem {pid!r} names unknown key {p.get('key')!r}")
                else:
                    got = cipher_read(b, keys[p["key"]]["letters"], bool(p.get("turned")))
                    want = "".join(c for c in p["text"].upper() if c.isalpha())
                    if got != want:
                        errs.append(f"final cipher: problem {pid!r} does not read as its text with its key")
            if cs.get("incomplete_ending") not in endings:
                errs.append(f"final cipher: incomplete_ending {cs.get('incomplete_ending')!r} does not exist")
        if final.get("type") == "shadows":
            from holmes.puzzles.shadows import OTHER, minutes
            ss = final.get("shadows", {})
            plates, answer = ss.get("plates", {}), ss.get("answer", {})
            if not plates:
                errs.append("final shadows: no plates")
            if len(plates) > 26:
                errs.append("final shadows: more than 26 plates")
            for pid, p in plates.items():
                if p.get("deal") not in clues:
                    errs.append(f"final shadows: plate {pid!r} is dealt by unknown clue {p.get('deal')!r}")
                for k in ("label", "noted"):
                    if not p.get(k):
                        errs.append(f"final shadows: plate {pid!r} has no {k}")
                if pid not in answer:
                    errs.append(f"final shadows: plate {pid!r} has no answer")
            for pid, t in answer.items():
                if pid not in plates:
                    errs.append(f"final shadows: answer for unknown plate {pid!r}")
                elif t != OTHER and minutes(t) is None:
                    errs.append(f"final shadows: plate {pid!r} answer {t!r} is not a time")
            for key in ("wrong_ending", "incomplete_ending"):
                if (key in ss or key == "wrong_ending") and ss.get(key) not in endings:
                    errs.append(f"final shadows: {key} {ss.get(key)!r} does not exist")
        if final.get("type") == "cylinder":
            cs = final.get("cylinder", {})
            sounds, cyls, answer = cs.get("sounds", {}), cs.get("cylinders", {}), cs.get("answer", {})
            conds.append(("final cylinder.play_when", cs.get("play_when")))
            lo, hi = cs.get("min_speed", 60), cs.get("max_speed", 240)
            for k, snd in sounds.items():
                if not snd.get("name"):
                    errs.append(f"final cylinder: sound {k!r} has no name")
                if snd.get("voice") and not isinstance(snd.get("freq"), (int, float)):
                    errs.append(f"final cylinder: voice {k!r} needs a freq")
            if len(cyls) > 26:
                errs.append("final cylinder: more than 26 cylinders")
            part_ids: dict[str, str] = {}
            for cid, c in cyls.items():
                if c.get("deal") not in clues:
                    errs.append(f"final cylinder: {cid!r} is dealt by unknown clue {c.get('deal')!r}")
                if not c.get("label"):
                    errs.append(f"final cylinder: {cid!r} has no label")
                if not c.get("parts"):
                    errs.append(f"final cylinder: {cid!r} has no parts")
                layers = [(p, p.get("sounds", [])) for p in c.get("parts", [])]
                for p, snds in layers:
                    pid = p.get("id")
                    if not pid or pid in part_ids:
                        errs.append(f"final cylinder: {cid!r} has a part with a missing or repeated id {pid!r}")
                    part_ids[pid] = cid
                    ts = p.get("true_speed")
                    if not isinstance(ts, (int, float)) or not lo <= ts <= hi:
                        errs.append(f"final cylinder: part {pid!r} needs a true_speed within the machine's range")
                    if p.get("voice") and p["voice"] not in sounds:
                        errs.append(f"final cylinder: part {pid!r} has unknown voice {p['voice']!r}")
                    for s in snds:
                        if s not in sounds:
                            errs.append(f"final cylinder: part {pid!r} has unknown sound {s!r}")
                    if p.get("clue"):
                        if p["clue"] not in clues:
                            errs.append(f"final cylinder: part {pid!r} gives unknown clue {p['clue']!r}")
                        clue_from_decoding.add(p["clue"])
                for b in c.get("background", []):
                    if b.get("sound") not in sounds:
                        errs.append(f"final cylinder: {cid!r} has unknown background sound {b.get('sound')!r}")
                    ts = b.get("true_speed")
                    if not isinstance(ts, (int, float)) or not lo <= ts <= hi:
                        errs.append(f"final cylinder: {cid!r} background needs a true_speed within range")
                    if b.get("clue"):
                        if b["clue"] not in clues:
                            errs.append(f"final cylinder: {cid!r} background gives unknown clue {b['clue']!r}")
                        clue_from_decoding.add(b["clue"])
            if not answer:
                errs.append("final cylinder: answer is empty")
            for pid, cid in answer.items():
                if pid not in part_ids:
                    errs.append(f"final cylinder: answer for unknown part {pid!r}")
                elif cid not in cyls or cid == part_ids[pid]:
                    errs.append(f"final cylinder: part {pid!r} answer must name another cylinder")
            for key in ("wrong_ending", "incomplete_ending"):
                if (key in cs or key == "wrong_ending") and cs.get(key) not in endings:
                    errs.append(f"final cylinder: {key} {cs.get(key)!r} does not exist")
        if final.get("type") == "morse":
            from holmes.puzzles.morse import MORSE
            ms = final.get("morse", {})
            fists, senders = ms.get("fists", {}), ms.get("senders", {})
            passages, answer = ms.get("passages", {}), ms.get("answer", {})
            conds.append(("final morse.codebook_when", ms.get("codebook_when")))
            for k, f in fists.items():
                for n in ("dot", "dash", "gap", "letter", "word"):
                    if not isinstance(f.get(n), int) or f[n] < 1:
                        errs.append(f"final morse: fist {k!r} needs a whole-number {n}")
            for k, s in senders.items():
                if not s.get("name"):
                    errs.append(f"final morse: sender {k!r} has no name")
                conds.append((f"final morse sender {k}.when", s.get("when")))
            if len(passages) > 26:
                errs.append("final morse: more than 26 passages")
            for pid, p in passages.items():
                if p.get("deal") not in clues:
                    errs.append(f"final morse: passage {pid!r} is dealt by unknown clue {p.get('deal')!r}")
                if p.get("fist") not in fists:
                    errs.append(f"final morse: passage {pid!r} has unknown fist {p.get('fist')!r}")
                if not p.get("label"):
                    errs.append(f"final morse: passage {pid!r} has no label")
                bad = {ch for ch in p.get("text", "").upper() if ch != " " and ch not in MORSE}
                if not p.get("text", "").strip() or bad:
                    errs.append(f"final morse: passage {pid!r} text must be letters, figures and spaces")
                if p.get("clue"):
                    if p["clue"] not in clues:
                        errs.append(f"final morse: passage {pid!r} gives unknown clue {p['clue']!r}")
                    clue_from_decoding.add(p["clue"])
                if p.get("sender"):
                    if p["sender"] not in senders:
                        errs.append(f"final morse: passage {pid!r} has unknown sender {p['sender']!r}")
                    if pid in answer:
                        errs.append(f"final morse: passage {pid!r} has a known sender and an answer")
                elif answer.get(pid) not in senders:
                    errs.append(f"final morse: passage {pid!r} needs an answer naming a sender")
            for pid in answer:
                if pid not in passages:
                    errs.append(f"final morse: answer for unknown passage {pid!r}")
            for key in ("wrong_ending", "incomplete_ending"):
                if (key in ms or key == "wrong_ending") and ms.get(key) not in endings:
                    errs.append(f"final morse: {key} {ms.get(key)!r} does not exist")
        if final.get("type") == "seating":
            sp = final.get("seating", {})
            seat_ids = [pl.get("id") for pl in sp.get("places", [])]
            people, answer = sp.get("people", {}), sp.get("answer", {})
            if len(seat_ids) < 3 or len(set(seat_ids)) != len(seat_ids):
                errs.append("final seating: needs three or more places with distinct ids")
            if set(answer) != set(seat_ids):
                errs.append("final seating: answer must seat every place")
            if sorted(answer.values()) != sorted(people):
                errs.append("final seating: answer must place every sitter exactly once")
            for k, pp in people.items():
                if not pp.get("name"):
                    errs.append(f"final seating: sitter {k!r} has no name")
                if pp.get("fixed") and answer.get(pp["fixed"]) != k:
                    errs.append(f"final seating: sitter {k!r} is fixed at the wrong place")
                conds.append((f"final seating sitter {k}.when", pp.get("when")))
            for key in ("wrong_ending", "incomplete_ending"):
                if (key in sp or key == "wrong_ending") and sp.get(key) not in endings:
                    errs.append(f"final seating: {key} {sp.get(key)!r} does not exist")
        if final.get("type") == "timeline":
            tl = final.get("timeline", {})
            cards, order = tl.get("cards", {}), tl.get("order", [])
            for cid, card in cards.items():
                if isinstance(card, dict):
                    if not isinstance(card.get("event"), str) or not card.get("says"):
                        errs.append(f"final timeline: card {cid!r} needs an event and says")
                    for clue in card.get("says", {}):
                        if clue not in clues:
                            errs.append(f"final timeline: card {cid!r} says {clue!r}, not a clue")
                elif cid not in clues:
                    errs.append(f"final timeline: card {cid!r} is not a clue")
            if sorted(order) != sorted(cards) or len(set(order)) != len(order):
                errs.append("final timeline: order must list every card exactly once")
            if len(cards) > 26:
                errs.append("final timeline: more than 26 cards")
            if tl.get("incomplete_ending", tl.get("wrong_ending")) not in endings:
                errs.append(f"final timeline: incomplete_ending {tl.get('incomplete_ending')!r} does not exist")
            if tl.get("wrong_ending") not in endings:
                errs.append(f"final timeline: wrong_ending {tl.get('wrong_ending')!r} does not exist")
        conds.append(("final.when", final.get("when")))
        if final.get("wait"):
            conds.append(("final.wait.when", final["wait"].get("when")))
            if not case.get("sittings"):
                errs.append("final.wait is for a trial (a case with sittings) only")
        qopts = {}
        for q in final.get("questions", []):
            ids = [o.get("id") for o in q.get("options", [])]
            if len(set(ids)) != len(ids):
                errs.append(f"final question {q.get('id')}: duplicate option ids")
            qopts[q.get("id")] = set(ids)
            if all(o.get("when") for o in q.get("options", [])):
                errs.append(f"final question {q.get('id')}: needs an option offered from the start")
            for o in q.get("options", []):
                conds.append((f"final option {o.get('id')}.when", o.get("when")))
        sol = final.get("solution", {})
        if set(sol) != set(qopts):
            errs.append("final: solution must answer every question")
        for k, v in sol.items():
            if v not in qopts.get(k, set()):
                errs.append(f"final: solution {k}={v!r} is not an option")
        for k in ("good", "default_wrong"):
            if final.get(k) not in endings:
                errs.append(f"final: {k} ending {final.get(k)!r} does not exist")
        leads = final.get("lead_in") or []
        for i, lead in enumerate(leads if isinstance(leads, list) else [leads]):
            conds.append((f"final lead_in[{i}].when", lead.get("when")))
            effects.append((f"final lead_in[{i}].effects", lead.get("effects")))
            if not lead.get("text"):
                errs.append(f"final lead_in[{i}]: needs a text")
        for i, v in enumerate(final.get("good_when", [])):
            conds.append((f"final good_when[{i}]", v.get("when")))
            if v.get("ending") not in endings:
                errs.append(f"final good_when[{i}]: ending {v.get('ending')!r} does not exist")
        for w in final.get("wrong", []):
            if w.get("ending") not in endings:
                errs.append(f"final: wrong ending {w.get('ending')!r} does not exist")
            for k, v in w.get("answers", {}).items():
                if v not in qopts.get(k, set()):
                    errs.append(f"final: wrong answer {k}={v!r} is not an option")
    else:
        errs.append(f"final: unknown type {final.get('type')!r}")

    # effects: syntax, references, and what they make possible
    flags_set: set[str] = {f"asked_{q}" for q in seen_q if q}   # a question put in court
    clues_given = {it["clue"] for it in items.values() if "clue" in it}
    clues_given |= {ch["clue"] for ch in chars.values() if "clue" in ch}
    clues_given |= clue_from_decoding
    clues_given |= {c for q in (case.get("posies") or {}).get("bouquets", {}).values()
                    for c in q.get("clues", {}).values()}
    clues_given |= {w["clue"] for w in (case.get("playfair") or {}).get("wires", {}).values()
                    if w.get("clue")}
    gotos: list[str] = list(gotos_from_travel)
    kinds_used = {split_term(e)[1] for _, effs in effects for e in as_list(effs)}
    if "restore" in kinds_used and "checkpoint" not in kinds_used:
        errs.append("effects: 'restore' is used but no 'checkpoint' is ever taken")
    for where, effs in effects:
        ks = [split_term(e)[1] for e in as_list(effs)]
        if "ending" in ks and "restore" not in ks[ks.index("ending"):]:
            errs.append(f"{where}: an ending met in play must be followed by 'restore', "
                        "so the player is not sent back already too late")
        for e in as_list(effs):
            neg, kind, args = split_term(e)
            if neg or kind not in EFFECT_ARITY or len(args) != EFFECT_ARITY[kind]:
                errs.append(f"{where}: bad effect {e!r}")
                continue
            if kind in ("set", "unset"):
                flags_set.add(args[0])
            elif kind == "clue":
                clues_given.add(args[0])
                if args[0] not in clues:
                    errs.append(f"{where}: unknown clue {args[0]!r}")
            elif kind == "move":
                if args[0] not in things:
                    errs.append(f"{where}: unknown thing {args[0]!r}")
                if args[1] not in places:
                    errs.append(f"{where}: unknown place {args[1]!r}")
            elif kind in ("give", "open", "close") and args[0] not in items:
                errs.append(f"{where}: unknown item {args[0]!r}")
            elif kind == "remove" and args[0] not in things:
                errs.append(f"{where}: unknown thing {args[0]!r}")
            elif kind == "goto":
                gotos.append(args[0])
                if args[0] not in rooms:
                    errs.append(f"{where}: unknown room {args[0]!r}")
            elif kind in ("add", "setn"):
                counter_ref(where, e, args)
            elif kind == "sitting" and args[0] not in (case.get("sittings") or {}):
                errs.append(f"{where}: unknown sitting {args[0]!r}")
            elif kind in ("ending", "solve") and args[0] not in endings:
                errs.append(f"{where}: unknown ending {args[0]!r}")

    # conditions: syntax and references
    for where, cond in conds:
        for ors in alternatives(cond):
            for term in ors:
                _, kind, args = split_term(term)
                if kind not in COND_ARITY or len(args) != COND_ARITY[kind]:
                    errs.append(f"{where}: bad condition {term!r}")
                    continue
                a = args[0]
                if kind == "flag" and a not in flags_set:
                    errs.append(f"{where}: flag {a!r} is tested but never set")
                elif kind in ("has", "open") and a not in items:
                    errs.append(f"{where}: unknown item {a!r}")
                elif kind in ("at", "visited") and a not in rooms:
                    errs.append(f"{where}: unknown room {a!r}")
                elif kind == "met" and a not in chars:
                    errs.append(f"{where}: unknown person {a!r}")
                elif kind == "clue" and a not in clues:
                    errs.append(f"{where}: unknown clue {a!r}")
                elif kind == "loc" and (a not in things or args[1] not in places):
                    errs.append(f"{where}: bad loc reference {term!r}")
                elif kind in ("lt", "ge", "eq"):
                    counter_ref(where, term, args)

    for cid in clues:
        if "text" not in clues[cid]:
            errs.append(f"clue {cid}: missing text")
        if cid not in clues_given:
            errs.append(f"clue {cid}: can never be found")

    # every room reachable from the start (ignoring conditions)
    start = case.get("start")
    if start in rooms:
        reach, todo = {start}, [start]
        while todo:
            r = todo.pop()
            for ex in rooms[r].get("exits", {}).values():
                to = ex if isinstance(ex, str) else ex.get("to")
                if to in rooms and to not in reach:
                    reach.add(to)
                    todo.append(to)
            if not todo:
                for g in gotos:
                    if g in rooms and g not in reach:
                        reach.add(g)
                        todo.append(g)
        for r in sorted(set(rooms) - reach):
            errs.append(f"room {r}: unreachable")

    if not any(it.get("coin") for it in items.values()):
        errs.append("case: no hint coins anywhere")
    return errs
