"""Compartments: work out who sat in which compartment of a carriage, then answer.

spec: everything an `accuse` spec has, plus
  compartments = {
    intro              shown before the plan, when the player accuses
    leg                what stretch of the journey the plan is for ("Chippenham to Bath")
    diagram            optional list of text lines drawn above the plan (the train)
    places = [{id, label}, ...]   the compartments, front to rear
    people = {key: {name, aliases?, when?, fixed?}}
                       the passengers; `when` says when the player knows they were in
                       the carriage (unset: from the start); `fixed` = a place id they
                       are always shown in, and need not be placed by the player
    answer = {person key: place id}   where each passenger truly sat on that leg
    wrong_ending       ending id when anyone is in the wrong compartment
    incomplete_ending  ending id when everyone placed is right but some passengers
                       were never found or never placed
  }

During play, TRAIN shows the carriage, PLACE <name> IN <number> puts a known passenger
in a compartment (several may share one), and UNPLACE <name> takes them out. Kept in
`state.attribution` as {person: place}.
"""

from __future__ import annotations

from holmes.engine.conditions import check
from holmes.puzzles.accuse import AccusePuzzle

FILLER = {"in", "into", "at", "to", "on", "compartment", "number", "no", "the", "carriage"}


def has_compartments(game) -> bool:
    return game.story.final.get("type") == "compartments"


def _spec(game) -> dict:
    return game.story.final["compartments"]


def known(game) -> list[str]:
    return [k for k, p in _spec(game)["people"].items() if check(game.state, p.get("when"))]


def plan(game) -> dict[str, str]:
    """{person: place}, fixed passengers included."""
    spec, out = _spec(game), {}
    ok = set(known(game))
    for k, p in spec["people"].items():
        if p.get("fixed"):
            out[k] = p["fixed"]
    for k, place in game.state.attribution.items():
        if k in ok and k in spec["people"] and k not in out:
            out[k] = place
    return out


def unplaced(game) -> list[str]:
    placed = plan(game)
    return [k for k in known(game) if k not in placed]


def _name(game, key: str) -> str:
    return _spec(game)["people"][key]["name"]


def show_plan(game) -> None:
    spec = _spec(game)
    seats = plan(game)
    game.say(f"THE CARRIAGE: {spec.get('leg', '')}".rstrip(": "), "heading")
    lines = [f"| {d}" for d in spec.get("diagram", [])]
    if lines:
        lines.append("|")
    for p in spec["places"]:
        who = [_name(game, k) for k in spec["people"] if seats.get(k) == p["id"]]
        lines.append(f"|   {p['id']:>2}  {p['label']:<26} {', '.join(who) if who else '......'}")
    game.say("\n".join(lines))
    loose = unplaced(game)
    if loose:
        game.say("Known to have been in the carriage, not yet placed: "
                 + ", ".join(_name(game, k) for k in loose) + ".")
    game.say("(PLACE <name> IN <number> puts a passenger in a compartment, and several "
             "may share one; UNPLACE <name> takes one out.)", "system")


def _find_person(game, words: list[str]) -> list[str]:
    spec, hits = _spec(game), []
    phrase = " ".join(words)
    for k in known(game):
        p = spec["people"][k]
        names = [p["name"].lower()] + [a.lower() for a in p.get("aliases", [])] + [k]
        vocab = {w for n in names for w in n.replace("-", " ").split()}
        if phrase in names or all(w in vocab for w in words):
            hits.append(k)
    return hits


def _person_from(game, words: list[str]) -> str | None:
    words = [w for w in words if w not in FILLER]
    if not words:
        game.fail("Whom do you mean?", "system")
        return None
    hits = _find_person(game, words)
    if len(hits) != 1:
        game.fail("I know of no such passenger." if not hits
                  else "Which do you mean: " + ", ".join(_name(game, k) for k in hits) + "?",
                  "system")
        return None
    return hits[0]


def place(game, text: str) -> bool:
    spec = _spec(game)
    words = text.lower().replace(".", " ").replace(",", " ").split()
    ids = [p["id"].lower() for p in spec["places"]]
    where = [w for w in words if w in ids]
    if not where:
        game.fail("Place whom, and where? (For example: PLACE SMITH IN 3.)", "system")
        return False
    target = spec["places"][ids.index(where[-1])]["id"]
    rest = [w for w in words if w != where[-1]]
    who = _person_from(game, rest)
    if who is None:
        return False
    if spec["people"][who].get("fixed"):
        game.fail(f"Where {_name(game, who)} sat is not in doubt.", "system")
        return False
    game.state.attribution[who] = target
    show_plan(game)
    return True


def unplace(game, text: str) -> bool:
    who = _person_from(game, text.lower().split())
    if who is None:
        return False
    if who not in game.state.attribution:
        game.fail(f"{_name(game, who)} is not placed yet.", "system")
        return False
    del game.state.attribution[who]
    show_plan(game)
    return True


class CompartmentsPuzzle(AccusePuzzle):
    def run(self) -> None:
        if not self.gate():
            return
        sp = self.spec["compartments"]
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
        self.judge(*self.ending_for(answers))

    def settle(self) -> bool:
        g = self.game
        while True:
            show_plan(g)
            loose = unplaced(g)
            prompt = ("Place the passengers (PLACE name IN number), or Enter to stop: "
                      if loose else
                      "Enter to stand by this plan, or PLACE / UNPLACE to change it: ")
            line = g.io.read(prompt)
            if line is None:
                return False
            line = line.strip()
            if not line:
                return not loose
            verb, _, rest = line.partition(" ")
            if verb.lower() in ("place", "put"):
                place(g, rest)
            elif verb.lower() in ("unplace", "remove"):
                unplace(g, rest)
            else:
                g.say("Use PLACE name IN number, or UNPLACE name.", "system")

    def verdict(self) -> str:
        answer, seats = self.spec["compartments"]["answer"], plan(self.game)
        if any(answer.get(k) != p for k, p in seats.items()):
            return "wrong"
        return "right" if all(k in seats for k in answer) else "incomplete"
