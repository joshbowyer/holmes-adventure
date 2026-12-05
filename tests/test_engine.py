"""Engine unit tests against a tiny made-up fixture (no real story content)."""

import os
import tempfile
import unittest

os.environ.setdefault("HOLMES_SAVE_DIR", tempfile.mkdtemp(prefix="holmes-test-"))

from holmes.engine import codec
from holmes.engine.conditions import check
from holmes.engine.game import Game
from holmes.engine.hints import current_hint
from holmes.engine.parser import build_verb_map, parse
from holmes.engine.state import GameState
from holmes.engine.story import Story
from holmes.engine.text import ScriptedConsole, wrap
from holmes.validate import validate

FIXTURE = {
    "case": {"id": "fixture", "title": "Fixture", "start": "a", "intro": "Intro."},
    "verbs": {"pull": ["pull", "tug"]},
    "rooms": {
        "a": {"name": "Room A", "description": "A.", "exits": {"north": "b", "down": {"to": "c"}}},
        "b": {"name": "Room B", "description": "B.", "exits": {"south": "a"}},
        "c": {"name": "Cellar", "description": "C.", "dark_when": "!has:lamp",
              "exits": {"up": "a"}},
    },
    "items": {
        "lamp": {"name": "brass lamp", "aliases": ["lamp"], "location": "a", "description": "L."},
        "box": {"name": "box", "location": "a", "description": "Bx.", "container": True,
                "openable": True, "scenery": True},
        "key": {"name": "key", "location": "box", "description": "K.", "clue": "found_key"},
        "coin1": {"name": "penny", "location": "b", "description": "P.", "coin": True},
        "rope": {"name": "rope", "location": "c", "description": "R.", "scenery": True},
    },
    "characters": {
        "bob": {"name": "Bob", "location": "b", "description": "Bob.",
                "topics": {"key": [{"text": "Bob on key.", "effects": ["set:asked"]}]}},
    },
    "clues": {"found_key": {"text": "A key."}, "rope_pulled": {"text": "Pulled."}},
    "actions": [
        {"verb": "pull", "target": "rope", "text": "Pulled.", "effects": ["clue:rope_pulled"]},
    ],
    "hints": [
        {"id": "h1", "done": "clue:found_key", "texts": ["one", "two"]},
        {"id": "h2", "when": "clue:found_key", "done": "flag:asked", "texts": ["three"]},
    ],
    "final": {
        "type": "accuse", "when": "clue:found_key",
        "questions": [{"id": "who", "prompt": "Who?",
                       "options": [{"id": "bob", "label": "Bob"}, {"id": "nob", "label": "Nob"}]}],
        "solution": {"who": "bob"}, "good": "win", "default_wrong": "lose",
    },
    "endings": {"win": {"text": "Won."}, "lose": {"text": "Lost."}},
}


def new_game(inputs=()):
    import copy
    story = Story(copy.deepcopy(FIXTURE))
    con = ScriptedConsole(inputs)
    return Game(story, con, autosave=False), con


class ParserTests(unittest.TestCase):
    vm = build_verb_map({"pull": ["tug"]})

    def p(self, line):
        c = parse(line, self.vm)
        return (c.verb, c.obj, c.prep, c.obj2)

    def test_directions(self):
        self.assertEqual(self.p("n"), ("go", "north", "", ""))
        self.assertEqual(self.p("go down"), ("go", "down", "", ""))
        self.assertEqual(self.p("look north"), ("go", "north", "", ""))

    def test_phrases_and_articles(self):
        self.assertEqual(self.p("pick up the brass lamp"), ("take", "brass lamp", "", ""))
        self.assertEqual(self.p("look at the box"), ("examine", "box", "", ""))
        self.assertEqual(self.p("x box"), ("examine", "box", "", ""))
        self.assertEqual(self.p("talk to bob"), ("talk", "bob", "", ""))
        self.assertEqual(self.p("consult holmes"), ("hint", "", "", ""))

    def test_prepositions(self):
        self.assertEqual(self.p("ask mrs hudson about the cake"),
                         ("ask", "mrs hudson", "about", "cake"))
        self.assertEqual(self.p("show the key to bob"), ("show", "key", "to", "bob"))
        self.assertEqual(self.p("use key on box"), ("use", "key", "on", "box"))
        self.assertEqual(self.p("look under the sofa"), ("examine", "sofa", "", ""))

    def test_story_verbs_and_unknown(self):
        self.assertEqual(self.p("tug rope"), ("pull", "rope", "", ""))
        self.assertIsNone(parse("frobnicate it", self.vm).verb)
        self.assertIsNone(parse("   ", self.vm))


class TextTests(unittest.TestCase):
    def test_wrap_ignores_ansi_and_keeps_verbatim(self):
        out = wrap("\x1b[1mword\x1b[0m " * 30, 40)
        self.assertTrue(all(len(l.replace("\x1b[1m", "").replace("\x1b[0m", "")) <= 40
                            for l in out.split("\n")))
        self.assertEqual(wrap("| a   b\n| c", 40), "a   b\nc")


class CodecTests(unittest.TestCase):
    def test_roundtrip_and_unreadable(self):
        obj = {"secret": "the butler", "n": [1, 2]}
        enc = codec.encode(obj)
        self.assertNotIn("butler", enc)
        self.assertEqual(codec.decode(enc), obj)

    def test_state_roundtrip(self):
        g, _ = new_game()
        g.state.flags.add("x")
        d = codec.decode(codec.encode(g.state.to_dict()))
        self.assertEqual(GameState.from_dict(d), g.state)


class GameTests(unittest.TestCase):
    def test_fixture_is_valid(self):
        self.assertEqual(validate(FIXTURE), [])

    def test_validator_catches_typos(self):
        import copy
        bad = copy.deepcopy(FIXTURE)
        bad["rooms"]["a"]["exits"]["east"] = "nowhere_room"
        bad["hints"][0]["done"] = "flag:never_set"
        errs = validate(bad)
        self.assertTrue(any("unknown room" in e for e in errs))
        self.assertTrue(any("never set" in e for e in errs))

    def test_movement_and_blocked(self):
        g, con = new_game()
        g.handle("n")
        self.assertEqual(g.state.room, "b")
        g.handle("east")
        self.assertEqual(g.state.room, "b")
        g.handle("go room a")
        self.assertEqual(g.state.room, "a")

    def test_container_take_and_clue(self):
        g, _ = new_game()
        g.handle("take key")
        self.assertNotEqual(g.state.loc("key"), "player")   # box is shut
        g.handle("open box")
        g.handle("take key")
        self.assertEqual(g.state.loc("key"), "player")
        g.handle("examine key")
        self.assertEqual(g.state.clues, ["found_key"])

    def test_dark_room(self):
        g, _ = new_game()
        g.handle("down")
        g.handle("pull rope")
        self.assertNotIn("rope_pulled", g.state.clues)       # cannot see it
        g.handle("up")
        g.handle("take lamp")
        g.handle("down")
        g.handle("tug rope")
        self.assertIn("rope_pulled", g.state.clues)

    def test_coins_and_state_aware_hints(self):
        g, con = new_game(["y", "y"])
        self.assertEqual(current_hint(g)["id"], "h1")
        g.handle("hint")
        self.assertEqual(g.state.coins, 0)                   # broke: nothing bought
        g.handle("n")
        g.handle("take penny")
        self.assertEqual((g.state.coins, g.state.coins_found), (1, 1))
        g.state.clues.append("found_key")                     # h1 now done: skip it
        self.assertEqual(current_hint(g)["id"], "h2")
        g.handle("hint")
        self.assertEqual((g.state.coins, g.state.hint_levels), (0, {"h2": 1}))
        g.handle("ask bob about key")
        self.assertIsNone(current_hint(g))

    def test_hint_parts_name_only_what_is_left(self):
        from holmes.engine.hints import tiers
        g, _ = new_game()
        h = {"id": "p", "texts": ["gentle"], "parts": [
            {"done": "clue:found_key", "text": "FIND KEY."},
            {"done": "clue:rope_pulled", "text": "PULL ROPE."}]}
        self.assertEqual(tiers(g, h), ["gentle", '"FIND KEY. PULL ROPE."'])
        g.state.clues.append("found_key")
        self.assertEqual(tiers(g, h)[-1], '"PULL ROPE."')

    def test_pronouns_reach_the_person_here(self):
        g, _ = new_game()
        g.handle("n")
        g.handle("ask him about key")
        self.assertIn("asked", g.state.flags)
        self.assertIn("bob", g.state.met)

    def test_names_are_read_as_typed(self):
        """'No. 7' in a name is what the player gets by typing 'no. 7' or 'no 7'."""
        import copy
        data = copy.deepcopy(FIXTURE)
        data["items"]["key"]["aliases"] = ["No. 7 key"]
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("open box")
        g.handle("take no. 7 key")
        self.assertEqual(g.state.loc("key"), "player")

    def test_withheld_evidence_stays_in_the_pocket(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        data["items"]["key"]["withhold"] = True
        data["characters"]["bob"]["shows"] = {"key": [{"text": "Bob gasps."}]}
        self.assertTrue(any("never plays" in e for e in validate(data)))
        data["characters"]["bob"]["shows"] = {}
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        for cmd in ("open box", "take key", "n"):
            g.handle(cmd)
        turns = g.state.turns
        mark = len(g.io.output)
        g.handle("show key to bob")
        said = "".join(g.io.output[mark:])
        self.assertIn("the key", said)
        self.assertNotIn("glances at it", said)
        self.assertEqual(g.state.turns, turns)                  # costs no turn
        g.story.characters["bob"]["confidant"] = True
        mark = len(g.io.output)
        g.handle("show key to bob")
        self.assertIn("glances at it", "".join(g.io.output[mark:]))

    def test_cheat_word_grants_a_free_coin(self):
        g, _ = new_game()
        g.handle("Persian Slipper")
        g.handle("persianslipper")
        self.assertEqual((g.state.coins, g.state.coins_found, g.state.turns), (2, 0, 0))

    def test_counters_ticks_wait_and_status(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        data["case"].update({
            "counters": {"oil": 3, "tide": 0},
            "every_turn": [
                {"when": "has:lamp", "effects": ["add:oil:-1"]},
                {"effects": ["add:tide:1"]},
                {"when": "eq:oil:0", "text": "The lamp dies.", "effects": ["setn:oil:-1"]},
            ],
            "status": [{"when": "has:lamp", "text": "[Oil: {oil}]"}],
            "wait_turns": 5,
        })
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("notebook")                                  # untimed
        self.assertEqual(g.state.counters["tide"], 0)
        for failed in ("examine unicorn", "east", "take", "pull box", "ask bob about cheese"):
            g.handle(failed)                                  # came to nothing: free
        self.assertEqual((g.state.counters["tide"], g.state.turns), (0, 1))
        g.handle("take lamp")
        self.assertEqual(g.state.counters, {"oil": 2, "tide": 1})
        self.assertEqual(g.status_text(), "[Oil: 2]")
        g.handle("wait")                                      # stops when the lamp dies
        self.assertEqual(g.state.counters, {"oil": -1, "tide": 3})
        self.assertTrue(check(g.state, ["lt:oil:0", "ge:tide:3", "!eq:tide:4"]))
        bad = copy.deepcopy(data)
        bad["case"]["every_turn"][0]["effects"] = ["add:fuel:-1"]
        self.assertTrue(any("unknown counter" in e for e in validate(bad)))

    def test_timeline_board_and_final(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        data["final"].update({"type": "timeline", "when": ["clue:found_key", "clue:rope_pulled"],
                              "timeline": {"cards": {"rope_pulled": "Rope.", "found_key": "Key."},
                                           "order": ["rope_pulled", "found_key"],
                                           "wrong_ending": "lose"}})
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.state.clues += ["found_key", "rope_pulled"]          # dealt as A (key), B (rope)
        g.handle("arrange c")
        self.assertEqual((g.state.arrangement, g.state.turns), ([], 0))   # no such card: free
        g.handle("arrange a b")
        self.assertEqual(g.state.arrangement, ["found_key", "rope_pulled"])
        g.io.inputs += ["", "1", "y", ""]                       # stand by A B: wrong order
        g.handle("accuse")
        self.assertEqual((g.state.wrong, g.state.solved), (1, False))
        g.io.inputs += ["ba", "", "1", "y"]                     # re-order at the accusation
        g.handle("accuse")
        self.assertTrue(g.state.solved)

    def test_incomplete_timeline_and_met_options(self):
        import copy
        from holmes.engine.conditions import check
        data = copy.deepcopy(FIXTURE)
        del data["final"]["when"]
        data["final"]["questions"][0]["options"][0]["when"] = "met:bob"
        data["final"].update({"type": "timeline",
                              "timeline": {"cards": {"rope_pulled": "Rope.",
                                                     "k": {"event": "Key", "says": {"found_key": "now"}}},
                                           "order": ["rope_pulled", "k"],
                                           "wrong_ending": "lose", "incomplete_ending": "gaps"}})
        data["endings"]["gaps"] = {"text": "Gaps."}
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        self.assertFalse(check(g.state, "met:bob"))
        g.io.inputs += ["", "1", "y", ""]                 # nothing found: may still accuse
        g.handle("accuse")
        self.assertEqual(g.state.wrong, 1)               # only Nob was offered
        g.handle("n")
        g.handle("ask bob about key")
        self.assertTrue(check(g.state, "met:bob"))
        g.state.clues.append("found_key")                 # one card of two, in order
        mark = len(g.io.output)
        g.io.inputs += ["a", "", "bob", "y", ""]
        g.handle("accuse")
        self.assertIn("Gaps.", "".join(g.io.output[mark:]))
        self.assertEqual((g.state.wrong, g.state.solved), (2, False))

    def test_seating_plan_and_final(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        del data["final"]["when"]
        data["final"].update({"type": "seating", "seating": {
            "places": [{"id": "1", "label": "Top."}, {"id": "2", "label": "Left."},
                       {"id": "3", "label": "Right."}],
            "people": {"host": {"name": "Host", "fixed": "1"},
                       "bob": {"name": "Bob", "when": "met:bob"},
                       "ann": {"name": "Ann Lee", "aliases": ["lee"]}},
            "answer": {"1": "host", "2": "ann", "3": "bob"},
            "wrong_ending": "lose", "incomplete_ending": "gaps"}})
        data["endings"]["gaps"] = {"text": "Gaps."}
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("seat bob at 3")                          # not known yet: refused, free
        self.assertEqual((g.state.seating, g.state.turns), ({}, 0))
        g.handle("seat host at 2")                         # fixed: refused
        g.handle("seat lee at 3")
        g.handle("seat ann lee 2")                         # moves her
        self.assertEqual(g.state.seating, {"2": "ann"})
        mark = len(g.io.output)
        g.io.inputs += ["", "bob", "y", ""]               # Bob unknown: incomplete
        g.handle("accuse")
        self.assertIn("Gaps.", "".join(g.io.output[mark:]))
        g.state.met.add("bob")
        g.io.inputs += ["seat bob 2", "seat ann 3", "", "bob", "y", ""]   # wrong plan
        g.handle("accuse")
        self.assertEqual((g.state.wrong, g.state.solved), (2, False))
        g.io.inputs += ["seat ann 2", "seat bob 3", "", "bob", "y"]
        g.handle("accuse")
        self.assertTrue(g.state.solved)

    def test_container_contents_hidden_until_searched(self):
        """A coin in a jug can't be taken by guessing it is there (user, 2026-11-27)."""
        import copy
        data = copy.deepcopy(FIXTURE)
        data["items"]["jug"] = {"name": "jug", "location": "b", "description": "J.",
                                "scenery": True, "container": True}
        data["items"]["coin1"]["location"] = "jug"
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("n")
        g.handle("take penny")
        self.assertEqual((g.state.coins, g.state.turns), (0, 1))   # refused, no time
        g.handle("examine jug")
        g.handle("take penny")
        self.assertEqual(g.state.coins, 1)
        self.assertEqual(GameState.from_dict(g.state.to_dict()).searched, {"jug"})

    def test_morse_tapes_and_final(self):
        import copy
        from holmes.puzzles.morse import literal, render
        split = {"dot": 1, "dash": 3, "gap": 1, "letter": 3, "word": 7, "split": ["C"]}
        self.assertEqual(literal("CAT", split), "NNAT")
        self.assertEqual("".join(render("ET", {"dot": 1, "dash": 4, "gap": 1, "letter": 2,
                                               "word": 5})), "=  ====")
        data = copy.deepcopy(FIXTURE)
        del data["final"]["when"]
        data["final"].update({"type": "morse", "morse": {
            "codebook_when": "clue:found_key",
            "fists": {"plain": {"dot": 1, "dash": 3, "gap": 1, "letter": 3, "word": 7},
                      "odd": split},
            "passages": {
                "p1": {"deal": "found_key", "label": "First.", "text": "SOS", "fist": "plain",
                       "sender": "bob"},
                "p2": {"deal": "found_key", "label": "Second.", "text": "CAT", "fist": "odd",
                       "clue": "rope_pulled"},
            },
            "senders": {"bob": {"name": "Bob"}, "ann": {"name": "Ann Lee", "when": "met:bob"}},
            "answer": {"p2": "ann"},
            "wrong_ending": "lose", "incomplete_ending": "gaps"}})
        data["endings"]["gaps"] = {"text": "Gaps."}
        data["actions"] = []
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("open box")
        mark = len(g.io.output)
        g.handle("examine key")                              # the item that deals the tapes
        self.assertIn("=== =   === =", "".join(g.io.output[mark:]))   # shows their marks
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("codebook")                                 # no alphabet yet: refused
        self.assertTrue(g.failed)
        g.state.clues.append("found_key")
        g.handle("tape b")
        self.assertIn("=== =   === =", "".join(g.io.output))   # the split C
        g.handle("decode b as dog")
        self.assertEqual(g.state.decoded, [])
        g.handle("decode b as nnat")                         # the literal reading will do
        self.assertEqual((g.state.decoded, g.state.clues[-1]), (["p2"], "rope_pulled"))
        g.handle("attribute a to ann")                       # known sender: refused
        g.handle("attribute b to ann")                       # Ann not known yet
        self.assertEqual(g.state.attribution, {})
        g.handle("attribute b to bob")
        g.io.inputs += ["", "bob", "y", ""]                 # wrong sender
        g.handle("accuse")
        self.assertEqual(g.state.wrong, 1)
        g.state.met.add("bob")
        g.io.inputs += ["attribute b to lee", "", "bob", "y"]
        g.handle("accuse")
        self.assertTrue(g.state.solved)

    def test_cylinder_play_and_final(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        del data["final"]["when"]
        data["final"].update({"type": "cylinder", "cylinder": {
            "play_when": "at:b", "play_refused": "No machine.",
            "sounds": {"v": {"name": "a voice", "freq": 100, "voice": True},
                       "f": {"name": "a fork", "freq": 400},
                       "t": {"name": "a tick", "rate": 60}},
            "cylinders": {
                "q": {"deal": "found_key", "label": "Questioned.",
                      "parts": [{"id": "q1", "voice": "v", "words": "Hello there.",
                                 "true_speed": 200, "sounds": ["f"]},
                                {"id": "q2", "voice": "v", "words": "Goodbye.",
                                 "true_speed": 150}],
                      "background": [{"sound": "t", "true_speed": 150, "clue": "rope_pulled"}]},
                "s": {"deal": "found_key", "label": "Source.",
                      "parts": [{"id": "s1", "voice": "v", "words": "Hello there. Goodbye.",
                                 "true_speed": 160}]},
            },
            "answer": {"q1": "s", "q2": "s"},
            "wrong_ending": "lose", "incomplete_ending": "gaps"}})
        data["endings"]["gaps"] = {"text": "Gaps."}
        data["actions"] = []
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("open box")
        g.handle("take key")                                 # holding it is enough
        self.assertIn("found_key", g.state.clues)
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.state.clues.append("found_key")
        g.handle("play a at 150")                            # not at the machine
        self.assertTrue(g.failed)
        g.state.room = "b"
        g.handle("play a at 300")                            # out of the governor's range
        self.assertTrue(g.failed)
        mark = len(g.io.output)
        g.handle("play a at 150")
        out = " ".join("".join(g.io.output[mark:]).split())
        self.assertIn("a fork, about 300 vibrations", out)   # 400 x 150/200
        self.assertIn("A tick, 60 to the minute", out)        # background true at 150
        self.assertIn('natural (about 100 vibrations a second): "Goodbye."', out)
        self.assertIn("rope_pulled", g.state.clues)          # clue for hearing it true
        mark = len(g.io.output)
        g.handle("play a at 60")                             # far too slow: no words
        self.assertNotIn("Hello there", "".join(g.io.output[mark:]))
        g.handle("source 1 from a")                          # not from itself
        self.assertEqual(g.state.attribution, {})
        g.handle("source 1 from b")
        self.assertEqual(g.state.attribution, {"q1": "s"})
        g.io.inputs += [""]                                  # part 2 unsettled: Enter stops
        g.handle("accuse")
        self.assertFalse(g.state.solved)
        self.assertEqual(g.io.inputs, [])
        g.io.inputs += ["source 2 from b", "", "bob", "y"]
        g.handle("accuse")
        self.assertTrue(g.state.solved)

    def test_shadows_dating_and_final(self):
        import copy
        from holmes.puzzles.shadows import minutes
        self.assertEqual(minutes("3:05"), minutes("3 05"))
        self.assertEqual(minutes("305"), 15 * 60 + 5)
        data = copy.deepcopy(FIXTURE)
        del data["final"]["when"]
        data["final"].update({"type": "shadows", "shadows": {
            "plates": {"p1": {"deal": "found_key", "label": "The lawn.", "noted": "3:10"},
                       "p2": {"deal": "found_key", "label": "The river.", "noted": "4:30"},
                       "p3": {"deal": "rope_pulled", "label": "The cellar.", "noted": "5:00"}},
            "answer": {"p1": "2:50", "p2": "another day", "p3": "5:20"},
            "tolerance": 7, "wrong_ending": "lose", "incomplete_ending": "gaps"}})
        data["endings"]["gaps"] = {"text": "Gaps."}
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("date a at 3:00")
        self.assertTrue(g.failed)                             # no plates yet
        g.state.clues.append("found_key")
        g.handle("date a at 2:55")
        g.handle("date b another day")
        self.assertEqual(g.state.attribution, {"p1": "2:55", "p2": "another day"})
        g.io.inputs += ["", "bob", "y", ""]                   # right so far, p3 never found
        g.handle("accuse")
        self.assertIn("Gaps.", "".join(g.io.output))
        self.assertFalse(g.state.solved)
        g.handle("date a at 3:10")                            # the book's time: 20 minutes out
        g.io.inputs += ["", "bob", "y", ""]
        mark = len(g.io.output)
        g.handle("accuse")
        self.assertIn("Lost.", "".join(g.io.output[mark:]))
        g.state.clues.append("rope_pulled")
        g.io.inputs += ["date a at 2:46", "date c at 5:25", "", "bob", "y"]
        g.handle("accuse")
        self.assertTrue(g.state.solved)

    def test_compartments_plan_and_final(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        del data["final"]["when"]
        data["final"].update({"type": "compartments", "compartments": {
            "leg": "A to B",
            "places": [{"id": "1", "label": "first"}, {"id": "2", "label": "second"}],
            "people": {"me": {"name": "Myself", "fixed": "1"},
                       "ann": {"name": "Ann Smith", "aliases": ["ann"]},
                       "bob": {"name": "Bob Jones", "aliases": ["bob"], "when": "clue:found_key"}},
            "answer": {"me": "1", "ann": "1", "bob": "2"},
            "wrong_ending": "lose", "incomplete_ending": "gaps"}})
        data["endings"]["gaps"] = {"text": "Gaps."}
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("place bob in 2")
        self.assertTrue(g.failed)                             # not known yet
        g.handle("place ann in 1")
        self.assertEqual(g.state.attribution, {"ann": "1"})
        g.handle("place myself in 2")
        self.assertTrue(g.failed)                             # fixed
        g.io.inputs += ["", "bob", "y", ""]                   # bob never found
        g.handle("accuse")
        self.assertIn("Gaps.", "".join(g.io.output))
        g.state.clues.append("found_key")
        g.handle("place bob in 1")                            # two may share a compartment
        g.io.inputs += ["", "bob", "y", ""]
        mark = len(g.io.output)
        g.handle("accuse")
        self.assertIn("Lost.", "".join(g.io.output[mark:]))
        g.io.inputs += ["place bob in 2", "", "bob", "y"]
        g.handle("accuse")
        self.assertTrue(g.state.solved)

    def test_old_save_learns_of_new_things(self):
        g, _ = new_game([])
        saved = g.state.to_dict()
        some = next(iter(saved["locations"]))
        where = saved["locations"].pop(some)               # as if added after the save
        g2 = Game(g.story, ScriptedConsole([]), GameState.from_dict(saved), autosave=False)
        self.assertEqual(g2.state.loc(some), where)

    def test_cipher_reading_and_final(self):
        import copy
        from holmes.puzzles.cipher import read
        key = "ABCDEFGH" * 8
        board = ["k.......", "........", "...p....", "........",
                 "........", "........", "........", "K......q"]
        self.assertEqual(read(board, key, False), "ADH")      # top row first, left to right
        self.assertEqual(read(board, key, True), "AEH")       # from Black's side
        data = copy.deepcopy(FIXTURE)
        del data["final"]["when"]
        data["final"].update({"type": "cipher", "cipher": {
            "problems": {
                "p1": {"deal": "found_key", "label": "No. 1", "stipulation": "White to play",
                       "board": board, "text": "a dh", "key": "k", "turned": False,
                       "clue": "rope_pulled"},
                "p2": {"deal": "found_key", "label": "No. 2", "stipulation": "Black to play",
                       "board": [r.replace("q", "?") for r in board], "text": "eh",
                       "key": "k", "turned": True}},
            "keys": {"k": {"deal": "found_key", "label": "The key.", "letters": key,
                           "grid": "?" + key[1:]}},
            "incomplete_ending": "gaps"}})
        data["endings"]["gaps"] = {"text": "Gaps."}
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("decode a as adh")
        self.assertTrue(g.failed)                             # nothing found yet
        g.state.clues.append("found_key")
        g.handle("keys")
        self.assertFalse(g.failed)
        g.handle("decode a as abc")                           # wrong, though the right length
        self.assertTrue(g.failed)
        g.handle("decode a as a d h")
        self.assertEqual(g.state.decoded, ["p1"])
        self.assertIn("rope_pulled", g.state.clues)
        g.io.inputs += ["bob", "y", ""]                       # p2 not yet read
        g.handle("accuse")
        self.assertIn("Gaps.", "".join(g.io.output))
        g.handle("decode b as aeh")                           # the smudged man read as black
        self.assertTrue(g.failed)
        g.handle("decode b as eh")
        g.io.inputs += ["bob", "y"]
        g.handle("accuse")
        self.assertTrue(g.state.solved)

    def test_timer_runs_down_with_the_clock(self):
        # user, 2026-12-02: a wire "in ten minutes" counted commands, not minutes
        import copy
        data = copy.deepcopy(FIXTURE)
        data["case"]["counters"] = {"left": 100, "t": 25, "idle": 0}
        data["case"]["clock"] = {"counter": "left", "costs": {"examine": 10}, "default": 1,
                                 "timers": ["t", "idle"]}
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("examine lamp")
        self.assertEqual((g.state.counters["left"], g.state.counters["t"]), (90, 15))
        g.handle("examine lamp")
        g.handle("examine lamp")
        self.assertEqual((g.state.counters["t"], g.state.counters["idle"]), (0, 0))

    def test_ask_to_and_tell_about_reach_the_topic(self):
        # user, 2026-12-02: ASK THE SERGEANT TO WIRE ABOUT BATH said "Ask whom?", and
        # TELL THE SERGEANT ABOUT BATH was turned away
        for line in ("ask bob to tell me about the key", "ask bob to find the key", "tell bob about the key"):
            g, _ = new_game()
            g.state.room = "b"
            g.handle(line)
            self.assertIn("asked", g.state.flags, line)

    def test_exit_named_alone_goes_that_way(self):
        # user, 2026-12-02: "back" was listed as a way on, but only GO BACK worked
        import copy
        data = copy.deepcopy(FIXTURE)
        data["rooms"]["a"]["exits"]["back"] = {"to": "b", "aliases": ["back stair"]}
        for line in ("back", "back stair", "Back Stair."):
            g = Game(Story(copy.deepcopy(data)), ScriptedConsole([]), autosave=False)
            g.handle(line)
            self.assertEqual(g.state.room, "b", line)
        g = Game(Story(copy.deepcopy(data)), ScriptedConsole([]), autosave=False)
        g.handle("frobnicate")
        self.assertEqual(g.state.room, "a")

    def test_bouquets_read_by_any_book_found(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        data["case"]["posies"] = {
            "books": {
                "plain": {"deal": "found_key", "name": "The Plain Book", "aliases": ["plain"],
                          "entries": [
                              {"names": ["Rose"], "meaning": "Love", "keys": ["love"],
                               "flowers": ["rose"]},
                              {"names": ["Mountain Ash", "Rowan"], "meaning": "With me you are safe",
                               "keys": ["safe"], "flowers": ["rowan"]},
                              {"names": ["Daisy"], "meaning": "Innocence"}]},
                "odd": {"deal": "rope_pulled", "name": "The Odd Book", "aliases": ["odd"],
                        "entries": [{"names": ["Rose"], "meaning": "Beware", "keys": ["beware"],
                                     "flowers": ["rose"]}]}},
            "bouquets": {
                "one": {"deal": "found_key", "label": "Monday", "ribbon": "bow left",
                        "flowers": [{"id": "rose", "text": "a rose"},
                                    {"id": "rowan", "text": "rowan", "when": "clue:rope_pulled",
                                     "unknown": "a blot"}],
                        "readings": {"plain": "Love: with me you are safe", "odd": "Beware"},
                        "clues": {"odd": "rope_pulled"}}}}
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("bouquets")
        self.assertTrue(g.failed)                             # nothing set down yet
        g.add_clue("found_key")
        g.handle("bouquets")
        self.assertIn("a blot", "".join(g.io.output))
        g.handle("decode a by plain as love safe")
        self.assertTrue(g.failed)                             # the rowan is still a blot
        g.state.clues.append("rope_pulled")
        g.handle("look up rowan in the plain book")
        self.assertIn("With me you are safe", "".join(g.io.output))
        g.handle("decode a by plain as safe love")            # out of order
        self.assertTrue(g.failed)
        g.handle("decode a by the plain book as I love you and you are safe")
        self.assertEqual(g.state.decoded, ["one:plain"])
        g.handle("decode a by unknown as beware")             # no such book
        self.assertTrue(g.failed)
        g.handle("decode a with odd as beware")               # rowan is not in it: passed over
        self.assertFalse(g.failed)
        self.assertEqual(g.state.decoded, ["one:plain", "one:odd"])
        g.handle("handbook odd")
        self.assertFalse(g.failed)
        g.handle("look up")                                   # alone, it still looks upward
        self.assertEqual(parse("look up", build_verb_map()).verb, "go")

    def _track_data(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        data["final"] = {
            "type": "track",
            "questions": [{"id": "who", "prompt": "Who?",
                           "options": [{"id": "bob", "label": "Bob", "when": "clue:rope_pulled"},
                                       {"id": "nob", "label": "Nob"}]}],
            "solution": {"who": "bob"}, "good": "win", "default_wrong": "lose",
            "wrong_track": {"ending": "astray"},
            "track": {"cols": "ABC", "rows": 2,
                      "marks": {"A1": {"short": "Start", "name": "the start"}},
                      "craft": {"kite": {"name": "Kite", "mark": "K"},
                                "hawk": {"name": "Hawk", "mark": "W", "when": "clue:found_key"}},
                      "hours": [{"id": "4", "label": "4 p.m.", "aliases": ["four"]},
                                {"id": "5", "label": "5 p.m."}],
                      "answer": {"kite:4": "B1", "kite:5": "C1", "hawk:4": "A2", "hawk:5": "B2"},
                      "wrong_ending": "lose", "incomplete_ending": "lose"}}
        data["endings"]["astray"] = {"text": "Astray."}
        return data

    def test_track_plotting(self):
        data = self._track_data()
        self.assertEqual(validate(data), [])
        g = Game(Story(data), ScriptedConsole([]), autosave=False)
        g.handle("plot hawk 4 at a2")
        self.assertTrue(g.failed)                             # not known of yet
        g.handle("plot kite at four o'clock in b1")
        g.handle("plot the kite 5 c1")
        self.assertEqual(g.state.attribution, {"kite:4": "B1", "kite:5": "C1"})
        g.handle("plot kite 6 at a1")
        self.assertTrue(g.failed)                             # no such hour
        g.handle("unplot kite 5")
        self.assertEqual(g.state.attribution, {"kite:4": "B1"})
        g.handle("chart")
        self.assertIn("K4", "".join(g.io.output))

    def test_wrong_chart_names_the_craft(self):
        # user, 2026-12-05: a wrong chart said nothing of where it went wrong
        data = self._track_data()
        data["final"]["track"]["wrong_note"] = "[Wrong: {names}.]"
        g = Game(Story(data), ScriptedConsole(["", "1", "y", ""]), autosave=False)
        g.state.clues += ["found_key", "rope_pulled"]
        g.state.attribution.update({"kite:4": "C1", "kite:5": "C1", "hawk:4": "A2", "hawk:5": "B2"})
        g.handle("accuse")
        out = "".join(g.io.output)
        self.assertIn("[Wrong: Kite.]", out)
        self.assertEqual(g.state.wrong, 1)

    def test_wrong_track_begins_the_case_again(self):
        # user, 2026-12-02: wrong without the evidence for the right answer → from the start
        data = self._track_data()
        g = Game(Story(data), ScriptedConsole(["plot kite 4 at b1", "plot kite 5 at c1", "",
                                                "1", "y", ""]), autosave=False)
        g.handle("north")
        g.add_clue("found_key")                               # hawk known, rope not pulled
        g.state.attribution.update({"hawk:4": "A2", "hawk:5": "B2"})
        g.handle("accuse")                                    # Nob, the only choice offered
        self.assertEqual((g.state.wrong, g.state.room, g.state.clues), (1, "a", []))
        self.assertIn("Astray.", "".join(g.io.output))
        # with the evidence in hand, a wrong answer is an ordinary wrong ending
        g = Game(Story(data), ScriptedConsole(["", "2", "y", ""]), autosave=False)
        g.state.clues += ["found_key", "rope_pulled"]
        g.state.attribution.update({"kite:4": "B1", "kite:5": "C1", "hawk:4": "A2", "hawk:5": "B2"})
        g.handle("north")
        g.handle("accuse")
        self.assertEqual((g.state.wrong, g.state.room), (1, "b"))
        # forced (the `accuse` effect): Enter cannot draw back
        g = Game(Story(data), ScriptedConsole(["", "", "1"]), autosave=False)
        g.state.clues += ["found_key", "rope_pulled"]
        g.state.attribution.update({"kite:4": "B1", "kite:5": "C1", "hawk:4": "A2", "hawk:5": "B2"})
        g.apply(["accuse"])
        self.assertTrue(g.state.solved)

    def test_wrong_then_right_accusation(self):
        g, _ = new_game(["2", "y", "", "1", "y"])
        g.handle("accuse")
        self.assertEqual(g.state.wrong, 0)                   # locked: no key clue yet
        g.state.clues.append("found_key")
        g.handle("accuse")
        self.assertEqual((g.state.wrong, g.state.solved), (1, False))
        g.handle("accuse")
        self.assertEqual((g.state.wrong, g.state.solved), (1, True))
        self.assertTrue(g.finished)


class SaveMigrationTests(unittest.TestCase):
    def test_fixed_scenery_follows_the_case_into_an_old_save(self):
        import copy
        data = copy.deepcopy(FIXTURE)
        state = GameState.new(Story(data))
        state.locations["rope"] = "box"              # where an older version had it
        Game(Story(data), ScriptedConsole([]), state=state, autosave=False)
        self.assertEqual(state.loc("rope"), "c")
        state.locations["key"] = "player"            # things the player moves are kept
        Game(Story(data), ScriptedConsole([]), state=state, autosave=False)
        self.assertEqual(state.loc("key"), "player")


class HintProgressTests(unittest.TestCase):
    """Hints never sell what the player already has (user, 2026-11-30, on the Mint)."""

    def game(self, gated=True):
        import copy
        data = copy.deepcopy(FIXTURE)
        data["hints"] = [
            {"id": "two", "done": ["clue:found_key", "clue:rope_pulled"], "texts": ["vague"],
             "parts": [{"done": "clue:found_key", "text": "get key"},
                       {"done": "clue:rope_pulled", "text": "pull rope"}]},
            {"id": "end", "ready": True, "texts": ["reckon"]},
        ]
        if gated:
            data["final"]["questions"][0]["options"][0]["when"] = "flag:asked"
        return Game(Story(data), ScriptedConsole([]), autosave=False)

    def test_partly_done_step_goes_straight_to_what_is_left(self):
        from holmes.engine.hints import tiers
        g = self.game()
        h = g.story.hints[0]
        self.assertEqual(tiers(g, h)[0], "vague")
        g.state.clues.append("found_key")
        self.assertEqual(tiers(g, h), ['"pull rope"'])

    def test_hints_go_to_what_the_answers_still_need(self):
        g = self.game()
        g.story.hints.insert(0, {"id": "early", "done": "flag:never", "texts": ["old ground"]})
        g.story.final["questions"][0]["options"][0]["when"] = "clue:rope_pulled"
        self.assertEqual(current_hint(g)["id"], "early")      # not yet far into the case
        g.state.clues.append("found_key")                      # half the clues found
        self.assertEqual(current_hint(g)["id"], "two")         # the step with the needed clue

    def test_ready_goes_to_the_reckoning(self):
        g = self.game()
        self.assertEqual(current_hint(g)["id"], "two")
        g.state.flags.add("asked")                   # every right answer now offered
        self.assertEqual(current_hint(g)["id"], "end")
        g.handle("hint")
        self.assertIn("ACCUSE", "".join(g.io.output))


class LongCaseTests(unittest.TestCase):
    """Cab travel, a notebook in parts, and a bad ending met in play."""

    def story(self, inputs=()):
        import copy
        data = copy.deepcopy(FIXTURE)
        data["rooms"]["d"] = {"name": "Far Street", "description": "D.", "exits": {}}
        data["case"]["counters"] = {"clock": 0}
        data["case"]["parts"] = [{"id": "one", "title": "Chelsea"},
                                 {"id": "two", "title": "Shadwell"}]
        data["clues"]["found_key"]["part"] = "two"
        data["case"]["travel"] = {
            "from": ["a", "d"], "effects": ["add:clock:5"],
            "places": {"a": {"name": "Home", "aliases": ["baker street"]},
                       "d": {"name": "Far Street", "aliases": ["shadwell"],
                             "when": "clue:found_key"}}}
        data["actions"].insert(0, {"verb": "pull", "target": "rope", "id": "late",
                                "when": "ge:clock:5",
                                "effects": ["ending:lose", "restore"]})
        data["actions"].append({"verb": "pull", "target": "rope", "id": "start",
                                "when": "lt:clock:5", "effects": ["checkpoint"]})
        self.assertEqual(validate(data), [])
        return Game(Story(data), ScriptedConsole(inputs), autosave=False)

    def test_cab_needs_a_known_place_and_a_street(self):
        g = self.story()
        g.handle("cab to shadwell")
        self.assertTrue(g.failed)                        # not yet heard of
        g.state.clues.append("found_key")
        g.handle("go to shadwell")
        self.assertEqual(g.state.room, "d")
        self.assertEqual(g.state.counters["clock"], 5)
        g.handle("take a cab back to baker street")
        self.assertEqual(g.state.room, "a")
        g.handle("north")
        g.handle("drive to far street")
        self.assertTrue(g.failed)                        # no cab to be had in room b
        self.assertEqual(g.state.room, "b")
        g.handle("map")
        self.assertFalse(g.failed)

    def test_clock_spends_minutes_by_verb_and_rides_by_district(self):
        """case.clock charges each command by its verb; a cab ride charges its own time
        from case.travel.time and nothing more; a failed command costs nothing; and
        status lines can show the hour (user, 2026-12-02: the Trial wanted real time
        pressure)."""
        g = self.story()
        case = g.story.case
        case["counters"]["left"] = 300                   # 7:00 p.m., before midnight
        case["clock"] = {"counter": "left", "end": "24:00", "default": 2,
                         "costs": {"examine": 4, "ask": 8, "go": 1}}
        case["travel"]["effects"] = []
        case["travel"]["time"] = {"counter": "left", "same": 5,
                                  "between": {"home far": 40}}
        case["travel"]["places"]["a"]["zone"] = "home"
        case["travel"]["places"]["d"]["zone"] = "far"
        case["status"] = [{"text": "[It is {time}]"}]
        g.state.counters["left"] = 300
        self.assertEqual(validate(g.story.data), [])
        g.handle("examine lamp")
        self.assertEqual(g.state.counters["left"], 296)
        g.handle("examine unicorn")                      # came to nothing: no time passes
        self.assertEqual(g.state.counters["left"], 296)
        g.handle("notebook")                             # untimed
        self.assertEqual(g.state.counters["left"], 296)
        g.handle("take lamp")                            # no cost given: the default
        self.assertEqual(g.state.counters["left"], 294)
        g.state.clues.append("found_key")
        g.handle("cab to shadwell")
        self.assertEqual(g.state.counters["left"], 254)  # the ride alone, no command cost
        self.assertEqual(g.status_text(), "[It is 7:46 p.m.]")
        g.state.counters["left"] = 0
        self.assertEqual(g.clock_time(), "midnight")
        g.state.counters["left"] = -30
        self.assertEqual(g.clock_time(), "12:30 a.m.")
        g.state.counters["left"] = 300
        g.handle("map")                                  # in the street: ride times shown
        self.assertIn("about 40 minutes", "".join(g.io.output))

    def test_right_accusation_leads_into_the_climax(self):
        """A right answer before the climax starts it instead of ending the case; the
        climax then closes the case itself (user, 2026-11-30)."""
        g = self.story(["1", "y"])
        g.story.final["lead_in"] = {"when": "!flag:caught", "text": "Then after him!",
                                    "effects": ["set:racing"]}
        g.state.clues.append("found_key")
        g.handle("accuse")
        self.assertEqual((g.state.solved, g.state.wrong), (False, 0))
        self.assertIn("racing", g.state.flags)
        g.apply(["set:caught", "solve:win"])
        self.assertTrue(g.state.solved)
        self.assertIn("Won.", "".join(g.io.output))

    def test_follower_goes_along_unremarked(self):
        g = self.story()
        bob = g.story.characters["bob"]
        bob["follows_when"] = "flag:asked"
        bob["presence"] = [{"silent": True}]
        g.state.flags.add("asked")
        g.state.locations["bob"] = "a"
        g.handle("north")
        self.assertEqual(g.state.loc("bob"), "b")
        self.assertNotIn("Bob was there", "".join(g.io.output))
        bob["follows_in"] = ["a", "b"]                 # only within these rooms
        g.handle("south")
        g.state.room = "a"
        g.enter("c")
        self.assertEqual(g.state.loc("bob"), "a")        # waits behind
        g.enter("a")
        self.assertEqual(g.state.loc("bob"), "a")

    def test_examine_one_thing_in_another(self):
        g = self.story()
        g.story.actions.insert(0, {"verb": "examine", "target": "lamp", "with": "box",
                                   "id": "pair", "text": "Paired.", "effects": ["set:paired"]})
        g.handle("examine lamp in box")
        self.assertIn("paired", g.state.flags)
        g.handle("examine lamp for clues")           # an unknown second thing is ignored
        self.assertFalse(g.failed)

    def test_notebook_parts(self):
        g = self.story()
        g.state.clues += ["rope_pulled", "found_key"]
        mark = len(g.io.output)
        g.handle("notebook shadwell")
        said = "".join(g.io.output[mark:])
        self.assertIn("A key.", said)
        self.assertNotIn("Pulled.", said)
        g.handle("notebook nowhere")
        self.assertTrue(g.failed)

    def test_ending_in_play_goes_back_to_the_checkpoint(self):
        g = self.story([""])
        g.state.clues.append("found_key")
        g.apply(["checkpoint"])                          # the deadline begins in room a
        g.handle("go shadwell")                          # costs time: clock 5
        g.state.room = "c"
        g.state.locations["lamp"] = "player"
        g.state.clues.append("rope_pulled")              # learned after the checkpoint
        g.handle("pull rope")                            # too late
        self.assertIn("Lost.", "".join(g.io.output))
        st = g.state
        self.assertEqual((st.wrong, st.room, st.counters["clock"]), (1, "a", 0))
        self.assertEqual(st.loc("lamp"), "a")            # the world is as it was
        self.assertIn("rope_pulled", st.clues)           # what was learned is kept
        self.assertFalse(g.finished)
        saved = GameState.from_dict(st.to_dict())       # and it survives a save
        self.assertEqual(saved.checkpoint["room"], "a")


if __name__ == "__main__":
    unittest.main()
