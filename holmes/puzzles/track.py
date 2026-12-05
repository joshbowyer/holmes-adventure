"""Track: plot where each balloon (or ship, or cab) was at each hour on a squared map,
then answer.

spec: everything an `accuse` spec has, plus
  track = {
    title              heading over the chart ("THE CHART OF KENT")
    intro              shown before the chart, when the player accuses
    cols               the column letters, west to east ("ABCDEFGHIJ")
    rows               how many rows, north to south (numbered from 1)
    legend = [lines]   shown under the chart (scale, what the marks mean)
    marks = {square: {short, name}}   places drawn on the chart: `short` (at most six
                       letters) in the square, `name` in the key below it
    craft = {key: {name, mark, aliases?, when?}}
                       what is plotted; `mark` is one capital letter drawn on the chart;
                       `when` says when the player knows of it (unset: from the start)
    hours = [{id, label, aliases?}]   the times plotted ("4", "4 p.m.")
    answer = {"craft:hour": square}   where each craft truly was at each hour
    wrong_ending       ending id when any plotted square is wrong
    wrong_note         optional: noted before the wrong ending, {names} = the craft
                       whose tracks are wrong (not which hours)
    incomplete_ending  ending id when every plotted square is right but some are missing
  }

During play, CHART draws the map with the squares plotted so far, PLOT <craft> <hour> AT
<square> plots one, and UNPLOT <craft> [<hour>] takes it off. Kept in
`state.attribution` as {"craft:hour": square}.
"""

from __future__ import annotations

import re

from holmes.engine.conditions import check
from holmes.puzzles.accuse import AccusePuzzle

FILLER = {"at", "in", "on", "into", "to", "the", "square", "o'clock", "oclock", "pm", "p",
          "m", "afternoon", "evening", "hour", "at", "was", "for", "00", "of"}
NUMBERS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
           "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11",
           "twelve": "12"}
CELL = 7


def has_track(game) -> bool:
    return game.story.final.get("type") == "track"


def _spec(game) -> dict:
    return game.story.final["track"]


def known(game) -> list[str]:
    return [k for k, c in _spec(game)["craft"].items() if check(game.state, c.get("when"))]


def plotted(game) -> dict[str, str]:
    ok = set(known(game))
    return {k: v for k, v in game.state.attribution.items()
            if ":" in k and k.split(":")[0] in ok}


def slots(game) -> list[str]:
    hours = [h["id"] for h in _spec(game)["hours"]]
    return [f"{c}:{h}" for c in known(game) for h in hours]


def unplotted(game) -> list[str]:
    done = plotted(game)
    return [s for s in slots(game) if s not in done]


def squares(game) -> list[str]:
    spec = _spec(game)
    return [f"{c}{r}" for r in range(1, int(spec["rows"]) + 1) for c in spec["cols"]]


def show_chart(game) -> None:
    spec, at = _spec(game), plotted(game)
    craft, hours = spec["craft"], spec["hours"]
    marks = spec.get("marks", {})
    game.say(spec.get("title", "THE CHART"), "heading")
    cols = spec["cols"]
    lines = ["|     " + "".join(f"{c:^{CELL}}" for c in cols)]
    lines.append("|     +" + "+".join("-" * (CELL - 1) for _ in cols) + "+")
    for r in range(1, int(spec["rows"]) + 1):
        top, low = [], []
        for c in cols:
            sq = f"{c}{r}"
            top.append(f"{marks.get(sq, {}).get('short', ''):<{CELL - 1}}"[:CELL - 1])
            here = "".join(craft[k.split(":")[0]]["mark"] + k.split(":")[1]
                           for k in sorted(at) if at[k] == sq)
            if len(here) > CELL - 1:
                here = here[:CELL - 2] + "+"
            low.append(f"{here:<{CELL - 1}}")
        lines.append(f"|  {r:>2} |" + "|".join(top) + "|")
        lines.append("|     |" + "|".join(low) + "|")
        lines.append("|     +" + "+".join("-" * (CELL - 1) for _ in cols) + "+")
    game.say("\n".join(lines))
    if marks:
        key = [f"{sq} {m['name']}" for sq, m in sorted(marks.items(),
                                                        key=lambda kv: (kv[0][1:], kv[0][0]))]
        game.say("Places: " + "; ".join(key) + ".")
    for line in spec.get("legend", []):
        game.say(line)
    head = "|            " + "".join(f"{h['label']:<9}" for h in hours)
    rows = [head]
    for k in known(game):
        cells = "".join(f"{at.get(k + ':' + h['id'], '..'):<9}" for h in hours)
        rows.append(f"|  {craft[k]['name']:<10}" + cells)
    game.say("\n".join(rows))
    first = craft[known(game)[0]]["name"].upper() if known(game) else "NAME"
    game.say(f"(PLOT <name> <hour> AT <square> marks one, e.g. PLOT {first} "
             f"{hours[0]['id']} AT {cols[0]}1; UNPLOT <name> <hour> takes it off.)", "system")


def _words(text: str) -> list[str]:
    text = text.lower().replace(":", " ").replace(".", " ").replace(",", " ")
    return text.split()


def _find_craft(game, words: list[str]) -> tuple[str | None, list[str]]:
    spec = _spec(game)
    for k in known(game):
        c = spec["craft"][k]
        names = {c["name"].lower(), k} | {a.lower() for a in c.get("aliases", [])}
        for w in words:
            if w in names:
                return k, [x for x in words if x != w]
    return None, words


def _find_hour(game, words: list[str]) -> tuple[str | None, list[str]]:
    for h in _spec(game)["hours"]:
        names = {h["id"].lower()} | {a.lower() for a in h.get("aliases", [])}
        for w in words:
            if NUMBERS.get(w, w) in names or w in names:
                return h["id"], [x for x in words if x != w]
    return None, words


def plot(game, text: str) -> bool:
    words = _words(text)
    sqs = {s.lower() for s in squares(game)}
    where = [w for w in words if w in sqs]
    craft, rest = _find_craft(game, [w for w in words if w not in sqs])
    hour, rest = _find_hour(game, rest)
    if craft is None:
        names = [_spec(game)["craft"][k]["name"] for k in known(game)]
        game.fail("Plot which? (" + ", ".join(names) + ")" if names else
                  "You know of nothing to plot yet.", "system")
        return False
    if hour is None:
        game.fail("At what hour? (" + ", ".join(h["label"] for h in _spec(game)["hours"])
                  + ")", "system")
        return False
    if not where:
        game.fail("In which square? (A letter and a number, as the chart has them: "
                  f"PLOT {_spec(game)['craft'][craft]['name'].upper()} {hour} AT D3.)",
                  "system")
        return False
    game.state.attribution[f"{craft}:{hour}"] = where[-1].upper()
    show_chart(game)
    return True


def unplot(game, text: str) -> bool:
    words = _words(text)
    craft, rest = _find_craft(game, words)
    if craft is None:
        game.fail("Unplot which?", "system")
        return False
    hour, _ = _find_hour(game, rest)
    keys = [f"{craft}:{hour}"] if hour else [k for k in list(game.state.attribution)
                                             if k.startswith(craft + ":")]
    gone = [k for k in keys if game.state.attribution.pop(k, None)]
    if not gone:
        game.fail("That is not plotted.", "system")
        return False
    show_chart(game)
    return True


class TrackPuzzle(AccusePuzzle):
    def run(self) -> None:
        if not self.gate():
            return
        sp = self.spec["track"]
        if sp.get("intro"):
            self.game.say(sp["intro"])
        if not self.settle():
            return self.stop()
        answers = self.ask()
        if answers is None or not self.confirm():
            return self.stop()
        verdict = self.verdict()
        if verdict == "wrong" and sp.get("wrong_note"):
            names = [sp["craft"][k]["name"] for k in self.wrong_craft()]
            self.game.note(sp["wrong_note"].format(names=" and ".join(names)))
        if verdict != "right":
            return self.judge(sp["incomplete_ending"] if verdict == "incomplete"
                              else sp["wrong_ending"], False)
        self.conclude(answers)

    def settle(self) -> bool:
        g = self.game
        while True:
            show_chart(g)
            loose = unplotted(g)
            prompt = ("Plot the hours (PLOT name hour AT square)"
                      + ("" if self.forced() else ", or Enter to stop") + ": "
                      if loose else
                      "Enter to stand by this chart, or PLOT / UNPLOT to change it: ")
            line = g.io.read(prompt)
            if line is None:
                return False
            line = line.strip()
            if not line:
                if not loose:
                    return True
                if self.forced():
                    g.say("The committee is waiting. Plot every hour, as best you can.",
                          "system")
                    continue
                return False
            verb, _, rest = line.partition(" ")
            if verb.lower() in ("plot", "mark", "put"):
                plot(g, rest)
            elif verb.lower() in ("unplot", "unmark", "erase"):
                unplot(g, rest)
            else:
                g.say("Use PLOT name hour AT square, or UNPLOT name hour.", "system")

    def lacking(self) -> bool:
        crafts = {k.split(":")[0] for k in self.spec["track"]["answer"]}
        return super().lacking() or not crafts <= set(known(self.game))

    def wrong_craft(self) -> list[str]:
        answer, at = self.spec["track"]["answer"], plotted(self.game)
        bad = {k.split(":")[0] for k, v in at.items() if k in answer and answer[k] != v}
        return [k for k in self.spec["track"]["craft"] if k in bad]

    def verdict(self) -> str:
        if self.wrong_craft():
            return "wrong"
        answer, at = self.spec["track"]["answer"], plotted(self.game)
        return "right" if all(k in at for k in answer) else "incomplete"
