"""Dating photographs: say when each plate was really taken, then answer.

spec: everything an `accuse` spec has, plus
  shadows = {
    intro          shown before the board, when the player accuses
    plates = {pid: {deal = clue id, label = "what the plate shows",
                    noted = "the time as the photographer's book gives it"}}
                   a plate is dealt when its clue is noted; letters go in the order dealt
    answer = {pid: "3:05" | "another day"}   the true time of each plate, or "another
                   day" for a plate not taken on the day in question
    tolerance      minutes either way a stated time may be out (default 7)
    wrong_ending   ending id when any plate is dated wrongly
    incomplete_ending   optional: ending id when every plate found is dated rightly
                   but some were never found (else wrong_ending)
  }

During play, PLATES lists the plates found, with the time the book gives and the time
the player has fixed; DATE <letter> AT <time> fixes one, DATE <letter> ANOTHER DAY says
it was not taken that day, and DATE <letter> NONE clears it. Kept in `state.attribution`.
How the true time is worked out (shadows, a table of the sun) is the case's business:
the engine only keeps and judges the answers.
"""

from __future__ import annotations

import re

from holmes.puzzles.accuse import AccusePuzzle

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
OTHER = "another day"
OTHER_WORDS = {"another day", "other day", "different day", "another", "not that day",
               "not on that day", "a different day", "some other day", "elsewhen"}
CLEAR = {"none", "nothing", "clear", "unknown", "blank"}


def has_shadows(game) -> bool:
    return game.story.final.get("type") == "shadows"


def _spec(game) -> dict:
    return game.story.final["shadows"]


def dealt(game) -> list[str]:
    plates = _spec(game)["plates"]
    out: list[str] = []
    for clue in game.state.clues:
        out += [p for p, v in plates.items() if v["deal"] == clue and p not in out]
    return out


def letter_of(game) -> dict[str, str]:
    return {pid: LETTERS[i] for i, pid in enumerate(dealt(game))}


def minutes(text: str) -> int | None:
    """'3:05', '3 05', '3.05', '305', '15:05' -> minutes after noon (afternoon assumed
    for 1 to 11 o'clock, as a garden-party plate would be)."""
    m = re.fullmatch(r"\s*(\d{1,2})(?:\s*[:. ]\s*(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\s*", text)
    if not m:
        m2 = re.fullmatch(r"\s*(\d{1,2})(\d{2})\s*", text)
        if not m2:
            return None
        h, mi = int(m2.group(1)), int(m2.group(2))
    else:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
    if mi > 59 or h > 23:
        return None
    if h < 12:
        h += 12 if h != 12 else 0
    return h * 60 + mi


def clock(mins: int) -> str:
    h, m = divmod(mins, 60)
    return f"{(h - 1) % 12 + 1}:{m:02d}"


def stated(game, pid: str) -> str | None:
    return game.state.attribution.get(pid)


def show_board(game) -> None:
    letters = letter_of(game)
    plates = _spec(game)["plates"]
    game.say("PLATES", "heading")
    if not letters:
        game.say("I have not yet a single plate to date.")
        return
    lines = []
    for pid, letter in letters.items():
        p = plates[pid]
        mine = stated(game, pid)
        mine = "another day" if mine == OTHER else (f"at {mine}" if mine else "not yet dated")
        lines.append(f"|   {letter}  {p['label']}")
        lines.append(f"|      the book says {p['noted']}; I make it {mine}")
    game.say("\n".join(lines))
    game.say("(DATE <letter> AT <time> fixes when a plate was really taken: e.g. DATE A AT "
             "3:05. DATE <letter> ANOTHER DAY says it was not taken that day at all; DATE "
             "<letter> NONE clears it.)", "system")


def date(game, text: str) -> bool:
    letters = {v: k for k, v in letter_of(game).items()}
    if not letters:
        game.fail("I have no plates to date.", "system")
        return False
    words = text.strip().lower().replace(",", " ").split()
    words = [w for w in words if w not in ("plate", "the", "was", "taken", "is")]
    if len(words) < 2 or words[0].upper() not in letters:
        bad = words[0].upper() if words else ""
        game.fail(f"There is no plate {bad}." if bad and len(bad) == 1 else
                  "Say which plate and when: e.g. DATE A AT 3:05, or DATE A ANOTHER DAY.",
                  "system")
        return False
    pid, rest = letters[words[0].upper()], words[1:]
    if rest and rest[0] in ("at", "for", "to"):
        rest = rest[1:]
    phrase = " ".join(rest)
    if phrase in CLEAR:
        game.state.attribution.pop(pid, None)
    elif phrase in OTHER_WORDS or phrase.replace("on ", "", 1) in OTHER_WORDS:
        game.state.attribution[pid] = OTHER
    else:
        mins = minutes(phrase)
        if mins is None:
            game.fail("Give the time as the clock would show it: e.g. DATE A AT 3:05.",
                      "system")
            return False
        game.state.attribution[pid] = clock(mins)
    show_board(game)
    return True


def right(game, pid: str) -> bool | None:
    """True if this plate is dated rightly, False if wrongly, None if not dated."""
    sp, mine = _spec(game), stated(game, pid)
    if mine is None:
        return None
    truth = sp["answer"][pid]
    if truth == OTHER or mine == OTHER:
        return truth == mine
    return abs(minutes(truth) - minutes(mine)) <= sp.get("tolerance", 7)


def plates_dealt_by(game, clue: str | None) -> list[str]:
    if not clue or not has_shadows(game):
        return []
    return [p for p, v in _spec(game)["plates"].items() if v["deal"] == clue]


def note_item_plate(game, clue: str | None) -> None:
    """Examining a plate or print says which letter it has."""
    if not plates_dealt_by(game, clue):
        return
    pids = [p for p in plates_dealt_by(game, clue) if p in dealt(game)]
    letters = letter_of(game)
    for pid in pids:
        game.say(f"(This is plate {letters[pid]}. PLATES lists all you have found; DATE "
                 f"{letters[pid]} AT <time> says when it was really taken.)", "system")


class ShadowsPuzzle(AccusePuzzle):
    def run(self) -> None:
        if not self.gate():
            return
        sp = self.spec["shadows"]
        if sp.get("intro"):
            self.game.say(sp["intro"])
        if not self.settle():
            return self.stop()
        answers = self.ask()
        if answers is None or not self.confirm():
            return self.stop()
        verdict = self.verdict()
        if verdict != "right":
            return self.judge(sp.get("incomplete_ending", sp["wrong_ending"])
                              if verdict == "incomplete" else sp["wrong_ending"], False)
        self.judge(*self.ending_for(answers))

    def settle(self) -> bool:
        g = self.game
        while True:
            show_board(g)
            loose = [p for p in dealt(g) if stated(g, p) is None]
            prompt = ("Date each plate (DATE letter AT time, or DATE letter ANOTHER DAY), "
                      "or Enter to stop: " if loose else
                      "Enter to stand by these, or DATE letter AT time to change one: ")
            line = g.io.read(prompt)
            if line is None:
                return False
            line = line.strip()
            if not line:
                return not loose
            verb, _, rest = line.partition(" ")
            if verb.lower() in ("date", "fix"):
                date(g, rest)
            else:
                g.say("Use DATE letter AT time, or DATE letter ANOTHER DAY.", "system")

    def verdict(self) -> str:
        g, answer = self.game, self.spec["shadows"]["answer"]
        found = dealt(g)
        marks = [right(g, p) for p in found]
        if any(m is False for m in marks):
            return "wrong"
        if len(found) == len(answer) and all(marks):
            return "right"
        return "incomplete"
