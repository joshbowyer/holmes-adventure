"""Switchboard: rebuild an exchange's board for a stretch of a night, then answer.

spec: everything an `accuse` spec has, plus
  switchboard = {
    intro              shown before the board, when the player accuses
    title              what the board is ("Gerrard exchange, 9:30 to 10:00 p.m., Thursday")
    positions = [{id, label}, ...]   the operators' positions, in order along the board
    nowhere            label for calls that were never on the board ("never connected")
    calls = {key: {name, aliases?, when?, start, end, fixed?}}
                       the calls known to the player: `name` says what the player knows
                       of the call (numbers, operator); `start`/`end` (like "9:31") order
                       the board; `when` says when the player knows of it (unset: from
                       the start); `fixed` = a position id it is always shown at
    answer = {call key: position id, or "none"}
    wrong_ending       ending id when any call is put in the wrong place
    incomplete_ending  ending id when every call placed is right but some known calls
                       were never placed, or some calls were never found
  }

During play, BOARD draws the board, PLUG <call> INTO <position> puts a known call at a
position (PLUG <call> NOWHERE says it was never connected), and UNPLUG <call> takes it
off. A call is named by its key (a ticket's letter) or any of its aliases. Kept in
`state.attribution` as {call: position id or "none"}.
"""

from __future__ import annotations

from holmes.engine.conditions import check
from holmes.puzzles.accuse import AccusePuzzle

FILLER = {"in", "into", "at", "to", "on", "position", "number", "no", "the", "board",
          "ticket", "call", "onto"}
NOWHERE_WORDS = {"nowhere", "none", "never", "off"}


def has_switchboard(game) -> bool:
    return game.story.final.get("type") == "switchboard"


def _spec(game) -> dict:
    return game.story.final["switchboard"]


def known(game) -> list[str]:
    return [k for k, c in _spec(game)["calls"].items() if check(game.state, c.get("when"))]


def plan(game) -> dict[str, str]:
    spec, out = _spec(game), {}
    ok = set(known(game))
    for k, c in spec["calls"].items():
        if c.get("fixed") and k in ok:
            out[k] = c["fixed"]
    for k, where in game.state.attribution.items():
        if k in ok and k in spec["calls"] and k not in out:
            out[k] = where
    return out


def unplaced(game) -> list[str]:
    placed = plan(game)
    return [k for k in known(game) if k not in placed]


def _minutes(t: str) -> int:
    h, m = t.split(":")
    h = int(h)
    return (h if h > 6 else h + 12) * 60 + int(m)     # a night's board: 1:05 is after 11:50


def _line(game, key: str) -> str:
    c = _spec(game)["calls"][key]
    return f"|      {c['start']:>5} to {c['end']:<5}  {key.upper()}  {c['name']}"


def show_board(game) -> None:
    spec = _spec(game)
    board = plan(game)
    game.say(f"THE BOARD: {spec.get('title', '')}".rstrip(": "), "heading")
    lines = []
    for p in spec["positions"] + [{"id": "none", "label": spec.get("nowhere", "Never connected")}]:
        calls = sorted((k for k, w in board.items() if w == p["id"]),
                       key=lambda k: _minutes(spec["calls"][k]["start"]))
        lines.append(f"| {p['label']}")
        lines += [_line(game, k) for k in calls] or ["|      ......"]
    game.say("\n".join(lines))
    loose = unplaced(game)
    if loose:
        game.say("Calls I know of, not yet placed:")
        game.say("\n".join(_line(game, k) for k in
                           sorted(loose, key=lambda k: _minutes(spec["calls"][k]["start"]))))
    game.say("(PLUG <letter> INTO <position> puts a call at an operator's position; PLUG "
             "<letter> NOWHERE says there was no such call; UNPLUG <letter> takes it off.)",
             "system")


def _find_call(game, words: list[str]) -> list[str]:
    spec, hits = _spec(game), []
    phrase = " ".join(words)
    for k in known(game):
        c = spec["calls"][k]
        names = [k.lower()] + [a.lower() for a in c.get("aliases", [])]
        if phrase in names:
            return [k]
        vocab = {w for n in names for w in n.replace("-", " ").split()}
        if words and all(w in vocab for w in words):
            hits.append(k)
    return hits


def _call_from(game, words: list[str]) -> str | None:
    words = [w for w in words if w not in FILLER]
    if not words:
        game.fail("Which call do you mean? (Give its letter, as the board shows it.)", "system")
        return None
    hits = _find_call(game, words)
    if len(hits) != 1:
        game.fail("I know of no such call." if not hits
                  else "Which do you mean: " + ", ".join(h.upper() for h in hits) + "?",
                  "system")
        return None
    return hits[0]


def plug(game, text: str) -> bool:
    spec = _spec(game)
    words = text.lower().replace(".", " ").replace(",", " ").split()
    ids = [p["id"].lower() for p in spec["positions"]]
    where = [w for w in words if w in ids or w in NOWHERE_WORDS]
    if not where:
        game.fail("Plug which call, and where? (For example: PLUG A INTO 7, or PLUG A "
                  "NOWHERE.)", "system")
        return False
    w = where[-1]
    target = "none" if w in NOWHERE_WORDS else spec["positions"][ids.index(w)]["id"]
    rest = list(words)
    rest.remove(w)
    who = _call_from(game, rest)
    if who is None:
        return False
    if spec["calls"][who].get("fixed"):
        game.fail("Where that call was is not in doubt.", "system")
        return False
    game.state.attribution[who] = target
    show_board(game)
    return True


def unplug(game, text: str) -> bool:
    who = _call_from(game, text.lower().split())
    if who is None:
        return False
    if who not in game.state.attribution:
        game.fail(f"Call {who.upper()} is not on the board yet.", "system")
        return False
    del game.state.attribution[who]
    show_board(game)
    return True


class SwitchboardPuzzle(AccusePuzzle):
    def run(self) -> None:
        if not self.gate():
            return
        sp = self.spec["switchboard"]
        if sp.get("intro"):
            self.game.say(sp["intro"])
        if not self.settle():
            return self.stop()
        answers = self.ask()
        if answers is None or not self.confirm():
            return self.stop()
        verdict = self.verdict()
        if verdict != "right":
            return self.judge(sp["incomplete_ending"] if verdict == "incomplete"
                              else sp["wrong_ending"], False)
        self.conclude(answers)

    def settle(self) -> bool:
        g = self.game
        while True:
            show_board(g)
            loose = unplaced(g)
            prompt = ("Place the calls (PLUG letter INTO position, or NOWHERE), or Enter "
                      "to stop: " if loose else
                      "Enter to stand by this board, or PLUG / UNPLUG to change it: ")
            line = g.io.read(prompt)
            if line is None:
                return False
            line = line.strip()
            if not line:
                return not loose
            verb, _, rest = line.partition(" ")
            if verb.lower() in ("plug", "put", "place", "connect"):
                plug(g, rest)
            elif verb.lower() in ("unplug", "remove", "disconnect"):
                unplug(g, rest)
            else:
                g.say("Use PLUG letter INTO position (or NOWHERE), or UNPLUG letter.",
                      "system")

    def verdict(self) -> str:
        answer, board = self.spec["switchboard"]["answer"], plan(self.game)
        if any(answer.get(k) != w for k, w in board.items()):
            return "wrong"
        return "right" if all(k in board for k in answer) else "incomplete"
