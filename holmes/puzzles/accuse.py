"""The plainest final puzzle: answer a series of multiple-choice questions.

spec:
  type = "accuse"
  when           optional condition before an accusation is allowed (user, 2026-11-27:
                 don't use it; let the player rush to a wrong answer instead)
  locked_text    shown when `when` does not hold
  wait = {when, text}   a trial only: the case is put to the jury at the closing, which
                 comes on a fixed day whatever has been found; before then ACCUSE says
                 `text` and costs nothing
  restore_on_wrong  a wrong verdict goes back to the checkpoint (the last evening)
  intro          shown before the questions
  questions = [{id, prompt, options = [{id, label, when?}]}]
                 an option with `when` is offered only once the player has found
                 what it names, so an unexplored case cannot be answered rightly
  solution = {question id: option id}
  good           ending id for the right answer
  good_when = [{when, ending}]   optional: the first that holds replaces `good`
  lead_in = {when, text, effects} or a list of them (the first whose `when` holds)
                 optional: if every answer is right while `when`
                 holds (the climax not yet played), the text plays and the effects run
                 instead of an ending; the case goes on. A `solve:ENDING` effect later
                 (at the climax) can then end the case without a second accusation.
  wrong = [{answers = {question id: option id}, ending}]   first match wins
  default_wrong  ending id when no `wrong` entry matches
  followup = {intro, prompt, options = [{id, label}], answer, right_text?, wrong_ending}
                 optional second stage, played only when every answer above is right:
                 the accusation scene (`intro`), then one more question on which the
                 case is staked. Right: `right_text`, then the good ending. Wrong:
                 `wrong_ending`. Enter at the prompt draws back, as at any question.

  wrong_track = {ending, text?}   optional, the worst ending (user, 2026-12-02): when an
                 answer is wrong and the player LACKS what the right answers need (some
                 right choice was never offered), Watson went off on the wrong track:
                 `ending` plays, and the case starts again from the very beginning
                 (`text` says so). A wrong answer given with the evidence in hand keeps
                 the usual wrong ending.
  forced_text    said when the player tries to draw back from an accusation the case
                 forced on them (the `accuse` effect: the committee sits at nine)

A wrong answer plays its bad ending in full, is counted, and returns the player to
the investigation.
"""

from __future__ import annotations

from holmes.engine.conditions import check
from holmes.engine.hints import YES


class AccusePuzzle:
    def __init__(self, game, spec: dict):
        self.game = game
        self.spec = spec

    def run(self) -> None:
        if not self.gate():
            return
        answers = self.ask()
        if answers is None or not self.confirm():
            return self.stop()
        self.conclude(answers)

    def forced(self) -> bool:
        """The case put the question (the `accuse` effect), and there is no drawing back."""
        return bool(getattr(self.game, "forced_accuse", False))

    def lacking(self) -> bool:
        """Is some right answer still not offered? Then a wrong answer is no honest
        mistake but the wrong track (the right choices were never opened)."""
        st, spec = self.game.state, self.spec
        sol = spec.get("solution") or {}
        for q in spec.get("questions", []):
            right = next((o for o in q["options"] if o["id"] == sol.get(q["id"])), None)
            if right is None or not check(st, right.get("when")):
                return True
        return False

    # --- the steps, shared with puzzles built on this one ------------------------------

    def gate(self) -> bool:
        g, spec, st = self.game, self.spec, self.game.state
        if st.solved:
            g.say("The case is closed.")
            return False
        wait = spec.get("wait")
        if wait and not check(st, wait.get("when")):
            # a trial: the case goes to the jury at the closing and not before; this is
            # not a gate on evidence (the closing comes whatever the player has found)
            g.fail(wait["text"])
            return False
        if not check(st, spec.get("when")):
            g.say(spec.get("locked_text",
                           "You turn the matter over, but you have not yet facts enough to "
                           "build upon. Better to look further."))
            return False
        if spec.get("intro"):
            g.say(spec["intro"])
        return True

    def stop(self) -> None:
        self.game.say("You decide to gather more facts before committing yourself.")

    def ask(self) -> dict | None:
        st, answers = self.game.state, {}
        for q in self.spec["questions"]:
            opts = [o for o in q["options"] if check(st, o.get("when"))]
            choice = self.choose(q["prompt"], opts)
            if choice is None:
                return None
            answers[q["id"]] = choice
        return answers

    def confirm(self) -> bool:
        if self.forced():
            return True                      # the committee has it, word for word
        confirm = self.game.io.read("Is that your final word? (y/n) ")
        return (confirm or "").strip().lower() in YES

    def conclude(self, answers: dict) -> None:
        ending, good = self.ending_for(answers)
        leads = self.spec.get("lead_in") or []
        leads = leads if isinstance(leads, list) else [leads]
        lead = next((v for v in leads if check(self.game.state, v.get("when"))), None)
        if good and lead:
            # Right, but the case is not over: the climax is still to be played, and a
            # right answer leads into it, never around it (user, 2026-11-30). Not a wrong
            # conclusion; the effects start it (and should take its checkpoint).
            g = self.game
            g.say(lead["text"])
            g.apply(lead.get("effects"))
            return
        fu = self.spec.get("followup")
        if good and fu:
            g = self.game
            g.say(fu["intro"])
            choice = self.choose(fu["prompt"], fu["options"])
            if choice is None:
                return self.stop()
            if choice != fu["answer"]:
                return self.judge(fu["wrong_ending"], False)
            if fu.get("right_text"):
                g.say(fu["right_text"])
        self.judge(ending, good)

    def ending_for(self, answers: dict) -> tuple[str, bool]:
        spec = self.spec
        if all(answers.get(k) == v for k, v in spec["solution"].items()):
            # the good ending may depend on how the case was played (good_when: first
            # {when, ending} that holds), e.g. whether the last victim was saved in person
            for v in spec.get("good_when", []):
                if check(self.game.state, v.get("when")):
                    return v["ending"], True
            return spec["good"], True
        for w in spec.get("wrong", []):
            if all(answers.get(k) == v for k, v in w["answers"].items()):
                return w["ending"], False
        return spec["default_wrong"], False

    def judge(self, ending: str, good: bool) -> None:
        g, st = self.game, self.game.state
        track = self.spec.get("wrong_track")
        if not good and track and self.lacking():
            # off on the wrong track: the worst ending, and the case begins again
            g.show_ending(track["ending"])
            st.wrong += 1
            g.note(track.get("text", f"[Watson went off on the wrong track. Wrong conclusions "
                                     f"so far: {st.wrong}. The case begins again from the "
                                     "start.]").format(wrong=st.wrong))
            g.io.read("Press Enter to begin the case again. ")
            g.restart_case()
            return
        g.show_ending(ending)
        if good:
            g.case_closed()
            return
        st.wrong += 1
        g.note(f"[That was not the truth of the matter. Wrong conclusions so far: {st.wrong}. "
               "The case is still open.]")
        g.io.read("Press Enter to return to the investigation. ")
        if self.spec.get("restore_on_wrong") and st.checkpoint:
            # a trial's verdict: back to the start of the last day, knowing what was learned
            st.restore_checkpoint()
            if self.spec.get("restore_text"):
                g.note(self.spec["restore_text"])   # where the player is, and what to do
        g.describe_room()

    def choose(self, prompt: str, opts: list[dict]) -> str | None:
        g = self.game
        g.say(prompt, "heading")
        g.io.raw("\n".join(f"  {i}. {o['label']}" for i, o in enumerate(opts, 1)) + "\n")
        forced = self.forced()
        while True:
            line = g.io.read("Your answer (a number): " if forced
                             else "Your answer (a number, or Enter to stop): ")
            if line is None:
                return None
            if not line.strip():
                if forced:
                    g.say(self.spec.get("forced_text", "There is no drawing back now. "
                                        "Choose one of the numbers above."), "system")
                    continue
                return None
            line = line.strip().lower()
            if line.isdigit() and 1 <= int(line) <= len(opts):
                return opts[int(line) - 1]["id"]
            words = line.split()
            hits = [o for o in opts if all(w in o["label"].lower() for w in words)]
            if len(hits) == 1:
                return hits[0]["id"]
            g.say("Choose one of the numbers above.", "system")
