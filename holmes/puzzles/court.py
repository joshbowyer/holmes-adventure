"""Court: a sitting of a trial, played as a scene.

The case carries the sittings:

  case.sittings = {
    sid: {
      title       heading ("The Central Criminal Court: Monday, the first day")
      intro       what happens before the witnesses (the opening speech)
      witnesses = [{
        who       the character in the box (for the name)
        when      optional: called only if this holds (a defence witness found in play)
        evidence  what the witness says in chief
        effects   optional: run after the evidence (a fact now before the jury)
        recall    optional: true for a witness recalled by the defence, who is called
                  only if one of his questions is open
        limit     how many questions the defence may put (default 2)
        questions = [{id, label, when, text, effects}]
                  the questions the defence may put: offered only while `when` holds
                  and not yet asked. A question asked is remembered (flag `asked_ID`).
        none      optional: said when the defence has nothing to ask
      }]
      outro       what happens after the last witness
      effects     run at the end (move the player, turn the clock, start the closing)
    }
  }

The effect `sitting:SID` plays one. The player picks each question by its number or
words from its label, or Enter for no more questions of this witness.
"""

from __future__ import annotations

from holmes.engine.conditions import check
from holmes.engine.hints import YES


def _choose(game, opts: list[dict], limit_left: int) -> dict | None:
    g = game
    g.io.raw("\n".join(f"  {i}. {o['label']}" for i, o in enumerate(opts, 1)) + "\n")
    while True:
        line = g.io.read(f"Your question ({limit_left} left; a number, NOTEBOOK, or Enter for "
                         "no more): ")
        if line is None:
            return None
        if not line.strip():
            # a stray Enter must not throw away a witness who cannot be recalled
            sure = g.io.read("No more questions for this witness? (y/n) ")
            if sure is None or sure.strip().lower() in YES:
                return None
            continue
        line = line.strip().lower()
        if line in ("notebook", "notes", "note", "nb"):
            g.handle("notebook")
            g.io.raw("\n".join(f"  {i}. {o['label']}" for i, o in enumerate(opts, 1)) + "\n")
            continue
        if line.isdigit():
            if 1 <= int(line) <= len(opts):
                return opts[int(line) - 1]
            g.say("Choose one of the numbers above.", "system")
            continue
        words = line.split()
        hits = [o for o in opts if all(w in o["label"].lower() for w in words)]
        if len(hits) == 1:
            return hits[0]
        g.say("Choose one of the numbers above, or press Enter for no more questions.",
              "system")


def run_sitting(game, sid: str) -> None:
    g, st = game, game.state
    sitting = g.story.case["sittings"][sid]
    counsel = g.story.case.get("counsel", "Counsel for the defence")
    g.say(sitting.get("title", "THE COURT"), "heading")
    if sitting.get("intro"):
        g.say(sitting["intro"])
    for w in sitting.get("witnesses", []):
        if not check(st, w.get("when")):
            continue
        def open_questions():
            return [q for q in w.get("questions", [])
                    if check(st, q.get("when")) and f"asked_{q['id']}" not in st.flags]
        if w.get("recall") and not open_questions():
            continue                         # recalled only if there is something to put
        who = g.story.characters.get(w.get("who"), {}).get("name", w.get("who", ""))
        g.say(f"THE WITNESS: {who.upper()}", "title")
        if w.get("evidence"):
            g.say(w["evidence"])
        g.apply(w.get("effects"))
        left = int(w.get("limit", 2))
        asked_any = False
        while left > 0:
            opts = open_questions()
            if not opts:
                break
            if not asked_any:
                g.say(f"{counsel} rose to cross-examine, and glanced back at me for his "
                      "questions.", "system")
            q = _choose(g, opts, left)
            if q is None:
                break
            asked_any = True
            left -= 1
            st.flags.add(f"asked_{q['id']}")
            g.say(q["text"])
            g.apply(q.get("effects"))
        if not asked_any:
            g.say(w.get("none", f"\"No questions, my lord,\" said {counsel}, and {who} "
                                 "stepped down."))
    if sitting.get("outro"):
        g.say(sitting["outro"])
    g.apply(sitting.get("effects"))
