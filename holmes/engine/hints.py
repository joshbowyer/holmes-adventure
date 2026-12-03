"""Hints bought with coins found by exploring.

Story `hints` are an ordered list of steps: {id, when, done, texts[]}. The hint offered
is the first step whose `when` holds and whose `done` does not, so a coin is never
spent on something the player has already found or solved. Each purchase on the same
step reveals the next, plainer text; once all are bought, the last is repeated free.

A step may also have `parts`: [{done, text}]. They make its plainest tier, after
`texts`, and only the parts not yet done are given, so the plain instructions never
repeat what the player has already found.
"""

from __future__ import annotations

from holmes.engine.conditions import check
from holmes.engine.story import as_list

YES = {"y", "yes", "aye", "yea", "ok", "very well"}


def ready(game) -> bool:
    """Has the player found everything that the right answers to the final questions
    are gated on? Then the hints should stop sending them back over old ground."""
    if not any(h.get("ready") and check(game.state, h.get("when")) for h in game.story.hints):
        return False                     # only for a case that has a reckoning step for it,
                                         # and only once its `when` holds (after a climax)
    final = game.story.final
    sol = final.get("solution")
    if not sol or not final.get("questions"):
        return False
    for q in final["questions"]:
        right = next((o for o in q["options"] if o["id"] == sol.get(q["id"])), None)
        if right is None or not check(game.state, right.get("when")):
            return False
    return True


def needed_clues(game) -> set[str]:
    """Clues named in the `when` of right final answers not yet offered: what the
    solution still waits on."""
    final, st = game.story.final, game.state
    sol, out = final.get("solution") or {}, set()
    for q in final.get("questions", []):
        right = next((o for o in q["options"] if o["id"] == sol.get(q["id"])), None)
        if right and not check(st, right.get("when")):
            for part in as_list(right.get("when")):
                for alt in part.split("|"):
                    alt = alt.strip()
                    if alt.startswith("clue:"):
                        out.add(alt[5:])
    return out


def _step_clues(h: dict) -> set[str]:
    conds = as_list(h.get("done")) + [p.get("done") for p in h.get("parts", [])]
    return {a.strip()[5:] for c in conds for part in as_list(c) for a in part.split("|")
            if a.strip().startswith("clue:")}


def current_hint(game) -> dict | None:
    st, hints = game.state, game.story.hints

    def open_(h):
        return check(st, h.get("when")) and not (h.get("done") and check(st, h["done"]))

    if any(h.get("ready") for h in hints):
        # A case that opts in follows the player, not the list (user, 2026-11-30, on the
        # Mint: "hints shouldn't be forced to run in order").
        if ready(game):
            # every right answer can be given: the reckoning, not old ground; but once
            # every tier of it is bought, what is still unfound (user, 2026-12-02: the
            # last bouquet's missing flower could not be had from a hint)
            for h in hints:
                if h.get("ready") and check(st, h.get("when")):
                    if st.hint_levels.get(h["id"], 0) < len(tiers(game, h)):
                        return h
                    break
            for h in hints:
                if open_(h) and not h.get("ready"):
                    return h
            for h in hints:
                if h.get("ready") and check(st, h.get("when")):
                    return h
        if len(st.clues) * 2 >= len(game.story.clues):
            # well into the case: first what the solution still waits on...
            need = needed_clues(game)
            for h in hints:
                if open_(h) and not h.get("ready") and _step_clues(h) & need:
                    return h
            # ...then what the player's progress has opened, before early survey steps
            for h in hints:
                if open_(h) and h.get("when") and not h.get("ready"):
                    return h
    for h in hints:
        if open_(h) and not h.get("ready"):
            return h
    for h in hints:
        if h.get("ready") and check(st, h.get("when")):
            return h
    return None


def tiers(game, h: dict) -> list[str]:
    texts = list(as_list(h.get("texts", [])))
    parts = h.get("parts")
    if parts:
        done = [p for p in parts if check(game.state, p.get("done"))]
        if done:
            # part of the step is done already, so the vaguer tiers (which speak of the
            # whole step) would only tell the player what they know: go to what is left
            texts = []
        todo = [p["text"] for p in parts if p not in done]
        texts.append('"' + " ".join(todo or [p["text"] for p in parts]) + '"')
    return texts


def give_hint(game) -> None:
    story, st = game.story, game.state
    case = story.case
    if ready(game):
        game.note(case.get("hint_ready", "[You have found everything the answers need. "
                                         "You may ACCUSE whenever you are ready; a hint "
                                         "now will only help you put it together.]"))
    h = current_hint(game)
    if h is None:
        game.say(case.get("hint_none",
                          "There is nothing more to be had from hints. You have the facts; "
                          "put them together."))
        return
    texts = tiers(game, h)
    bought = st.hint_levels.get(h["id"], 0)
    if bought >= len(texts):
        game.note("[You have already bought every hint for this step. Repeating the last:]")
        game.say(texts[-1])
        return
    coin = story.coin_name()
    if st.coins < 1:
        game.say(case.get("hint_broke", f"You have no {story.coin_name(2)} to spend. "
                                        "Explore further; they turn up in odd places."))
        return
    answer = game.io.read(f"Spend a {coin} on a hint? You have {st.coins}. (y/n) ")
    if (answer or "").strip().lower() not in YES:
        game.say(f"You keep your {coin}.")
        return
    st.coins -= 1
    st.hints_bought += 1
    st.hint_levels[h["id"]] = bought + 1
    if case.get("hint_intro"):
        game.say(case["hint_intro"])
    game.say(texts[bought])
    if bought + 1 < len(texts):
        game.note("[If that is not enough, another hint on this will be plainer.]")
