"""The exploration layer: the command loop and every built-in verb.

Story-defined `actions` are always tried before a built-in verb's default behaviour,
so a case can override anything (a locked drawer, a dark cellar, a special verb).
"""

from __future__ import annotations

import re

from holmes.engine import saves
from holmes.engine.conditions import check, split_term
from holmes.engine.hints import give_hint
from holmes.engine.parser import DIRECTIONS, Command, build_verb_map, parse

PRONOUNS = {"him", "her", "them", "he", "she"}
from holmes.engine.state import GameState
from holmes.engine.story import Story, as_list
from holmes.puzzles import (cipher, compartments, cylinder, morse, playfair, posy, shadows,
                            switchboard, track)
from holmes.puzzles.seating import has_seating, seat, show_plan, unseat
from holmes.puzzles.timeline import arrange, has_timeline, show_board

HELP = """\
| Moving about:   NORTH (N), SOUTH, EAST, WEST, UP, DOWN, IN, OUT,
|                 or GO <place>.  EXITS lists the ways on.
| Looking:        LOOK (L), EXAMINE (X) <thing or person>
| Handling:       TAKE, DROP, OPEN, CLOSE, USE <thing> [ON <thing>],
|                 INVENTORY (I), WAIT (Z), STATUS (time, light...)
| People:         TALK TO <person>, ASK <person> ABOUT <subject>,
|                 SHOW <thing> TO <person>,
|                 TELL <person> <what you have worked out>
| Thinking:       NOTEBOOK (your clues{parts}), HINT (costs a {coin}),
|                 ACCUSE (when you are ready to name the truth)
| Other:          SAVE, QUIT (back to the menu; progress is kept),
|                 AGAIN (G) repeats your last command"""


# Verbs that take no time in the world: the tide does not turn while you read your notes.
# (WAIT runs its own turns.)
UNTIMED = {"notebook", "hint", "help", "save", "quit", "inventory", "exits", "accuse",
           "status", "look", "wait", "timeline", "arrange",
           "seating", "seat", "unseat",
           "tapes", "tape", "decode", "attribute", "codebook",
           "cylinders", "play", "source", "plates", "date",
           "problems", "problem", "keys", "train", "place", "unplace", "map",
           "wires", "square", "board", "plug", "unplug",
           "bouquets", "bouquet", "handbooks", "handbook", "lookup",
           "chart", "plot", "unplot"}

CAB_WORDS = {"cab", "hansom", "growler", "four-wheeler", "a", "the", "to", "back", "by",
             "in", "please", "us", "me", "fly", "train", "rail", "railway"}

# Typed alone (spaces and case ignored), grants one hint coin. Not listed in HELP.
CHEAT_WORD = "persianslipper"


def join_list(parts: list[str]) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


class Game:
    def __init__(self, story: Story, console, state: GameState | None = None,
                 autosave: bool = True):
        self.story = story
        self.io = console
        self.state = state or GameState.new(story)
        if state is not None and not state.met:
            # saves from before `met` existed: count everyone in a room already visited
            state.met = {c for c in story.characters if state.loc(c) in state.visited}
        if state is not None:
            # things added to the case since this save was made start where the case puts them
            for tid, t in list(story.items.items()) + list(story.characters.items()):
                if tid not in state.locations:
                    state.locations[tid] = t.get("location", "nowhere")
            # fixed scenery that nothing in the case ever moves stays where the case now
            # puts it, so a fix to the case reaches a game in progress (user, 2026-11-30:
            # a book moved out of an office was still in it in an old save)
            moved = self._moved_things(story)
            for tid, it in story.items.items():
                if it.get("scenery") and not story.portable(tid) and tid not in moved:
                    state.locations[tid] = it.get("location", "nowhere")
        self.autosave = autosave
        self.verb_map = build_verb_map(story.verbs)
        self.last: Command | None = None
        self.finished = False
        self.failed = False
        self.verb_now: str | None = None     # the verb of the command being played
        self.rode = False                    # it was a cab ride, which spends its own time
        self.forced_accuse = False           # the case itself put the question (no backing out)

    @staticmethod
    def _moved_things(story) -> set[str]:
        """Every thing some effect in the case moves, gives, or removes."""
        import json
        text = json.dumps(story.data)
        return set(re.findall(r'"(?:move|give|remove):([\w-]+)', text))

    # --- main loop -------------------------------------------------------------------

    def run(self) -> GameState:
        st = self.state
        if not st.visited:
            self.say(self.story.title.upper(), "heading")
            self.say(self.story.case.get("intro", ""))
            if self.story.case.get("intro_note"):
                self.say(self.story.case["intro_note"], "system")
            self.enter(st.room)
        else:
            self.say("You take up the threads of the case once more.", "system")
            self.describe_room()
        while not self.finished:
            line = self.io.read("> ")
            if line is None:
                break
            self.handle(line)
            if not self.finished:
                self.save()
        if not st.solved:
            self.save()
        return st

    def handle(self, line: str) -> None:
        if "".join(ch for ch in line.lower() if ch.isalpha()) == CHEAT_WORD:
            self.cheat_coin()
            return
        cmd = parse(line, self.verb_map)
        if cmd is None:
            return
        if cmd.verb == "again":
            if self.last is None:
                self.say("Again? We have done nothing yet.")
                return
            cmd = self.last
        else:
            self.last = cmd
        if cmd.verb is None and self._bare_exit(line):
            # an exit named alone ("back", "vault") goes that way, as a direction does
            # (user, 2026-12-02: "back" was listed as a way on, but only GO BACK worked)
            cmd = Command("go", self._bare_exit(line), word="go", raw="go " + line.strip())
            self.last = cmd
        if cmd.verb is None:
            self.say(f"I do not quite follow you. (Type HELP for a list of commands.)", "system")
            return
        self.failed = False
        self.verb_now, self.rode = cmd.verb, False
        handler = getattr(self, "do_" + cmd.verb, None)
        (handler or self.do_custom)(cmd)
        if self.failed:
            return              # nothing happened, so no time passes
        self.state.turns += 1
        if cmd.verb not in UNTIMED and not self.finished:
            self.tick()

    def cheat_coin(self) -> None:
        """The secret word: one hint coin, free of time, in this case's own coinage."""
        st, coin = self.state, self.story.coin_name()
        st.coins += 1
        self.say(f"From the toe of a Persian slipper, among the shag tobacco, "
                 f"there drops a {coin}.")
        self.note(f"[{st.coins} {self.story.coin_name(st.coins)} in your purse.]")

    def tick(self) -> bool:
        """One turn of the world passing: the case's `every_turn` events (tides, a
        burning lamp...). Returns True if anything was said."""
        said = False
        self.spend_time()
        for i, ev in enumerate(as_list(self.story.case.get("every_turn"))):
            if self.finished:
                break                        # an event closed the case (a verdict)
            if self.run_event(ev, f"turn:{i}") and ev.get("text"):
                said = True
        return said

    # --- the clock ---------------------------------------------------------------------
    #
    # case.clock = {counter, costs = {verb: minutes}, default, when, end}: each timed
    # command spends minutes from a counter that runs down to the end of the day (a cab
    # ride spends its own, from case.travel.time instead). `end` ("25:00" is one in the
    # morning) lets status lines show the hour as {time}.

    def spend_time(self) -> None:
        clock = self.story.case.get("clock")
        if not clock or self.rode or not check(self.state, clock.get("when")):
            return
        cost = clock.get("costs", {}).get(self.verb_now, clock.get("default", 1))
        self.pass_minutes(int(cost))

    def pass_minutes(self, minutes: int) -> None:
        """The clock runs on: its counter, and every `timer` counter that is running
        (case.clock.timers: counters that count minutes down to zero, such as a reply
        due in three-quarters of an hour; user, 2026-12-02: a wire 'in ten minutes'
        that counted commands instead)."""
        clock = self.story.case.get("clock") or {}
        st = self.state
        st.counters[clock["counter"]] -= minutes
        for name in clock.get("timers", []):
            if st.counters.get(name, 0) > 0:
                st.counters[name] = max(0, st.counters[name] - minutes)

    def clock_time(self) -> str:
        clock = self.story.case.get("clock") or {}
        if "end" not in clock:
            return ""
        h, m = (int(x) for x in clock["end"].split(":"))
        t = (h * 60 + m - self.state.counters.get(clock["counter"], 0)) % 1440
        if t == 0:
            return "midnight"
        if t == 720:
            return "noon"
        hh, mm = divmod(t, 60)
        return f"{(hh - 1) % 12 + 1}:{mm:02d} {'a.m.' if hh < 12 else 'p.m.'}"

    def status_text(self) -> str:
        values = dict(self.state.counters, time=self.clock_time())
        parts = []
        for s in self.story.case.get("status", []):
            if check(self.state, s.get("when")):
                parts.append(s["text"].format_map(values))
        return " ".join(parts)

    def save(self) -> None:
        if self.autosave and not self.state.solved:
            saves.save_game(self.state.to_dict())

    # --- output helpers --------------------------------------------------------------

    def say(self, text: str, kind: str | None = None) -> None:
        self.io.say(text, kind)

    def fail(self, text: str, kind: str | None = None) -> None:
        """Say why a command came to nothing. A failed command costs no turn."""
        self.failed = True
        self.say(text, kind)

    def note(self, text: str) -> None:
        self.io.say(text, "note")

    def styled_name(self, tid: str) -> str:
        kind = "person" if self.story.is_character(tid) else "item"
        return self.io.style(self.story.article_name(tid), kind)

    # --- world queries ---------------------------------------------------------------

    def is_dark(self) -> bool:
        room = self.story.rooms[self.state.room]
        return "dark_when" in room and check(self.state, room["dark_when"])

    def visible(self, tid: str) -> bool:
        t = self.story.items.get(tid) or self.story.characters.get(tid)
        return t is not None and check(self.state, t.get("visible_when"))

    def contents(self, place: str) -> list[str]:
        return [t for t, loc in self.state.locations.items() if loc == place and self.visible(t)]

    def accessible(self, tid: str) -> bool:
        """Can the player reach into this container? Only once it is open, or, for one
        that does not open, once it has been examined: what is in a jug or under a
        cushion is not in reach until the player has looked there."""
        it = self.story.items.get(tid, {})
        if not it.get("container"):
            return False
        if it.get("openable"):
            return tid in self.state.opened
        return tid in self.state.searched

    def takeable_contents(self, place: str) -> list[str]:
        """What the game lists as 'you see': only things the player can pick up."""
        return [t for t in self.contents(place) if self.story.listed(t) and self.story.portable(t)]

    def gather(self, place: str) -> list[str]:
        out = []
        for tid in self.contents(place):
            out.append(tid)
            if self.accessible(tid):
                out += self.gather(tid)
        return out

    def scope(self) -> list[str]:
        held = self.gather("player")
        if self.is_dark():
            return held
        return self.gather(self.state.room) + held

    def match(self, phrase: str, candidates: list[str]) -> list[str]:
        phrase = phrase.strip().lower()
        words = phrase.replace("-", " ").split()
        exact, partial = [], []
        for tid in candidates:
            # names are read as the parser reads a typed line: "No. 7" is "no 7"
            names = [" ".join(re.sub(r"[^\w\s'?-]", " ", n).split())
                     for n in self.story.names_for(tid)]
            if phrase in names:
                exact.append(tid)
                continue
            vocab = set()
            for n in names:
                vocab.update(n.replace("-", " ").split())
            if words and all(w in vocab for w in words):
                partial.append(tid)
        if len(exact) > 1:
            # "telegram" means the thing called a telegram, not one with it as an alias
            named = [t for t in exact if self.story.names_for(t)[0] == phrase]
            if len(named) == 1:
                return named
        return exact or partial

    def resolve(self, phrase: str, candidates: list[str] | None = None) -> str | None:
        found = self.match(phrase, self.scope() if candidates is None else candidates)
        if len(found) == 1:
            return found[0]
        if not found:
            if self.is_dark():
                self.fail("It is too dark to make anything out.")
            else:
                self.fail(f"I see no {phrase} here.")
            return None
        names = [self.story.article_name(t) for t in found]
        self.fail(f"Which do you mean: {join_list(names).replace(' and ', ' or ')}?")
        return None

    # --- events and effects ----------------------------------------------------------

    def run_event(self, ev: dict, key: str) -> bool:
        if ev.get("once") and key in self.state.fired:
            return False
        if not check(self.state, ev.get("when")):
            return False
        if ev.get("once"):
            self.state.fired.add(key)
        if ev.get("text"):
            self.say(ev["text"])
        self.apply(ev.get("effects"))
        return True

    def run_all(self, events, key: str) -> bool:
        ran = False
        for i, ev in enumerate(as_list(events)):
            ran = self.run_event(ev, f"{key}:{i}") or ran
        return ran

    def run_first(self, events, key: str) -> bool:
        return any(self.run_event(ev, f"{key}:{i}") for i, ev in enumerate(as_list(events)))

    def apply(self, effects) -> None:
        st = self.state
        for eff in as_list(effects):
            _, kind, args = split_term(eff)
            if kind == "set":
                st.flags.add(args[0])
            elif kind == "unset":
                st.flags.discard(args[0])
            elif kind == "clue":
                self.add_clue(args[0])
            elif kind == "move":
                st.locations[args[0]] = args[1]
            elif kind == "give":
                st.locations[args[0]] = "player"
                self._came_to_hand(args[0])
            elif kind == "remove":
                st.locations[args[0]] = "nowhere"
            elif kind == "open":
                st.opened.add(args[0])
            elif kind == "close":
                st.opened.discard(args[0])
            elif kind == "goto":
                self.enter(args[0])
            elif kind == "look":
                self.describe_room()
            elif kind == "add":
                st.counters[args[0]] = st.counters.get(args[0], 0) + int(args[1])
            elif kind == "setn":
                st.counters[args[0]] = int(args[1])
            elif kind == "solve":
                # the case ends here with this ending (a climax played after a right
                # accusation that led into it)
                self.show_ending(args[0])
                self.case_closed()
                return
            elif kind == "checkpoint":
                st.take_checkpoint()
            elif kind == "restore":
                # back to the checkpoint, knowing what was learned since
                st.restore_checkpoint()
                self.describe_room()
            elif kind == "sitting":
                from holmes.puzzles.court import run_sitting
                run_sitting(self, args[0])
            elif kind == "accuse":
                # the case puts the question now (an inquest, a committee): no drawing back
                from holmes.puzzles import run_final
                self.forced_accuse = True
                try:
                    run_final(self)
                finally:
                    self.forced_accuse = False
                if self.finished or self.state is not st:
                    return                   # closed, or begun again from the start
            elif kind == "ending":
                # a bad ending met in play (too late, the wrong place): shown in full and
                # counted like a wrong accusation; the effects after it set the case back
                self.show_ending(args[0])
                st.wrong += 1
                self.note(f"[That was not how it ended. Wrong conclusions so far: {st.wrong}. "
                          "The case is still open.]")
                self.io.read("Press Enter to take up the case again. ")
            else:
                raise ValueError(f"unknown effect {eff!r}")

    def add_clue(self, cid: str) -> None:
        if cid not in self.state.clues:
            self.state.clues.append(cid)
            self.note("[Noted in your notebook.]")
            if posy.has_posies(self):
                posy.on_clue(self, cid)

    def try_actions(self, verb: str, target: str | None, with_: str | None = None) -> bool:
        for a in self.story.actions:
            if verb not in as_list(a["verb"]):
                continue
            targets = as_list(a.get("target"))
            if targets and target not in targets:
                continue
            if not targets and target is not None:
                continue
            withs = as_list(a.get("with"))
            if withs and with_ not in withs:
                continue
            if self.run_event(a, a["id"]):
                return True
        return False

    # --- rooms -------------------------------------------------------------------------

    def enter(self, room_id: str) -> None:
        self.state.room = room_id
        for cid, ch in self.story.characters.items():
            # someone who goes about with the player (Holmes, in a long case)
            if ch.get("follows_when") and check(self.state, ch["follows_when"]) \
                    and self.state.loc(cid) != "nowhere" \
                    and room_id in ch.get("follows_in", [room_id]):
                # (`follows_in`: only into these rooms; elsewhere he waits, and rejoins
                # the player when the player comes back into one of them)
                self.state.locations[cid] = room_id
        self.describe_room()
        room = self.story.rooms[room_id]
        self.run_all(room.get("on_enter"), f"enter:{room_id}")

    def describe_room(self) -> None:
        st, story = self.state, self.story
        room = story.rooms[st.room]
        st.visited.add(st.room)
        self.say(room["name"], "title")
        if self.is_dark():
            self.say(room.get("dark_text", "It is too dark to see anything at all."))
            self.show_exits()
            self.show_status()
            return
        text = room["description"].rstrip()
        extras = [d["text"].strip() for d in room.get("details", []) if check(st, d.get("when"))]
        if extras:
            text += " " + " ".join(extras)
        self.say(text)
        here = self.contents(st.room)
        items = self.takeable_contents(st.room)
        if items:
            self.say("You notice " + join_list([self.styled_name(t) for t in items]) + ".")
        for c in here:
            if story.is_character(c):
                ch = story.characters[c]
                line = self.presence(ch)
                if line is not None:                 # None: someone at your side, unremarked
                    self.say(line or f"{ch['name']} was there.", "person")
        self.show_exits()
        self.show_status()

    def presence(self, ch: dict) -> str | None:
        """A person's line in a room: a string, or [{when, text}] for someone who goes
        about with the player (the first that holds). An entry with `silent = true`
        says nothing at all (None): Holmes at Watson's elbow need not be announced in
        every room."""
        p = ch.get("presence")
        if isinstance(p, list):
            v = next((v for v in p if check(self.state, v.get("when"))), None)
            if v is None:
                return ""
            return None if v.get("silent") else v.get("text", "")
        return p or ""

    def show_status(self) -> None:
        text = self.status_text()
        if text:
            self.say(text, "note")

    def exits(self) -> dict[str, dict]:
        out = {}
        for d, ex in self.story.rooms[self.state.room].get("exits", {}).items():
            ex = {"to": ex} if isinstance(ex, str) else ex
            if check(self.state, ex.get("visible_when")):
                out[d] = ex
        return out

    def show_exits(self) -> None:
        parts = []
        for d, ex in self.exits().items():
            if not ex.get("to"):
                continue            # a door that leads nowhere answers GO, but is no way on
            label = d
            if ex.get("to") in self.state.visited:
                label += f" ({self.story.rooms[ex['to']]['name']})"
            parts.append(label)
        if parts:
            self.say("Ways on: " + ", ".join(parts) + ".", "exit")
        else:
            self.say("There is no obvious way on.", "exit")

    # --- built-in verbs ----------------------------------------------------------------

    def do_go(self, cmd: Command) -> None:
        if not cmd.obj:
            self.fail("Which way?")
            return
        exits = self.exits()
        key = self._exit_key(cmd.obj)
        if key is None and self.travel_place(cmd.obj, quiet=True):
            self.travel(cmd.obj)
            return
        if key is None:
            if cmd.obj in DIRECTIONS.values():
                self.fail("You cannot go that way.")
            else:
                self.fail(f"I see no way to {cmd.obj} from here.")
            return
        ex = exits[key]
        if not ex.get("to") or not check(self.state, ex.get("when")):
            self.fail(ex.get("blocked", "The way is barred."))
            return
        if ex.get("text"):
            self.say(ex["text"])
        self.enter(ex["to"])

    def _bare_exit(self, line: str) -> str | None:
        """A typed line that is exactly an exit's name or alias here, or None."""
        phrase = " ".join(re.sub(r"[^\w\s'?-]", " ", line.lower()).split())
        if not phrase:
            return None
        for d, ex in self.exits().items():
            if phrase == d or phrase in [a.lower() for a in ex.get("aliases", [])]:
                return d
        return None

    def _exit_key(self, phrase: str) -> str | None:
        """The exit a phrase names: its direction, or any of its names or its room's."""
        exits = self.exits()
        if phrase in exits:
            return phrase
        words = phrase.replace("-", " ").split()
        for d, ex in exits.items():
            names = [a.lower() for a in ex.get("aliases", [])]
            if ex.get("to"):
                names += self.story.names_for(ex["to"])
            vocab = {w for n in names for w in n.replace("-", " ").split()}
            if phrase in names or (words and all(w in vocab for w in words)):
                return d
        return None

    def do_look(self, cmd: Command) -> None:
        self.describe_room()

    def do_exits(self, cmd: Command) -> None:
        self.show_exits()

    def do_examine(self, cmd: Command) -> None:
        if not cmd.obj:
            self.fail("Examine what?")
            return
        if cmd.obj in ("room", "around", "here", "about"):
            self.describe_room()
            return
        tid = self.resolve(cmd.obj)
        if tid is not None and cmd.obj2:
            # "read the book in the glass": an action for the pair, if the story has one
            found = self.match(cmd.obj2, self.scope())
            tid2 = found[0] if len(found) == 1 else None
            if tid2 and (self.try_actions("examine", tid, tid2) or self.try_actions("use", tid, tid2)):
                return
        if tid is not None and self.passing_mention(tid, cmd.obj):
            return
        if tid is not None and self.story.items.get(tid, {}).get("container"):
            self.state.searched.add(tid)     # even when a story action does the describing
        if tid is None or self.try_actions("examine", tid):
            return
        self.examine(tid)

    def passing_mention(self, tid: str, typed: str) -> bool:
        """A piece of scenery may answer to the names of other things in its room (the
        sofa, the trees) so that the player is never told they are not there. If what
        was typed is not what the scenery describes, say so briefly rather than read out
        a description of something else. Things with clues or finds are left alone:
        their extra names are routes to them. A container answering to another thing's
        name is not searched by it."""
        t = self.story.items.get(tid)
        if not t or not t.get("scenery") or t.get("clue") or t.get("on_examine") \
                or t.get("openable"):
            return False
        if any(tid in as_list(a.get("target")) for a in self.story.actions
               if "examine" in as_list(a.get("verb"))):
            return False
        if t.get("container") and any(
                o.get("location") == tid or self.state.loc(i) == tid
                for i, o in self.story.items.items()):
            return False                     # it holds (or held) a find: a route to it
        words = [w for w in re.sub(r"[^\w\s'-]", " ", typed.lower()).split()
                 if w not in ("the", "a", "an", "some", "his", "her", "its", "their")]
        if not words:
            return False
        own = " ".join([t["name"], t.get("description", "")]
                       + [d.get("text", "") for d in t.get("details", [])]).lower()
        head = words[-1]
        if head.isdigit():
            return False                     # a number in a range ("1 to 12") it describes
        stem = head[:-2] if head.endswith("es") else head[:-1] if head.endswith("s") else head
        # a hyphen joins words without hiding them: "table" is named in "writing-table"
        stem = stem.replace("-", " ")
        if re.search(r"(?<!\w)" + re.escape(stem) + r"(e?s)?(?!\w)", own.replace("-", " ")):
            return False
        self.say(f"I looked at the {' '.join(words)}. There was nothing about it worth "
                 "setting down.")
        return True

    def examine(self, tid: str) -> None:
        story, st = self.story, self.state
        t = story.thing(tid)
        text = t.get("description", "You see nothing remarkable.").rstrip()
        extras = [d["text"].strip() for d in t.get("details", []) if check(st, d.get("when"))]
        if extras:
            text += " " + " ".join(extras)
        self.say(text)
        if t.get("container"):
            st.searched.add(tid)
        if self.accessible(tid):
            inside = self.takeable_contents(tid)
            if inside:
                prep = "On" if t.get("surface") else "In"      # a table, a mantel, a shelf
                self.say(f"{prep} the {t['name']} you see " +
                         join_list([self.styled_name(i) for i in inside]) + ".")
            elif t.get("openable"):
                self.say("It is empty.")
        elif t.get("container") and t.get("openable"):
            self.say(f"The {t['name']} is shut.")
        if t.get("clue"):
            self.add_clue(t["clue"])
            morse.show_item_tape(self, t["clue"])
            cylinder.note_item_cylinder(self, t["clue"])
            shadows.note_item_plate(self, t["clue"])
            cipher.note_item_problem(self, t["clue"])
            playfair.note_item_wire(self, t["clue"])
        self.run_all(t.get("on_examine"), f"examine:{tid}")

    def do_take(self, cmd: Command) -> None:
        story, st = self.story, self.state
        if not cmd.obj:
            self.fail("Take what?")
            return
        if cmd.obj in ("all", "everything"):
            self.fail("One thing at a time, as Holmes would say.")
            return
        tid = self.resolve(cmd.obj)
        if tid is None or self.try_actions("take", tid):
            return
        if story.is_character(tid):
            self.fail(f"You can hardly carry off {story.name(tid)}.")
            return
        if st.loc(tid) == "player":
            self.fail("You have it already.")
            return
        it = story.items[tid]
        if not story.portable(tid):
            self.fail(it.get("cant_take", "That is not something you can carry off."))
            return
        if it.get("coin"):
            st.locations[tid] = "spent"
            st.coins += 1
            st.coins_found += 1
            self.say(it.get("take_text", f"You pocket the {story.coin_name()}."))
            self.note(f"[{st.coins} {story.coin_name(st.coins)} in your purse. "
                      f"HINT spends one.]")
            return
        st.locations[tid] = "player"
        self.say(it.get("take_text", "Taken."))
        self._came_to_hand(tid)
        self.apply(it.get("on_take"))

    def _came_to_hand(self, tid: str) -> None:
        """A cylinder or a piece of tape is the player's to play or read as soon as he
        holds it, without waiting to be examined."""
        clue = self.story.items.get(tid, {}).get("clue")
        if not clue or clue in self.state.clues:
            return
        if cylinder.cylinders_dealt_by(self, clue) or morse.passages_dealt_by(self, clue):
            self.add_clue(clue)
            cylinder.note_item_cylinder(self, clue)

    def do_drop(self, cmd: Command) -> None:
        if not cmd.obj:
            self.fail("Drop what?")
            return
        tid = self.resolve(cmd.obj, self.gather("player"))
        if tid is None or self.try_actions("drop", tid):
            return
        if self.state.loc(tid) != "player":
            self.fail("You are not carrying that.")
            return
        self.state.locations[tid] = self.state.room
        self.say("Dropped.")

    def do_open(self, cmd: Command) -> None:
        self._open_close(cmd, True)

    def do_close(self, cmd: Command) -> None:
        self._open_close(cmd, False)

    def _open_close(self, cmd: Command, opening: bool) -> None:
        verb = "open" if opening else "close"
        if not cmd.obj:
            self.fail(f"{verb.capitalize()} what?")
            return
        if opening:
            # OPEN THE DOOR where the door is a way on rather than a thing: a shut way
            # gives its reason, as GO would; an openable thing of that name still wins.
            key = self._exit_key(cmd.obj)
            found = self.match(cmd.obj, self.scope())
            if len(found) == 1 and self.try_actions(verb, found[0]):
                return                       # the story's own answer comes first
            if key is not None and not any(self.story.items.get(t, {}).get("openable")
                                           for t in found):
                ex = self.exits()[key]
                if not ex.get("to") or not check(self.state, ex.get("when")):
                    if not found or self.story.items.get(found[0], {}).get("scenery"):
                        self.fail(ex.get("blocked", "The way is barred."))
                        return
        tid = self.resolve(cmd.obj)
        if tid is None or self.try_actions(verb, tid):
            return
        it = self.story.items.get(tid, {})
        if not it.get("openable"):
            self.fail(f"That is not something you can {verb}.")
            return
        is_open = tid in self.state.opened
        if is_open == opening:
            self.fail(f"It is already {'open' if opening else 'closed'}.")
            return
        if opening:
            self.state.opened.add(tid)
            self.say(it.get("open_text", f"You open the {it['name']}."))
            if self.accessible(tid):
                inside = self.takeable_contents(tid)
                self.say((f"Inside you see " + join_list([self.styled_name(i) for i in inside]) + ".")
                         if inside else "It is empty.")
        else:
            self.state.opened.discard(tid)
            self.say(it.get("close_text", f"You close the {it['name']}."))

    def do_inventory(self, cmd: Command) -> None:
        held = self.contents("player")
        if held:
            self.say("You are carrying " + join_list([self.styled_name(t) for t in held]) + ".")
        else:
            self.say("You are carrying nothing of note.")
        n = self.state.coins
        self.note(f"[{n} {self.story.coin_name(n)} in your purse.]")

    def _people_here(self) -> list[str]:
        return [c for c in self.contents(self.state.room) if self.story.is_character(c)]

    def _person(self, phrase: str, verb: str) -> str | None:
        people = self._people_here()
        if phrase in PRONOUNS:
            # "ask him about…": the one person here, or the last one spoken to here.
            last = getattr(self, "last_person", None)
            if len(people) == 1:
                phrase = ""
            elif last in people:
                return last
            else:
                self.fail(f"{verb.capitalize()} whom? Name them.")
                return None
        if not phrase:
            if len(people) == 1:
                self.state.met.add(people[0])
                self.last_person = people[0]
                return people[0]
            self.fail(f"{verb.capitalize()} whom?")
            return None
        tid = self.resolve(phrase)
        if tid is None:
            return None
        if not self.story.is_character(tid):
            self.fail("You receive no answer.")
            return None
        self.state.met.add(tid)
        self.last_person = tid
        return tid

    def do_talk(self, cmd: Command) -> None:
        tid = self._person(cmd.obj, "talk to")
        if tid is None or self.try_actions("talk", tid):
            return
        ch = self.story.characters[tid]
        if not self.run_first(ch["greeting"], f"greet:{tid}"):
            self.say(f"{ch['name']} regards you expectantly.")
        self.say(f"(Try ASK {ch['name'].upper()} ABOUT something.)", "system")

    def do_ask(self, cmd: Command) -> None:
        if cmd.prep == "about":
            who, topic = cmd.obj, cmd.obj2
        elif cmd.prep == "for" and not cmd.obj2:
            who, topic = cmd.obj, ""
        elif cmd.prep == "to" and cmd.obj and cmd.obj2:
            # "ask the sergeant to wire about bath": a request names its topic after
            # "about", or is itself the topic (user, 2026-12-02)
            who, topic = cmd.obj, cmd.obj2
            if "about" in topic.split():
                topic = topic.split("about")[-1].strip() or topic
        else:
            # "ask about the cake" parses as obj="", or "ask cake" with nobody named;
            # "ask tidy what he found" names a person here first, without "about"
            who, topic = "", cmd.obj2 or cmd.obj
            if not cmd.obj2 and cmd.obj:
                words = cmd.obj.split()
                if len(words) > 1 and words[0] in PRONOUNS:
                    # "ask him the petrel": the pronoun names the person
                    who, topic = words[0], " ".join(w for w in words[1:] if w != "about")
                    words = []
                for i in range(len(words), 0, -1):
                    if len(self.match(" ".join(words[:i]), self._people_here())) == 1:
                        who = " ".join(words[:i])
                        rest = [w for w in words[i:] if w not in
                                ("about", "what", "whether", "if", "how", "he", "she",
                                 "they", "did", "was", "were", "is", "for", "on", "of")]
                        topic = " ".join(rest)
                        if not topic:
                            # The words may name a topic as well as the person (a skipper
                            # known by his ship): try shorter names, then no name at all.
                            who, topic = self._ask_split(words, i) or (who, "")
                        if not topic:
                            found = self.match(who, self._people_here())[0]
                            self.fail(f"Ask {self.story.characters[found]['name']} about "
                                      "what? (For example: ASK THEM ABOUT LAST NIGHT.)",
                                      "system")
                            return
                        break
        if not topic:
            self.fail("Ask about what? (For example: ASK MRS HUDSON ABOUT THE CAKE.)", "system")
            return
        tid = self._person(who, "ask")
        if tid is None:
            return
        ch = self.story.characters[tid]
        key = self._topic_key(ch, topic)
        if key is None and cmd.prep == "to":
            # a request ("ask bob to find the key"): its last words name the subject
            words = topic.split()
            for i in range(1, len(words)):
                key = self._topic_key(ch, " ".join(words[i:]))
                if key is not None:
                    break
        if key is None or not self.run_first(ch["topics"][key], f"topic:{tid}:{key}"):
            self.fail(ch.get("unknown_topic") or f"{ch['name']} has nothing to say on that head.")

    def do_tell(self, cmd: Command) -> None:
        """TELL <person> <answer>: state a figure, a name or a finding to someone whose
        `tells` table expects it. Only a right answer does anything; a wrong one is
        turned away without saying why, and costs no turn."""
        if cmd.prep == "about" and cmd.obj:
            who, said = cmd.obj, cmd.obj2 or ""
        else:
            who, said = "", " ".join(x for x in (cmd.obj, cmd.obj2) if x)
            words = said.split()
            for i in range(len(words), 0, -1):
                if len(self.match(" ".join(words[:i]), self._people_here())) == 1:
                    who, said = " ".join(words[:i]), " ".join(words[i:])
                    break
        said = " ".join(w for w in said.split() if w not in ("that", "it", "was", "is", "him", "her", "them"))
        if not said:
            self.fail("Tell them what? (For example: TELL THE INSPECTOR THREE GRAINS.)", "system")
            return
        tid = self._person(who, "tell")
        if tid is None:
            return
        ch = self.story.characters[tid]
        tells = ch.get("tells", {})
        said = " ".join(re.sub(r"[^\w\s'-]", " ", said.lower()).split())
        key = None
        for k, variants in tells.items():
            names = [k.replace("_", " ")] + [a.lower() for v in as_list(variants)
                                             for a in v.get("aliases", [])]
            if said in [" ".join(re.sub(r"[^\w\s'-]", " ", n).split()) for n in names]:
                key = k                      # a stated answer must match exactly: no guessing
                break
        if key is None:
            # a message to pass on rather than an answer to guess ("tell him Gedge says he
            # may speak") may instead name `keywords`, every one of which must be said
            words = {w[:-2] if w.endswith("'s") else w for w in said.split()}
            for k, variants in tells.items():
                kws = [w.lower() for v in as_list(variants) for w in v.get("keywords", [])]
                if kws and all(w in words for w in kws):
                    key = k
                    break
        if key is None and ch.get("topics"):
            # "tell the sergeant about bath": no answer to state, but a subject he would
            # answer if asked; speak to him of it (user, 2026-12-02)
            topic = said.split("about")[-1].strip() if "about" in said.split() else said
            tkey = self._topic_key(ch, topic)
            if tkey is not None and self.run_first(ch["topics"][tkey], f"topic:{tid}:{tkey}"):
                return
        if key is None or not self.run_first(tells[key], f"tell:{tid}:{key}"):
            name = ch["name"][:1].upper() + ch["name"][1:]
            self.fail(ch.get("unknown_tell") or f"{name} heard me out, and was not persuaded.")

    PERSON_WORDS = {"i", "me", "my", "mine", "myself", "you", "your", "yours", "yourself",
                    "he", "him", "his", "himself", "she", "her", "hers", "herself",
                    "they", "them", "their", "theirs", "themselves", "we", "us", "our"}

    def _person_blind(self, text: str, own: set[str]) -> str:
        """A topic with its pronouns and the speaker's own name made alike, so that
        'what i found', 'what he found' and 'what tidcombe found' are one topic."""
        out = []
        for w in text.replace("-", " ").split():
            w = "*" if w in self.PERSON_WORDS or w in own else w
            if not (w == "*" and out and out[-1] == "*"):
                out.append(w)
        return " ".join(out)

    def _ask_split(self, words: list[str], i: int) -> tuple[str, str] | None:
        """For ASK with no "about" whose words all went to naming a person: find a
        shorter name (or none) that leaves a topic that person knows."""
        people = self._people_here()
        for j in range(i - 1, -1, -1):
            rest = " ".join(words[j:])
            if j:
                found = self.match(" ".join(words[:j]), people)
                if len(found) != 1:
                    continue
                if self._topic_key(self.story.characters[found[0]], rest):
                    return " ".join(words[:j]), rest
            elif any(self._topic_key(self.story.characters[p], rest) for p in people):
                return "", rest   # nobody named: the one person here, else "Ask whom?"
        return None

    def _topic_key(self, ch: dict, topic: str) -> str | None:
        topic = topic.strip().lower()
        own = {w for n in [ch.get("name", "")] + list(ch.get("aliases", []))
               for w in n.lower().replace("-", " ").split()
               if w not in ("mr", "mrs", "miss", "the", "a", "an", "dr", "sir")}
        blind = self._person_blind(topic, own)
        words = topic.replace("-", " ").split()
        partial = None
        for key, variants in ch["topics"].items():
            names = [key.replace("_", " ")]
            for v in variants:
                names += [a.lower() for a in v.get("aliases", [])]
            if topic in names:
                return key
            if blind != topic or "*" in blind:
                if blind in [self._person_blind(n, own) for n in names]:
                    return key
            vocab = {w for n in names for w in n.replace("-", " ").split()}
            if partial is None and words and all(w in vocab for w in words):
                partial = key
        if partial:
            return partial
        # "ask hudson about the seeds" -> a topic keyed by the thing's id
        everything = list(self.story.items) + list(self.story.characters)
        for tid in self.match(topic, everything):
            if tid in ch["topics"]:
                return tid
        return None

    def do_show(self, cmd: Command) -> None:
        if not cmd.obj or not cmd.obj2:
            self.fail("Show what to whom? (For example: SHOW THE LETTER TO HOLMES.)", "system")
            return
        item = self.resolve(cmd.obj, self.gather("player"))
        if item is None:
            return
        tid = self._person(cmd.obj2, "show it to")
        if tid is None or self.try_actions("show", item, tid):
            return
        ch = self.story.characters[tid]
        if self._withheld(item, tid):
            return
        if not self.run_first(ch["shows"].get(item), f"show:{tid}:{item}"):
            self.fail(ch.get("unknown_show") or f"{ch['name']} glances at it without interest.")

    WITHHOLD_TEXTS = [
        "I had {item} half out before I thought better of it. Holmes holds that one should "
        "never show a man the evidence until one has heard what he will say without it; "
        "and I put it away again.",
        "I considered laying {item} before {name}, and decided against it. Whatever came of "
        "it would warn more than it would tell, and that card would keep.",
        "My hand went to {item}, and stopped. It is one thing to hold a piece of evidence and "
        "another to spend it, and I did not mean to spend this one idly. I left it where it was.",
    ]

    def _withheld(self, item: str, tid: str) -> bool:
        """Watson keeps telling evidence back from all but confidants (Holmes, the police),
        unless showing it there does something. Costs no turn."""
        ch = self.story.characters[tid]
        if not self.story.items.get(item, {}).get("withhold") or ch.get("confidant"):
            return False
        if any(v.get("effects") for v in ch["shows"].get(item, [])):
            return False
        texts = self.story.case.get("withhold_texts") or self.WITHHOLD_TEXTS
        pick = sum(map(ord, item + tid)) % len(texts)
        it = self.story.items[item]
        the = it["name"] if it.get("article") == "" else "the " + it["name"]
        self.fail(texts[pick].format(item=the, name=ch["name"]))
        return True

    def do_use(self, cmd: Command) -> None:
        if not cmd.obj:
            self.fail("Use what?")
            return
        tid = self.resolve(cmd.obj)
        if tid is None:
            return
        tid2 = None
        if cmd.obj2:
            tid2 = self.resolve(cmd.obj2)
            if tid2 is None:
                return
        if self.try_actions("use", tid, tid2):
            return
        if tid2 and self.try_actions("use", tid2, tid):
            return
        self.fail("Nothing comes of that.")

    def do_custom(self, cmd: Command) -> None:
        """A verb the story defines (light, pull, climb...): only actions give it meaning."""
        tid = tid2 = None
        if cmd.obj2 and cmd.obj.endswith(" up"):
            cmd.obj = cmd.obj[:-3]          # HOLD THE BLOTTER UP TO THE GLASS
        if cmd.obj:
            tid = self.resolve(cmd.obj)
            if tid is None:
                return
        if cmd.obj2:
            tid2 = self.resolve(cmd.obj2)
            if tid2 is None:
                return
        if self.try_actions(cmd.verb, tid, tid2):
            return
        fail = self.story.case.get("verb_fail", {}).get(cmd.verb)
        self.fail(fail or "Nothing comes of it.")

    # --- travel across London by cab ----------------------------------------------------
    #
    # case.travel = {from = [rooms where a cab may be had], not_here, text, effects,
    #                places = {room: {name, aliases, when, text?, effects?}}}
    # A place is known once its `when` holds. CAB TO <place>, TAKE A CAB TO <place>, or
    # GO TO <place> where no exit answers to it; MAP lists the places known.

    def known_places(self) -> dict[str, dict]:
        tr = self.story.case.get("travel") or {}
        return {rid: p for rid, p in tr.get("places", {}).items() if check(self.state, p.get("when"))}

    def travel_place(self, phrase: str, quiet: bool = False) -> str | None:
        words = [w for w in phrase.lower().replace("-", " ").split() if w not in CAB_WORDS]
        if not words:
            return None
        said = " ".join(words)
        exact, partial = [], []
        for rid, p in self.known_places().items():
            names = [n.lower() for n in [p.get("name", "")] + list(p.get("aliases", []))]
            names = [" ".join(re.sub(r"[^\w\s'-]", " ", n).replace("-", " ").split()) for n in names]
            if said in names:
                exact.append(rid)
            elif all(w in {x for n in names for x in n.split()} for w in words):
                partial.append(rid)
        found = exact or partial
        return found[0] if len(found) == 1 else None

    def travel(self, phrase: str) -> None:
        tr = self.story.case.get("travel") or {}
        place = self.travel_place(phrase)
        if place is None:
            self.fail("I knew of no such place to drive to. (MAP lists the places you know of.)",
                      "system")
            return
        if place == self.state.room:
            self.fail("We were there already.")
            return
        if self.state.room not in tr.get("from", []):
            self.fail(tr.get("not_here", "There was no cab to be had here. We must go out "
                                         "into the street first."))
            return
        p = tr["places"][place]
        self.say(p.get("text") or tr.get("text", "We took a hansom to {name}.").format(
            name=p.get("name", self.story.rooms[place]["name"])))
        minutes = self.ride_minutes(self.state.room, place)
        if minutes is not None:
            clock = self.story.case.get("clock") or {}
            if clock.get("counter") == tr["time"]["counter"]:
                self.pass_minutes(minutes)
            else:
                self.state.counters[tr["time"]["counter"]] -= minutes
            self.rode = True
        self.apply(tr.get("effects"))
        self.apply(p.get("effects"))
        if not self.finished:
            self.enter(place)

    def ride_minutes(self, src: str, dst: str) -> int | None:
        """case.travel.time = {counter, same, default, between = {"zone zone": minutes}},
        each place with a `zone`: how long a ride takes, or None where rides are untimed."""
        tr = self.story.case.get("travel") or {}
        t = tr.get("time")
        if not t:
            return None
        places = tr.get("places", {})
        a, b = places.get(src, {}).get("zone"), places.get(dst, {}).get("zone")
        if a is None or b is None:
            return int(t.get("default", 0))
        between = t.get("between", {})
        if a == b:                           # "city city" may override `same`
            return int(between.get(f"{a} {a}", t.get("same", t.get("default", 0))))
        # a place may also have a `region` ("london", "kent"), so one entry ("london
        # gravesend") can stand for a ride from any zone of it
        ra, rb = places[src].get("region"), places[dst].get("region")
        for x, y in ((a, b), (a, rb), (ra, b), (ra, rb)):
            if x and y and x != y:
                for key in (f"{x} {y}", f"{y} {x}"):
                    if key in between:
                        return int(between[key])
        return int(t.get("default", 0))

    def do_cab(self, cmd: Command) -> None:
        if not self.story.case.get("travel"):
            # a case with a cab of its own to climb into (TAKE CAB, USE CAB)
            tid = self.resolve("cab")
            if tid is not None and not (self.try_actions("take", tid) or self.try_actions("use", tid)):
                self.fail("Nothing comes of that.")
            return
        where = " ".join(x for x in (cmd.obj, cmd.obj2) if x)
        if not [w for w in where.split() if w not in CAB_WORDS]:
            self.fail("Drive where? (MAP lists the places you know of.)", "system")
            return
        self.travel(where)

    def do_map(self, cmd: Command) -> None:
        if not self.story.case.get("travel"):
            self.fail("We had no call to go further afield in this case.")
            return
        known = self.known_places()
        lines = []
        here = self.state.room in (self.story.case["travel"].get("from") or [])
        for rid, p in known.items():
            mark = "  (you are here)" if rid == self.state.room else ""
            minutes = self.ride_minutes(self.state.room, rid) if here else None
            if minutes is not None and not mark:
                mark = f"  (about {minutes} minutes)"
            lines.append(f"  {p.get('name', self.story.rooms[rid]['name'])}{mark}")
        self.say(self.story.case["travel"].get("title", "PLACES IN LONDON"), "heading")
        self.io.raw("\n".join(lines) + "\n")
        self.note("[CAB TO <place> from the street, or GO TO <place>.]")
        if self.story.case["travel"].get("time") and not here:
            self.note("[In the street, MAP also says how long each ride takes.]")

    def do_wait(self, cmd: Command) -> None:
        """Lets several turns pass (case.wait_turns), stopping early if anything happens."""
        case = self.story.case
        self.say(case.get("wait_text", "Time passes."))
        for i in range(max(1, int(case.get("wait_turns", 1)))):
            if i:
                self.state.turns += 1   # handle() counts the first
            if self.tick() or self.finished:
                break

    def do_status(self, cmd: Command) -> None:
        self.say(self.status_text() or "Nothing presses upon you but the case itself.", "note")

    def do_notebook(self, cmd: Command) -> None:
        st, story = self.state, self.story
        self.say(f"NOTEBOOK: {story.title}", "heading")
        if story.case.get("date"):
            self.say(story.case["date"], "note")     # the day the case is played
        parts = story.case.get("parts")
        if not st.clues:
            self.say("My notebook is as yet a blank page.")
        elif not parts:
            for i, cid in enumerate(st.clues, 1):
                self.say(f"{i}. {story.clues[cid]['text'].strip()}")
        else:
            # a long case: the notes grouped under its parts, or only the part asked for
            want = [w for w in self._rest(cmd).lower().split() if w not in ("the", "part")]
            groups = [{"id": None, "title": story.case.get("parts_general", "General")}] + parts
            shown, i = 0, 0
            for g in groups:
                cids = [c for c in st.clues if story.clues[c].get("part") == g["id"]]
                i0, i = i, i + len(cids)
                names = f"{g['title']} {g['id'] or ''} {groups.index(g)}".lower()
                if not cids or (want and not all(w in names.split() for w in want)):
                    continue
                shown += 1
                self.say(g["title"].upper(), "title")
                for j, cid in enumerate(cids, i0 + 1):
                    self.say(f"{j}. {story.clues[cid]['text'].strip()}")
            if not shown:
                titles = [g["title"] for g in parts]
                self.fail("There is no such part in my notes. The parts are: "
                          + join_list(titles) + ".", "system")
        n = st.coins
        self.note(f"[{n} {story.coin_name(n)} in your purse.]")

    def do_hint(self, cmd: Command) -> None:
        give_hint(self)

    def do_accuse(self, cmd: Command) -> None:
        from holmes.puzzles import run_final
        run_final(self)

    def do_help(self, cmd: Command) -> None:
        parts = "; NOTEBOOK <part> for one part" if self.story.case.get("parts") else ""
        text = HELP.format(coin=self.story.coin_name(), parts=parts)
        # this case's own verbs: written out in case.help, or else listed by name
        own = self.story.case.get("help")
        if own:
            text += "\n" + "\n".join(own)
        elif self.story.verbs:
            names = [v.replace("_", " ").upper() for v in self.story.verbs]
            text += "\n| This case:      " + ", ".join(names)
        if self.story.case.get("travel"):
            text += ("\n| Travelling:     CAB TO <place> (or GO TO <place>) from the street;"
                     "\n|                 MAP lists the places you know of in London")
        if has_timeline(self):
            text += ("\n| Timeline:       TIMELINE shows the events you can fix to a time;"
                     "\n|                 ARRANGE <letters> puts them in order")
        if has_seating(self):
            text += ("\n| Seating:        SEATING shows who sat where; SEAT <name> AT <number>"
                     "\n|                 places a sitter, UNSEAT <name> takes them out")
        if morse.has_morse(self):
            text += ("\n| Tapes:          TAPES lists the passages of tape you hold;"
                     "\n|                 TAPE <letter> shows its marks; CODEBOOK the alphabet"
                     "\n|                 DECODE <letter> AS <words> tries a reading"
                     "\n|                 ATTRIBUTE <letter> TO <name> says who sent it")
        if cylinder.has_cylinder(self):
            text += ("\n| Cylinders:      CYLINDERS lists the cylinders you hold;"
                     "\n|                 PLAY <letter> AT <speed> plays one at the machine"
                     "\n|                 SOURCE <number> FROM <letter> says where a part of"
                     "\n|                 the questioned cylinder was copied from")
        if shadows.has_shadows(self):
            text += ("\n| Plates:         PLATES lists the photographic plates you have found;"
                     "\n|                 DATE <letter> AT <time> says when one was really taken,"
                     "\n|                 DATE <letter> ANOTHER DAY that it was not taken that day")
        if switchboard.has_switchboard(self):
            text += ("\n| Switchboard:    BOARD draws the board, and the calls you have placed;"
                     "\n|                 PLUG <letter> INTO <position> puts a call there,"
                     "\n|                 PLUG <letter> NOWHERE if it was never connected,"
                     "\n|                 UNPLUG <letter> takes one off")
        if track.has_track(self):
            text += ("\n| Chart:          CHART draws the squared map, and what you have plotted;"
                     "\n|                 PLOT <name> <hour> AT <square> marks where one was"
                     "\n|                 at that hour; UNPLOT <name> <hour> clears it")
        if compartments.has_compartments(self):
            text += ("\n| Carriage:      TRAIN shows who sat in which compartment;"
                     "\n|                 PLACE <name> IN <number> puts a passenger there,"
                     "\n|                 UNPLACE <name> takes one out")
        if playfair.has_playfair(self):
            text += ("\n| Cipher wires:   WIRES lists the cipher telegrams you have found;"
                     "\n|                 WIRES <letter> shows one, split into pairs"
                     "\n|                 SQUARE <keyword> draws the square a keyword makes"
                     "\n|                 DECODE <letter> AS <words> tries a reading")
        if posy.has_posies(self):
            text += ("\n| Bouquets:       BOUQUETS lists the bouquets you have set down;"
                     "\n|                 BOUQUET <letter> shows one (A, B, C... as BOUQUETS labels them)"
                     "\n|                 HANDBOOKS lists your flower books; HANDBOOK <name> shows one"
                     "\n|                 LOOK UP <flower> IN <book> finds one flower in a book"
                     "\n|                 DECODE <bouquet's letter> BY <book> AS <words> tries a reading")
        if cipher.has_cipher(self):
            text += ("\n| Problems:       PROBLEMS lists the chess problems you have found;"
                     "\n|                 PROBLEM <letter> draws one; KEYS lays out your keys"
                     "\n|                 DECODE <letter> AS <words> tries a reading")
        self.say(text, "system")

    def _no_tapes(self) -> bool:
        if morse.has_morse(self):
            return False
        self.fail("There are no telegraph tapes to be read in this case.")
        return True

    def do_tapes(self, cmd: Command) -> None:
        if not self._no_tapes():
            morse.show_board(self)

    def do_tape(self, cmd: Command) -> None:
        if not self._no_tapes():
            morse.show_tapes(self, self._rest(cmd))

    def do_decode(self, cmd: Command) -> None:
        if posy.has_posies(self):
            posy.decode(self, self._rest(cmd))
        elif playfair.has_playfair(self):
            playfair.decode(self, self._rest(cmd))
        elif cipher.has_cipher(self):
            cipher.decode(self, self._rest(cmd))
        elif not self._no_tapes():
            morse.decode(self, self._rest(cmd))

    def _no_wires(self) -> bool:
        if playfair.has_playfair(self):
            return False
        self.fail("There are no cipher telegrams to be read in this case.")
        return True

    def do_wires(self, cmd: Command) -> None:
        if not self._no_wires():
            playfair.show_wires(self, self._rest(cmd))

    def do_square(self, cmd: Command) -> None:
        if not self._no_wires():
            playfair.show_square(self, self._rest(cmd))

    def _no_posies(self) -> bool:
        if posy.has_posies(self):
            return False
        self.fail("There are no bouquets to be read in this case.")
        return True

    def do_bouquets(self, cmd: Command) -> None:
        if not self._no_posies():
            posy.show_bouquets(self, self._rest(cmd))

    def do_bouquet(self, cmd: Command) -> None:
        if not self._no_posies():
            if not self._rest(cmd).strip():
                self.fail("Which bouquet? (BOUQUET <letter>; BOUQUETS lists them.)", "system")
            else:
                posy.show_bouquets(self, self._rest(cmd))

    def do_handbooks(self, cmd: Command) -> None:
        if not self._no_posies():
            posy.show_books(self, self._rest(cmd))

    def do_handbook(self, cmd: Command) -> None:
        if not self._no_posies():
            if not self._rest(cmd).strip():
                posy.show_books(self)
            else:
                posy.show_books(self, self._rest(cmd))

    def do_lookup(self, cmd: Command) -> None:
        if not self._no_posies():
            text = cmd.obj if cmd.word == "look up" else self._rest(cmd)
            posy.look_up(self, text)

    def _no_chart(self) -> bool:
        if track.has_track(self):
            return False
        self.fail("There is no chart to be plotted in this case.")
        return True

    def do_chart(self, cmd: Command) -> None:
        if not self._no_chart():
            track.show_chart(self)

    def do_plot(self, cmd: Command) -> None:
        if not self._no_chart():
            track.plot(self, self._rest(cmd))

    def do_unplot(self, cmd: Command) -> None:
        if not self._no_chart():
            track.unplot(self, self._rest(cmd))

    def _no_carriage(self) -> bool:
        if compartments.has_compartments(self):
            return False
        self.fail("There is no carriage plan to be made in this case.")
        return True

    def do_train(self, cmd: Command) -> None:
        if not self._no_carriage():
            compartments.show_plan(self)

    def do_place(self, cmd: Command) -> None:
        if not self._no_carriage():
            compartments.place(self, self._rest(cmd))

    def do_unplace(self, cmd: Command) -> None:
        if not self._no_carriage():
            compartments.unplace(self, self._rest(cmd))

    def _no_problems(self) -> bool:
        if cipher.has_cipher(self):
            return False
        self.fail("There are no chess problems to be read in this case.")
        return True

    def do_problems(self, cmd: Command) -> None:
        if not self._no_problems():
            cipher.show_list(self)

    def do_problem(self, cmd: Command) -> None:
        if not self._no_problems():
            cipher.show_problems(self, self._rest(cmd))

    def do_keys(self, cmd: Command) -> None:
        if not self._no_problems():
            cipher.show_keys(self)

    def do_attribute(self, cmd: Command) -> None:
        if not self._no_tapes():
            morse.attribute(self, self._rest(cmd))

    def do_codebook(self, cmd: Command) -> None:
        if not self._no_tapes():
            morse.show_codebook(self)

    def _no_cylinders(self) -> bool:
        if cylinder.has_cylinder(self):
            return False
        self.fail("There are no phonograph cylinders to be played in this case.")
        return True

    def do_cylinders(self, cmd: Command) -> None:
        if not self._no_cylinders():
            cylinder.show_board(self)

    def do_play(self, cmd: Command) -> None:
        if not self._no_cylinders():
            cylinder.play(self, self._rest(cmd))

    def do_source(self, cmd: Command) -> None:
        if not self._no_cylinders():
            cylinder.source(self, self._rest(cmd))

    def _no_plates(self) -> bool:
        if shadows.has_shadows(self):
            return False
        self.fail("There are no photographic plates to be dated in this case.")
        return True

    def do_plates(self, cmd: Command) -> None:
        if not self._no_plates():
            shadows.show_board(self)

    def do_date(self, cmd: Command) -> None:
        if not self._no_plates():
            shadows.date(self, self._rest(cmd))

    def _no_switchboard(self) -> bool:
        if switchboard.has_switchboard(self):
            return False
        self.fail("There is no switchboard to be rebuilt in this case.")
        return True

    def do_board(self, cmd: Command) -> None:
        if switchboard.has_switchboard(self):
            switchboard.show_board(self)
        else:
            self.do_timeline(cmd)            # BOARD was once a name for TIMELINE

    def do_plug(self, cmd: Command) -> None:
        if not self._no_switchboard():
            switchboard.plug(self, self._rest(cmd))

    def do_unplug(self, cmd: Command) -> None:
        if not self._no_switchboard():
            switchboard.unplug(self, self._rest(cmd))

    def do_timeline(self, cmd: Command) -> None:
        if not has_timeline(self):
            self.fail("There is no timeline to be built in this case.")
            return
        show_board(self)

    def do_arrange(self, cmd: Command) -> None:
        if not has_timeline(self):
            self.fail("There is no timeline to be built in this case.")
            return
        text = cmd.raw.split(None, 1)[1] if len(cmd.raw.split(None, 1)) > 1 else ""
        arrange(self, text)

    def _rest(self, cmd: Command) -> str:
        parts = cmd.raw.split(None, 1)
        return parts[1] if len(parts) > 1 else ""

    def do_seating(self, cmd: Command) -> None:
        if not has_seating(self):
            self.fail("There is no seating plan to be made in this case.")
            return
        show_plan(self)

    def do_seat(self, cmd: Command) -> None:
        if not has_seating(self):
            self.fail("There is no seating plan to be made in this case.")
            return
        seat(self, self._rest(cmd))

    def do_unseat(self, cmd: Command) -> None:
        if not has_seating(self):
            self.fail("There is no seating plan to be made in this case.")
            return
        unseat(self, self._rest(cmd))

    def do_save(self, cmd: Command) -> None:
        self.save()
        self.say("[Your progress is saved.]", "system")

    def do_quit(self, cmd: Command) -> None:
        self.save()
        self.say("You set the case aside for now. Your progress is kept.", "system")
        self.finished = True

    # --- endings -------------------------------------------------------------------------

    def show_ending(self, eid: str) -> None:
        e = self.story.endings[eid]
        if e.get("title"):
            self.say(e["title"], "title")
        self.say(e["text"])

    def restart_case(self) -> None:
        """Off on the wrong track: the case begins again from the very start. Only the
        tally survives (wrong conclusions, hints bought, turns): the notebook, the purse
        and the world are as they were at the beginning."""
        old = self.state
        new = GameState.new(self.story)
        new.wrong, new.hints_bought, new.turns = old.wrong, old.hints_bought, old.turns
        self.state = new
        self.last = None
        self.say(self.story.title.upper(), "heading")
        self.say(self.story.case.get("intro", ""))
        if self.story.case.get("intro_note"):
            self.say(self.story.case["intro_note"], "system")
        self.enter(new.room)

    def case_closed(self) -> None:
        st, story = self.state, self.story
        st.solved = True
        self.say("CASE CLOSED", "heading")
        total = story.coin_total()
        self.say("\n".join([
            f"| Wrong conclusions: {st.wrong}",
            f"| {story.coin_name(2).capitalize()} found:  {st.coins_found} of {total}",
            f"| Hints bought:      {st.hints_bought}",
            f"| Turns taken:       {st.turns}",
        ]), "note")
        if self.autosave:
            saves.delete_game(story.id)
        self.finished = True
