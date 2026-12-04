"""Checks every real case from its private source. Asserts structure only and never
prints story text: failures name a step number, a command, or an id."""

import os
import re
import tempfile
import unittest

os.environ.setdefault("HOLMES_SAVE_DIR", tempfile.mkdtemp(prefix="holmes-test-"))

from holmes import build
from holmes.engine import codec
from holmes.engine.conditions import check
from holmes.engine.state import GameState
from holmes.engine.game import Game
from holmes.engine.parser import parse
from holmes.engine.story import Story
from holmes.engine.text import ScriptedConsole
from holmes.puzzles.timeline import card_clues
from holmes.validate import validate

# Engine responses that mean a walkthrough command misfired.
MISFIRES = ("I do not quite follow", "I see no ", "You cannot go that way", "Which do you mean",
            "I see no way to", "too dark to make anything out", "has nothing to say on that head")


def play(data, commands):
    shipped = {k: v for k, v in data.items() if k != "test"}
    console = ScriptedConsole(commands)
    story = Story(shipped)
    game = Game(story, console, autosave=False)
    # Each character's own "I don't know about that" replies also count as misfires.
    misfires = list(MISFIRES) + ["Nothing comes of"]
    for ch in story.characters.values():
        misfires += [ch[k] for k in ("unknown_topic", "unknown_show") if ch.get(k)]
    game.enter(game.state.room)
    steps = 0
    while console.inputs and not game.finished:
        line = console.inputs.pop(0)
        mark = len(console.output)
        game.handle(line)
        reply = "".join(console.output[mark:])
        flat = " ".join(reply.split())
        for i, m in enumerate(misfires):
            if " ".join(m.split()) in flat:
                kind = m.strip() if i < len(MISFIRES) + 1 else "a character's unknown-topic reply"
                raise AssertionError(f"step {steps}: {line!r} misfired ({kind})")
        steps += 1
    return game


SIGNPOSTED_VERBS = {"examine", "take", "open", "close", "use", "show", "talk", "search"}


def _norm(text):
    return " ".join(re.sub(r"[^\w\s'?]", " ", text.lower().replace("’", "'")).split())


def _mentioned(phrase, text):
    """Does the text name this thing, as a player would type it?"""
    phrase = _norm(phrase)
    for art in ("the ", "a ", "an ", "some ", "his ", "her "):
        if phrase.startswith(art):
            phrase = phrase[len(art):]
    if not phrase:
        return True
    return re.search(r"(?<![\w'])" + re.escape(phrase) + r"(s|es)?(?![\w])", _norm(text)) is not None


def presence_text(ch):
    p = ch.get("presence", "")
    return " ".join(v.get("text", "") for v in p) if isinstance(p, list) else p


def unshown_changes(data):
    """Things done out of the player's sight that change another room (a door opened,
    a locker unlocked by someone else's order) must change that room's text too: each
    such room needs a `details` entry whose `when` names the new state."""
    rooms, items, chars = data.get("rooms", {}), data.get("items", {}), data.get("characters", {})

    def conds(w):
        w = w if isinstance(w, list) else ([w] if w else [])
        return [c.lstrip("!") for part in w for c in part.split("|")]

    def room_of(t):
        if isinstance(t, list):
            t = t[0] if t else None
        for _ in range(10):
            if t in items:
                t = items[t].get("location")
            elif t in chars:
                t = chars[t].get("location")
            else:
                break
        return t if t in rooms else None

    sources = []
    for cid, ch in chars.items():
        for kind in ("topics", "shows"):
            for key, vs in ch.get(kind, {}).items():
                for v in (vs if isinstance(vs, list) else [vs]):
                    if isinstance(v, dict):
                        sources.append((f"{cid} {kind} {key}", ch.get("location"), v.get("effects", [])))
    for a in data.get("actions", []):
        sources.append((f"action {a.get('id')}", room_of(a.get("with") or a.get("target")), a.get("effects", [])))
    problems = []
    for where, here, effects in sources:
        for e in effects:
            kind, _, thing = e.partition(":")
            if kind not in ("open", "close", "set", "unset"):
                continue
            cond = f"open:{thing}" if kind in ("open", "close") else f"flag:{thing}"
            targets = {room_of(thing)} if kind in ("open", "close") else set()
            for rid, r in rooms.items():
                for ex in r.get("exits", {}).values():
                    if isinstance(ex, dict) and cond in conds(ex.get("when")):
                        targets.add(rid)
            for room in targets - {None, here}:
                if not any(cond in conds(d.get("when")) for d in rooms[room].get("details", [])):
                    problems.append(f"{where}: {e} changes {room}, whose text never says so")
    return sorted(set(problems))


def takeables_in_fixed_text(data):
    """A thing that can be taken must not be named in its room's fixed description,
    or the room goes on showing it after it is gone: name it in a `details` entry
    gated on `loc:ITEM:ROOM`. (A plural, such as "a row of lamps", is fine.)"""
    rooms, items, out = data.get("rooms", {}), data.get("items", {}), []
    for iid, it in items.items():
        room = it.get("location")
        if it.get("scenery") or it.get("coin") or room not in rooms:
            continue
        desc = rooms[room].get("description", "").lower()
        names = [it["name"].lower()] + [a.lower() for a in it.get("aliases", [])]
        for n in names:
            if n.endswith("s") and n[:-1] in names:
                continue                     # "a row of lamps": one taken leaves the rest
            if re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", desc):
                out.append(f"{room}: {iid} ({n!r})")
                break
    return out


def signpost_problems(data, commands):
    """Play the walkthrough and report every command that relies on a word the player
    has not been shown: things to examine or take must be named in the text of the
    room they are in, and ASK topics must come up in what that person has said (or be
    a thing the player has seen). Problems name a step and a command, never prose."""
    shipped = {k: v for k, v in data.items() if k != "test"}
    console = ScriptedConsole(commands)
    story = Story(shipped)
    game = Game(story, console, autosave=False)
    people = list(story.characters)
    said = {c: " ".join([story.characters[c].get("description", ""),
                         presence_text(story.characters[c])]) for c in people}
    mark = len(console.output)
    game.enter(game.state.room)
    room_text = "".join(console.output[mark:])
    all_text = room_text
    problems, step = [], 0
    while console.inputs and not game.finished:
        line = console.inputs.pop(0)
        cmd = parse(line, game.verb_map)
        room_before = game.state.room
        carried = " ".join(story.article_name(t) for t in game.gather("player"))
        here = room_text + " " + carried
        who = None
        if cmd and cmd.verb in ("ask", "talk", "show"):
            name = cmd.obj2 if cmd.verb == "show" else cmd.obj
            found = game.match(name or "", people)
            who = found[0] if len(found) == 1 else None
        if cmd and cmd.verb == "ask" and cmd.obj2:
            topic = cmd.obj2
            known = who and _mentioned(topic, said[who])
            thing = game.match(topic, list(story.items) + people) and _mentioned(topic, all_text)
            if not (known or thing):
                problems.append(f"step {step}: {line!r} (topic never raised)")
        elif cmd and (cmd.verb in SIGNPOSTED_VERBS or cmd.verb in story.verbs):
            for phrase in (cmd.obj, cmd.obj2):
                found = game.match(phrase or "", people)
                if len(found) == 1 and story.characters[found[0]].get("follows_when") \
                        and check(game.state, story.characters[found[0]]["follows_when"]) \
                        and found[0] in game.state.met:
                    continue                 # someone at the player's side all along
                if phrase and not _mentioned(phrase, here):
                    problems.append(f"step {step}: {line!r} ({phrase!r} not named in the room)")
        mark = len(console.output)
        game.handle(line)
        reply = "".join(console.output[mark:])
        all_text += " " + reply
        if who:
            said[who] += " " + reply
        room_text = reply if game.state.room != room_before else room_text + " " + reply
        step += 1
    return problems


def unnoted_places(data, commands):
    """Places that come onto the cab map, during the walkthrough, before any note in the
    notebook names them (by the map's name or one of its aliases). Ids only."""
    shipped = {k: v for k, v in data.items() if k != "test"}
    tr = shipped["case"]["travel"]
    allowed = set(data.get("test", {}).get("map_untold", []))
    console = ScriptedConsole(list(commands))
    game = Game(Story(shipped), console, autosave=False)
    known, out = set(game.known_places()), []
    while console.inputs and not game.finished:
        game.handle(console.inputs.pop(0))
        now = set(game.known_places())
        notes = " ".join(shipped["clues"][c]["text"] for c in game.state.clues).lower()
        for rid in sorted(now - known - allowed):
            p = tr["places"][rid]
            names = [p["name"]] + p.get("aliases", [])
            if not any(re.search(r"\b" + re.escape(n.lower()) + r"\b", notes) for n in names):
                out.append(rid)
        known = now
    return out


def unnamed_scenery(data):
    """Scenery is never listed, so the room (or something in it) must name it."""
    rooms, items, people = data["rooms"], data["items"], data.get("characters", {})

    def text_of(o):
        return " ".join([o.get("description", ""), presence_text(o)]
                        + [d["text"] for d in o.get("details", [])])
    out = []
    for iid, it in items.items():
        loc = it.get("location")
        if loc not in rooms or not it.get("scenery"):
            continue
        text = " ".join([text_of(rooms[loc])]
                        + [text_of(o) for k, o in items.items() if o.get("location") == loc and k != iid]
                        + [text_of(c) for c in people.values() if c.get("location") == loc])
        if not any(_mentioned(n, text) for n in [it["name"]] + it.get("aliases", [])):
            out.append(f"{loc}: {iid}")
    return out


_N = r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|twenty-five|\d{1,2})"
CLOCK_READING = re.compile(r"\d{1,2}:\d{2}|o'clock|\bo'c\b|\b(quarter|half|minutes?|" + _N + r")\s+"
                           r"(past|to|after|before)\s+" + _N + r"\b|\bstr(uck|ikes|iking)\b", re.I)


def undealt_times(data):
    """In a timeline case, every text that gives a clock time must deal a card
    (user, 2026-11-26), unless [test] untimed lists its path as a timetable,
    an appointment or the like. Returns the offending paths, never prose."""
    final = data.get("final", {})
    if final.get("type") != "timeline":
        return []
    dealers = card_clues(final)
    allowed = set(data.get("test", {}).get("untimed", []))
    out = []

    def walk(node, path):
        if isinstance(node, dict):
            clues = {v[5:] for vals in node.values() if isinstance(vals, list)
                     for v in vals if isinstance(v, str) and v.startswith("clue:")}
            for k in ("text", "description"):
                if (isinstance(node.get(k), str) and CLOCK_READING.search(node[k])
                        and not clues & set(dealers) and path not in allowed):
                    out.append(path)
            for k, v in node.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}.{i}")
    for part in ("rooms", "items", "characters", "events"):
        walk(data.get(part, {}), part)
    return out


HAS_TIME = re.compile(r"\b\d{1,2}:\d\d\b")


def standout_answers(data: dict) -> list[str]:
    """The right answer must not give itself away by its look (user, 2026-11-30: the
    right one was usually the longest, or the only one with times in it). In a case,
    the right answer may be the longest of its question in at most a third of the
    questions, and never by more than a quarter; if it gives a clock time or a figure,
    some wrong answer must too."""
    final = data.get("final", {})
    questions = [q for q in final.get("questions", []) if q["id"] in final.get("solution", {})]
    out, longest = [], 0
    for q in questions:
        right = final["solution"][q["id"]]
        labels = {o["id"]: o["label"] for o in q["options"]}
        if right not in labels or len(labels) < 2:
            continue
        mine = len(labels[right].split())
        theirs = max(len(v.split()) for k, v in labels.items() if k != right)
        if mine > theirs:
            longest += 1
        if mine > theirs * 1.25 + 1:
            out.append(f"{q['id']}: right answer {mine} words, longest wrong {theirs}")
        for pat, what in ((HAS_TIME, "a clock time"), (re.compile(r"\d"), "a figure")):
            if pat.search(labels[right]) and not any(
                    pat.search(v) for k, v in labels.items() if k != right):
                out.append(f"{q['id']}: only the right answer has {what}")
                break
    if longest > len(questions) // 3:
        out.append(f"right answer is the longest in {longest} of {len(questions)} questions")
    return out


class StoryTests(unittest.TestCase):
    def test_right_answers_do_not_stand_out(self):
        for d in build.source_dirs():
            data = build.load_source(d)
            with self.subTest(case=data["case"]["id"]):
                self.assertEqual(standout_answers(data), [])

    def test_unexplored_case_cannot_be_solved(self):
        """The player may accuse at any time (user, 2026-11-27), but the answers they
        have not yet found are not offered, so the right answer needs the evidence."""
        for d in build.source_dirs():
            data = build.load_source(d)
            if "final" not in data and data["case"].get("draft"):
                continue                     # a long case still being written
            with self.subTest(case=data["case"]["id"]):
                final = data["final"]
                self.assertFalse(final.get("when"), "accusation is gated")
                state = GameState.new(Story({k: v for k, v in data.items() if k != "test"}))
                offered = {q["id"]: {o["id"] for o in q["options"] if check(state, o.get("when"))}
                           for q in final["questions"]}
                self.assertFalse(all(v in offered[k] for k, v in final["solution"].items()))

    def test_timed_statements_deal_cards(self):
        for d in build.source_dirs():
            data = build.load_source(d)
            with self.subTest(case=data["case"]["id"]):
                self.assertEqual(undealt_times(data), [])

    def test_cylinder_parts_are_verbatim(self):
        """Every part of a questioned cylinder says exactly words found on the cylinder
        it was copied from (user, 2026-11-27: a part began with a 'to' no source had).
        Failures name the part id only."""
        def norm(t):
            return " ".join(re.sub(r"[^\w\s']", " ", t.lower()).split())
        for d in build.source_dirs():
            data = build.load_source(d)
            spec = data.get("final", {}).get("cylinder")
            if data.get("final", {}).get("type") != "cylinder":
                continue
            with self.subTest(case=data["case"]["id"]):
                parts = {p["id"]: p for c in spec["cylinders"].values() for p in c["parts"]}
                bad = []
                for pid, cid in spec["answer"].items():
                    words = norm(parts[pid].get("words", ""))
                    source = norm(" ".join(p.get("words", "")
                                           for p in spec["cylinders"][cid]["parts"]))
                    if words and words not in source:
                        bad.append(pid)
                self.assertEqual(bad, [])

    def test_clock_times_use_colons(self):
        """Times are written 9:05, never the period-style 9.5 or 9.05 (user's request)."""
        def strings(v):
            if isinstance(v, str):
                yield v
            elif isinstance(v, dict):
                for x in v.values():
                    yield from strings(x)
            elif isinstance(v, list):
                for x in v:
                    yield from strings(x)
        dotted = re.compile(r"(?<![\d.£])\b\d{1,2}\.\d{1,2}\b(?!\d)")
        for d in build.source_dirs():
            data = build.load_source(d)
            shipped = {k: v for k, v in data.items() if k != "test"}
            with self.subTest(case=data["case"]["id"]):
                self.assertEqual(sum(bool(dotted.search(s)) for s in strings(shipped)), 0)

    def test_scenery_is_named(self):
        for d in build.source_dirs():
            data = build.load_source(d)
            with self.subTest(case=data["case"]["id"]):
                self.assertEqual(unnamed_scenery(data), [])

    def test_walkthrough_words_are_signposted(self):
        for d in build.source_dirs():
            data = build.load_source(d)
            with self.subTest(case=data["case"]["id"]):
                walk = data.get("test", {}).get("walkthrough", [])
                self.assertEqual(signpost_problems(data, walk), [])

    def test_every_case_has_its_date(self):
        # The notebook shows the day the case is played under its title (user,
        # 2026-12-01: clues carry several dates and the day itself was unknown).
        import datetime
        for d in build.source_dirs():
            data = build.load_source(d)
            case = data["case"]
            if case.get("draft"):
                continue
            with self.subTest(case=case["id"]):
                m = re.fullmatch(r"(\w+day) (\d{1,2}) (\w+) (\d{4})", case.get("date", ""))
                self.assertIsNotNone(m, "case.date must read like 'Monday 14 May 1900'")
                day = datetime.datetime.strptime(" ".join(m.groups()[1:]), "%d %B %Y")
                self.assertEqual(day.strftime("%A"), m.group(1))
                self.assertEqual(day.year, case.get("year"))

    def test_map_places_are_in_the_notebook(self):
        # A place joins the cab map only when a note names it (user, 2026-12-01: places
        # were on the map with nothing in the notebook to say why). A place that a case
        # reveals on purpose (a chase's stations) is listed in [test] map_untold.
        for d in build.source_dirs():
            data = build.load_source(d)
            tr = data.get("case", {}).get("travel")
            walk = data.get("test", {}).get("walkthrough")
            if not tr or not walk:
                continue
            with self.subTest(case=data["case"]["id"]):
                self.assertEqual(unnoted_places(data, walk), [])

    def test_changes_made_elsewhere_show_in_the_room(self):
        for d in build.source_dirs():
            data = build.load_source(d)
            with self.subTest(case=data["case"]["id"]):
                self.assertEqual(unshown_changes(data), [])

    def test_takeable_things_are_not_in_fixed_room_text(self):
        for d in build.source_dirs():
            data = build.load_source(d)
            with self.subTest(case=data["case"]["id"]):
                self.assertEqual(takeables_in_fixed_text(data), [])

    def test_scenery_does_not_describe_something_else(self):
        from holmes.engine.story import Story
        from holmes.engine.text import ScriptedConsole
        d = [d for d in build.source_dirs() if d.name == "chess"][0]
        data = build.load_source(d)
        g = Game(Story({k: v for k, v in data.items() if k != "test"}), ScriptedConsole([]),
                 autosave=False)
        g.state.room = "street"
        mark = len(g.io.output)
        g.handle("examine fog")                    # an extra name of the railings
        said = " ".join(g.io.output[mark:])
        self.assertNotIn(data["items"]["railings"]["description"][:30], said)
        mark = len(g.io.output)
        g.handle("examine railings")
        self.assertIn(data["items"]["railings"]["description"][:30], " ".join(g.io.output[mark:]))

    def test_trial_adjournment_stays_in_the_hall(self):
        # user, 2026-12-02: at the luncheon adjournment an evening's closing-time event
        # (the prison shuts at eight) saw Watson out into the street, which read as failure
        d = [d for d in build.source_dirs() if d.name == "trial"][0]
        data = build.load_source(d)
        walk = data["test"]["walkthrough"]
        g = Game(Story({k: v for k, v in data.items() if k != "test"}),
                 ScriptedConsole(list(walk)), autosave=False)
        g.enter(g.state.room)
        while g.io.inputs and g.io.inputs[0] != "notebook":
            g.handle(g.io.inputs.pop(0))
        self.assertEqual(g.state.room, "bailey_hall")
        g.handle("south")
        g.handle("north")
        self.assertEqual(g.state.room, "bailey_hall", "the hall shut at the adjournment")

    def test_part_of_a_hyphened_name_reaches_the_thing(self):
        # user, 2026-12-02: EXAMINE TABLE in the Trial gave the passing-mention reply
        # for the "writing-table", which also holds a find
        d = [d for d in build.source_dirs() if d.name == "trial"][0]
        data = build.load_source(d)
        desc = data["items"]["writing_table"]["description"][:30]
        for line in ("examine table", "examine writing table", "examine writing-table"):
            g = Game(Story({k: v for k, v in data.items() if k != "test"}), ScriptedConsole([]),
                     autosave=False)
            g.state.room = "wilfrid_room"
            mark = len(g.io.output)
            g.handle(line)
            self.assertIn(desc, " ".join(g.io.output[mark:]), line)

    def test_ask_without_about(self):
        from holmes.engine.story import Story
        from holmes.engine.text import ScriptedConsole
        d = [d for d in build.source_dirs() if d.name == "bullion"][0]
        data = build.load_source(d)
        g = Game(Story({k: v for k, v in data.items() if k != "test"}), ScriptedConsole([]),
                 autosave=False)
        g.state.room = "footplate"                       # two people here
        g.handle("ask tidcombe what he found")          # a name, then the topic, no "about"
        self.assertIn("clue:fireman_story", ["clue:" + c for c in g.state.clues])
        g.handle("ask about the stop")                  # nobody named, two here: ask whom?
        self.assertTrue(g.failed)
        self.assertNotIn("driver_story", g.state.clues)
        g.handle("ask tidcombe")                         # a name and no topic
        self.assertTrue(g.failed)
        g.state.clues.remove("fireman_story")
        g.handle("ask tidcombe about what he found")    # "what i found", as he put it
        self.assertIn("fireman_story", g.state.clues)
        g.state.clues.remove("fireman_story")
        g.handle("ask tidcombe about what tidcombe found")
        self.assertIn("fireman_story", g.state.clues)

    def test_ask_topic_that_is_also_a_name(self):
        # A topic word that is also one of the speaker's names must still reach the topic.
        from holmes.engine.story import Story
        from holmes.engine.text import ScriptedConsole
        d = [d for d in build.source_dirs() if d.name == "seismo"][0]
        data = build.load_source(d)
        data = {k: v for k, v in data.items() if k != "test"}
        data["characters"]["ellery"]["aliases"].append("petrel")
        for line in ("ask about the petrel", "ask ellery petrel", "ask him petrel",
                     "ask him about the petrel"):
            g = Game(Story(data), ScriptedConsole([]), autosave=False)
            g.state.room = "fountain_quay"
            g.handle(line)
            self.assertIn("ellery", g.state.clues, line)

    def test_tell_needs_the_exact_answer(self):
        from holmes.engine.story import Story
        from holmes.engine.text import ScriptedConsole
        d = [d for d in build.source_dirs() if d.name == "poison"][0]
        data = build.load_source(d)
        # no shipped case uses TELL at present, so give the Inspector a table to test it
        data["characters"]["forrester"]["tells"] = {"amount": [
            {"aliases": ["three grains", "3 grains"], "text": "Very well.",
             "effects": ["set:search_ok"]}]}
        g = Game(Story({k: v for k, v in data.items() if k != "test"}), ScriptedConsole([]),
                 autosave=False)
        g.state.room = "hall"
        for wrong in ("tell forrester grains", "tell forrester two grains"):
            g.handle(wrong)
            self.assertTrue(g.failed)
            self.assertNotIn("search_ok", g.state.flags)
        g.handle("tell forrester it was 3 grains")
        self.assertIn("search_ok", g.state.flags)

    def test_deadline_is_never_baked_in(self):
        """A case with a deadline ([test.deadline]) must be winnable from its checkpoint
        with time to spare, and a too-late route must go back to the checkpoint, not to
        some point already too late (user, 2026-11-30: "how far back do you get sent?").
        Spec: after (the walkthrough command that starts the clock), counter, arrive (the
        room the right route reaches), spare (the counter there at least), late (commands
        played instead, from the checkpoint, that must end in a bad ending)."""
        for d in build.source_dirs():
            data = build.load_source(d)
            spec = data.get("test", {}).get("deadline")
            if not spec:
                continue
            with self.subTest(case=data["case"]["id"]):
                walk = data["test"]["walkthrough"]
                cut = walk.index(spec["after"]) + 1
                g = play(data, walk[:cut])
                self.assertTrue(g.state.checkpoint, "the clock starts without a checkpoint")
                start = dict(g.state.checkpoint["counters"])
                # the right route, played on from the checkpoint, arrives in time
                g = play(data, walk[:cut])
                for line in walk[cut:]:
                    g.handle(line)
                    if g.state.room == spec["arrive"]:
                        break
                self.assertEqual(g.state.room, spec["arrive"], "the right route never arrives")
                self.assertEqual(g.state.wrong, 0, "the right route is too late")
                self.assertGreaterEqual(g.state.counters[spec["counter"]], spec["spare"],
                                        "the right route arrives without time to spare")
                # a late route goes back to the checkpoint, clock and all
                g = play(data, walk[:cut] + spec["late"])
                self.assertEqual(g.state.wrong, 1, "the late route did not end badly")
                self.assertEqual(g.state.counters[spec["counter"]], start[spec["counter"]])
                self.assertEqual(g.state.room, g.state.checkpoint["room"])

    def test_timed_evenings_are_full(self):
        """A case whose clock should press ([test.pressure]) must keep the walkthrough's
        days full: at each command listed in `at` (where a day ends, as RETIRE), the
        counter must be at most `spare` (user, 2026-12-02: three evenings for the Trial
        and everything done on the first, with time to spare). The walkthrough finds
        every clue, so this means doing it all takes nearly all the time there is."""
        for d in build.source_dirs():
            data = build.load_source(d)
            spec = data.get("test", {}).get("pressure")
            if not spec:
                continue
            with self.subTest(case=data["case"]["id"]):
                walk = data["test"]["walkthrough"]
                g = Game(Story({k: v for k, v in data.items() if k != "test"}),
                         ScriptedConsole([]), autosave=False)
                g.io.inputs = list(walk)
                g.enter(g.state.room)
                ends = []
                while g.io.inputs and not g.finished:
                    line = g.io.inputs.pop(0)
                    if line == spec["at"]:
                        ends.append(g.state.counters[spec["counter"]])
                    g.handle(line)
                self.assertEqual(len(ends), len(spec["spare"]), "days ended")
                for i, (left, most) in enumerate(zip(ends, spec["spare"])):
                    self.assertLessEqual(left, most, f"day {i} ends with time to spare")
                    self.assertGreaterEqual(left, 0, f"day {i} runs out before it ends")

    def test_freed_witness_talks_however_told(self):
        """Once the setter lets the boy speak, talking to him or telling him so in any
        words that name the setter gets his account (user, 2026-11-30)."""
        d = [d for d in build.source_dirs() if d.name == "mint"][0]
        data = build.load_source(d)
        shipped = {k: v for k, v in data.items() if k != "test"}

        def game(freed):
            g = Game(Story(shipped), ScriptedConsole([]), autosave=False)
            g.state.room = "press_room"
            if freed:
                g.state.flags.add("bertie_free")
            return g
        for line in ("talk to bertie", "tell bertie about gedge", "tell bertie gedge says you can talk",
                     "tell bertie that mr gedge said he may speak", "tell bertie to tell me everything",
                     "tell bertie about gedge's permission to talk"):
            g = game(True)
            g.handle(line)
            self.assertIn("bertie_admits", g.state.clues, line)
            g = game(False)
            g.handle(line)
            self.assertNotIn("bertie_admits", g.state.clues, line)

    def test_sources_exist(self):
        self.assertTrue(build.source_dirs(), "no story sources found")

    def test_each_case(self):
        for d in build.source_dirs():
            data = build.load_source(d)
            cid = data["case"]["id"]
            with self.subTest(case=cid):
                self.assertEqual(validate(data), [], "validation errors (run python -m holmes.build)")

                shipped = build.DATA_DIR / f"{cid}.case"
                draft = data["case"].get("draft")
                if draft:
                    self.assertFalse(shipped.exists(), "a draft case is shipped")
                else:
                    self.assertTrue(shipped.exists(), "not built")
                    expected = {k: v for k, v in data.items() if k != "test"}
                    self.assertEqual(codec.decode(shipped.read_text(encoding="utf-8")), expected,
                                     "shipped data is stale (run python -m holmes.build)")

                tests = data.get("test", {})
                self.assertIn("walkthrough", tests, "no walkthrough")
                g = play(data, tests["walkthrough"])
                if draft:
                    # written so far: every clue must be findable along the way
                    missing = sorted(set(data["clues"]) - set(g.state.clues))
                    self.assertEqual(missing, [], "walkthrough leaves clues unfound")
                    continue
                self.assertTrue(g.state.solved, "walkthrough does not solve the case")
                self.assertEqual(g.state.wrong, 0)
                found = set(g.state.clues)
                # a case with noise that costs time cannot be done entire in its day: the
                # threads the walkthrough leaves are walked from the start in [test] noise
                # (each a list of commands from a fresh game), and must hit no misfire
                for walk in tests.get("noise", []):
                    found |= set(play(data, walk).state.clues)
                missing = sorted(set(data["clues"]) - found)
                self.assertEqual(missing, [], "walkthrough leaves clues unfound")

                if "wrong_path" in tests:
                    g = play(data, tests["wrong_path"])
                    self.assertFalse(g.state.solved)
                    self.assertEqual(g.state.wrong, 1, "wrong path did not reach a bad ending")


if __name__ == "__main__":
    unittest.main()
