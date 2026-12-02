"""Playfair telegrams: wires in the Playfair cipher, read by hand from a keyword square.

The case (not the final) carries the spec, since reading happens during play:

  case.playfair = {
    wires = {wid: {deal = clue id, label = "Handed in at the West Strand, 2 May, 11:58 p.m.",
                   groups = "the cipher text as sent, in groups of five",
                   text = "what it says", key = keyword (for the validator only),
                   clue = clue id noted when it is first read rightly}}
  }

A wire is dealt when its clue is noted; letters go in the order dealt. During play, WIRES
lists the wires found, WIRES <letter> shows one with its letters split into pairs,
SQUARE <keyword> draws the Playfair square that keyword makes (a tool, like a pencil: it
never says whether the keyword is right), and DECODE <letter> AS <words> tries a reading.
A reading is checked letter for letter, with J counted as I and the X's that Playfair
puts between doubled letters and at the end left out. Readings are kept in
`state.decoded`.
"""

from __future__ import annotations

ALPHABET = "ABCDEFGHIKLMNOPQRSTUVWXYZ"          # J is written as I


def has_playfair(game) -> bool:
    return "playfair" in game.story.case


def _spec(game) -> dict:
    return game.story.case["playfair"]


def letters(s: str) -> str:
    return "".join("I" if ch == "J" else ch for ch in s.upper() if ch.isalpha())


def square(keyword: str) -> str:
    out = ""
    for ch in letters(keyword) + ALPHABET:
        if ch not in out:
            out += ch
    return out


def pairs(plain: str) -> list[str]:
    """Plain text as Playfair digraphs: an X between doubled letters, and at the end."""
    s, out, i = letters(plain), [], 0
    while i < len(s):
        a = s[i]
        b = s[i + 1] if i + 1 < len(s) else ""
        if not b:
            out.append(a + "X")
            i += 1
        elif a == b:
            out.append(a + "X")
            i += 1
        else:
            out.append(a + b)
            i += 2
    return out


def _shift(sq: str, a: str, b: str, d: int) -> str:
    ra, ca = divmod(sq.index(a), 5)
    rb, cb = divmod(sq.index(b), 5)
    if ra == rb:
        return sq[ra * 5 + (ca + d) % 5] + sq[rb * 5 + (cb + d) % 5]
    if ca == cb:
        return sq[((ra + d) % 5) * 5 + ca] + sq[((rb + d) % 5) * 5 + cb]
    return sq[ra * 5 + cb] + sq[rb * 5 + ca]


def encipher(plain: str, keyword: str) -> str:
    sq = square(keyword)
    return "".join(_shift(sq, p[0], p[1], 1) for p in pairs(plain))


def decipher(cipher: str, keyword: str) -> str:
    sq, c = square(keyword), letters(cipher)
    return "".join(_shift(sq, c[i], c[i + 1], -1) for i in range(0, len(c) - 1, 2))


def bare(s: str) -> str:
    """Letters as a reader would compare them: J as I, the X's left out."""
    return letters(s).replace("X", "")


def groups_of(s: str, n: int) -> str:
    s = letters(s)
    return " ".join(s[i:i + n] for i in range(0, len(s), n))


# --- the wires found ---------------------------------------------------------------------------

def deals(w: dict) -> list[str]:
    """The clues that deal a wire: one, or a list where copies come from more than one
    source."""
    d = w.get("deal")
    return d if isinstance(d, list) else [d]


def dealt(game) -> list[str]:
    wires = _spec(game).get("wires", {})
    out: list[str] = []
    for clue in game.state.clues:
        out += [w for w, v in wires.items() if clue in deals(v) and w not in out]
    return out


def letter_of(game) -> dict[str, str]:
    return {w: "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i] for i, w in enumerate(dealt(game))}


def _wire_lines(game, wid: str, ch: str, full: bool) -> list[str]:
    w = _spec(game)["wires"][wid]
    lines = [f"| {ch}  {w['label']}", f"|      {groups_of(w['groups'], 5)}"]
    if full:
        lines.append(f"|      in pairs: {groups_of(w['groups'], 2)}")
    if wid in game.state.decoded:
        lines.append(f'|      reads: "{w["text"].upper()}"')
    elif not full:
        lines.append("|      not yet read")
    return lines


def show_wires(game, text: str = "") -> bool:
    lets = letter_of(game)
    if not lets:
        game.fail("I have not a single cipher telegram to my name yet.")
        return False
    by_letter = {v: k for k, v in lets.items()}
    picked = [c for c in text.upper() if c.isalpha()]
    if picked and text.strip().lower() != "all":
        bad = [c for c in picked if c not in by_letter]
        if bad:
            game.fail(f"There is no wire {bad[0]} among those I have.", "system")
            return False
        wids = [by_letter[c] for c in dict.fromkeys(picked)]
        full = True
    else:
        wids, full = list(lets), False
    game.say("CIPHER WIRES", "heading")
    game.say("\n".join(sum((_wire_lines(game, w, lets[w], full) for w in wids), [])))
    game.say("(WIRES <letter> shows one in pairs; SQUARE <keyword> draws the square a "
             "keyword makes; DECODE <letter> AS <words> tries a reading.)", "system")
    return True


def show_square(game, text: str) -> bool:
    word = letters(text)
    if not word:
        game.fail("Square for which keyword? (For example: SQUARE MONARCHY. The keyword's "
                  "letters go first, each once, then the rest of the alphabet in order, "
                  "with I and J sharing a square.)", "system")
        return False
    sq = square(word)
    game.state.flags.add("pfsq:" + sq)        # the squares drawn: a reading needs its own
    kept = "".join(dict.fromkeys(word))
    lines = [f"| The square for {text.strip().upper()}:", "|"]
    lines += ["|        " + "  ".join(sq[r * 5:(r + 1) * 5]) for r in range(5)]
    game.say("\n".join(lines))
    # a worked example from this very square: the corners of a box, a row, a column
    box = sq[0] + sq[6], sq[1] + sq[5]
    row = sq[1] + sq[3], sq[0] + sq[2]
    col = sq[5] + sq[15], sq[0] + sq[10]
    game.say(f"(The keyword gives {kept}; then the alphabet runs on, leaving out what the "
             "keyword used.\n"
             "To read a wire, take its letters two at a time and find both letters of the "
             "pair in the square. They need not be near each other.\n"
             f"  - Two corners of a box (different row, different column): for each letter, "
             f"keep to its own row and take the letter in the other one's column. "
             f"Here, {box[0]} reads {box[1]}.\n"
             f"  - The same row: take the letter just to the LEFT of each, going round to "
             f"the far end from the first column. Here, {row[0]} reads {row[1]}.\n"
             f"  - The same column: take the letter just ABOVE each, going round to the "
             f"bottom from the top row. Here, {col[0]} reads {col[1]}.\n"
             "Then drop the X's put between doubled letters and at the end, and find the "
             "gaps between the words yourself.)", "system")
    return True


def note_item_wire(game, clue: str | None) -> None:
    """Examining a wire shows it, with the letter WIRES uses."""
    if not clue or not has_playfair(game):
        return
    wires = _spec(game).get("wires", {})
    lets = letter_of(game)
    picked = [lets[w] for w, v in wires.items() if clue in deals(v) and w in lets]
    if picked:
        show_wires(game, "".join(picked))


def decode(game, text: str) -> bool:
    words = text.split()
    lets = letter_of(game)
    if not lets:
        game.fail("I have no cipher telegrams to read.", "system")
        return False
    if not words:
        game.fail("Read which wire, and how? (For example: DECODE A AS THE WORDS YOU READ.)",
                  "system")
        return False
    by_letter = {v: k for k, v in lets.items()}
    first = words[0].upper()
    if first in ("WIRE", "TELEGRAM") and len(words) > 1:
        words, first = words[1:], words[1].upper()
    if len(first) != 1 or first not in by_letter:
        game.fail(f"There is no wire {first} among those I have." if len(first) == 1
                  else "Give the wire's letter first: e.g. DECODE A AS ...", "system")
        return False
    wid, rest = by_letter[first], words[1:]
    if rest and rest[0].lower() in ("as", "to", "reads", "is"):
        rest = rest[1:]
    if not rest:
        game.fail("Give the words you read, after the letter.", "system")
        return False
    w = _spec(game)["wires"][wid]
    mine, target = bare(" ".join(rest)), bare(w["text"])
    if mine == target and "pfsq:" + square(w["key"]) not in game.state.flags:
        # a guess from the news is no reading: the wire is read only from its square
        game.fail("It might say that; but I should not like to swear to any reading until I "
                  "had drawn the square the wire was made with, and read it off pair by pair.",
                  "system")
        return False
    if mine == target:
        new = wid not in game.state.decoded
        if new:
            game.state.decoded.append(wid)
        game.say(f'I wrote it out fair under the cipher: "{w["text"].upper()}"')
        if new and w.get("clue"):
            game.add_clue(w["clue"])
        return True
    if len(mine) != len(target):
        game.fail(f"That cannot be it: you have read {len(mine)} letter"
                  f"{'s' if len(mine) != 1 else ''}, and the wire holds {len(target)}, "
                  "leaving out the X's.", "system")
    else:
        game.fail("The count is right, but I tried it every way, and that is not what it "
                  "says.", "system")
    return False
