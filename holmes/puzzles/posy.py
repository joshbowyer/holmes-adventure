"""The language of flowers: bouquets read by hand from floral handbooks that disagree.

The case (not the final) carries the spec, since reading happens during play:

  case.posies = {
    books = {bid: {deal = clue id (or a list), name = "The Posy Ring", aliases = [...],
                   preface = "what the book says of itself, shown with its table",
                   entries = [{names = ["Mountain Ash", "Rowan"], meaning = "...",
                               keys = ["safe"], flowers = ["rowan"]}]}},
    bouquets = {qid: {deal = clue id (or a list), label = "Thursday 19 March",
                      ribbon = "white ribbon, the bow at the left",
                      flowers = [{id = "rowan", text = "a sprig of rowan",
                                  when = condition, unknown = "a word blotted out"}],
                      readings = {bid: "the reading, as Watson writes it out"},
                      clues = {bid: clue id noted when it is first read by that book}}}
  }

A book's entry stands for the bouquet flowers listed in its `flowers`; an entry with no
`flowers` is one the case never uses (a book has many). A flower that a book has no entry
for is simply not in that book. During play BOUQUETS lists the bouquets found, BOUQUET
<letter> shows one, HANDBOOKS lists the books found, HANDBOOK <book> shows a book's table,
LOOK UP <flower> IN <book> one entry, and DECODE <letter> BY <book> AS <words> tries a
reading: it must give, in order, one of the `keys` of each flower's entry in that book
(flowers the book has not are passed over). Any book's reading is accepted: which book
the sender used is for the player to decide. Readings are kept in `state.decoded` as
"qid:bid".
"""

from __future__ import annotations

from holmes.engine.conditions import check

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"]


def has_posies(game) -> bool:
    return "posies" in game.story.case


def _spec(game) -> dict:
    return game.story.case["posies"]


def _as_list(v) -> list:
    return v if isinstance(v, list) else [v]


def words(s: str) -> list[str]:
    return "".join(ch if ch.isalnum() else " " for ch in s.lower()).split()


def _dealt(game, table: str) -> list[str]:
    things = _spec(game).get(table, {})
    out: list[str] = []
    for clue in game.state.clues:
        out += [k for k, v in things.items() if clue in _as_list(v.get("deal")) and k not in out]
    return out


def bouquets_found(game) -> list[str]:
    return _dealt(game, "bouquets")


def books_found(game) -> list[str]:
    return _dealt(game, "books")


def letter_of(game) -> dict[str, str]:
    return {q: LETTERS[i] for i, q in enumerate(bouquets_found(game))}


# --- books -------------------------------------------------------------------------------

def entry_for(book: dict, flower: str) -> dict | None:
    return next((e for e in book.get("entries", []) if flower in e.get("flowers", [])), None)


def _book_names(game, bid: str) -> list[str]:
    b = _spec(game)["books"][bid]
    return [" ".join(words(n)) for n in [b["name"]] + b.get("aliases", [])]


def find_book(game, phrase: str, quiet: bool = False) -> str | None:
    """A book found, by its name or an alias (all the words typed must be in one name)."""
    ws = [w for w in words(phrase) if w not in ("the", "a", "book", "handbook")]
    if not ws:
        return None
    hits = []
    for bid in books_found(game):
        for n in _book_names(game, bid):
            if " ".join(ws) == n or all(w in n.split() for w in ws):
                hits.append(bid)
                break
    if len(hits) == 1:
        return hits[0]
    if not quiet:
        if hits:
            game.fail("Which book do you mean? " + "; ".join(
                _spec(game)["books"][b]["name"] for b in hits) + ".", "system")
        else:
            game.fail(f"I have no notes of a flower book called that. (HANDBOOKS lists the ones I have.)",
                      "system")
    return None


def show_books(game, text: str = "") -> bool:
    found = books_found(game)
    if not found:
        game.fail("I have not looked into a single book of the language of flowers yet.")
        return False
    if text.strip():
        bid = find_book(game, text)
        return bid is not None and show_book(game, bid)
    books = _spec(game)["books"]
    game.say("FLOWER BOOKS", "heading")
    game.say("\n".join(f"|  {books[b]['name']}" for b in found))
    game.say("(HANDBOOK <name> shows a book's table; LOOK UP <flower> IN <book> finds one "
             "flower in it.)", "system")
    return True


def show_book(game, bid: str) -> bool:
    b = _spec(game)["books"][bid]
    game.say(b["name"].upper(), "heading")
    if b.get("preface"):
        game.say(b["preface"])
    rows = sorted(b.get("entries", []), key=lambda e: e["names"][0].lower())
    width = max(len(", or ".join(e["names"])) for e in rows) if rows else 0
    width = min(width, 34)
    lines = []
    for e in rows:
        name = ", or ".join(e["names"])
        if len(name) > width:
            lines.append(f"|  {name}")
            lines.append(f"|  {'':{width}}   {e['meaning']}")
        else:
            lines.append(f"|  {name:{width}}   {e['meaning']}")
    game.say("\n".join(lines))
    return True


def look_up(game, text: str) -> bool:
    ws = words(text)
    if "in" not in ws:
        game.fail("Look it up in which book? (LOOK UP <flower> IN <a book from HANDBOOKS>.)",
                  "system")
        return False
    i = len(ws) - 1 - ws[::-1].index("in")
    flower, book = " ".join(w for w in ws[:i] if w not in ("up", "the", "a")), " ".join(ws[i + 1:])
    if not books_found(game):
        game.fail("I have no flower book to look anything up in.")
        return False
    bid = find_book(game, book)
    if bid is None:
        return False
    if not flower:
        game.fail("Look up which flower?", "system")
        return False
    b = _spec(game)["books"][bid]
    fw = flower.split()
    hits = [e for e in b.get("entries", [])
            if any(" ".join(words(n)) == flower or all(w in words(n) for w in fw)
                   for n in e["names"])]
    if not hits:
        game.say(f"I went through {b['name']} from end to end: there is nothing in it under "
                 f"\"{flower}\".")
        return True
    for e in hits:
        game.say(f"{b['name']}: {', or '.join(e['names'])}: \"{e['meaning']}\"")
    return True


# --- bouquets -----------------------------------------------------------------------------

def flower_known(game, f: dict) -> bool:
    return check(game.state, f.get("when"))


def _bouquet_lines(game, qid: str, ch: str) -> list[str]:
    q = _spec(game)["bouquets"][qid]
    flowers = [f["text"] if flower_known(game, f) else f.get("unknown", "[blotted]")
               for f in q["flowers"]]
    lines = [f"| {ch}  {q['label']}", f"|      {'; '.join(flowers)}"]
    if q.get("ribbon"):
        lines.append(f"|      {q['ribbon']}")
    books = _spec(game)["books"]
    for bid in books:
        if f"{qid}:{bid}" in game.state.decoded:
            lines.append(f"|      by {books[bid]['name']}: \"{q['readings'][bid]}\"")
    return lines


def show_bouquets(game, text: str = "") -> bool:
    lets = letter_of(game)
    if not lets:
        game.fail("I have not a single one of the bouquets set down yet: I need each one's "
                  "flowers, in their order, written down somewhere. (DECODE and BOUQUET take a "
                  "bouquet's letter, A, B, C..., as BOUQUETS lists them.)")
        return False
    by_letter = {v: k for k, v in lets.items()}
    picked = [c for c in text.upper() if c.isalpha()]
    if picked and text.strip().lower() != "all":
        bad = [c for c in picked if c not in by_letter]
        if bad:
            game.fail(f"There is no bouquet {bad[0]} among those I have set down.", "system")
            return False
        qids = [by_letter[c] for c in dict.fromkeys(picked)]
    else:
        qids = list(lets)
    game.say("THE BOUQUETS", "heading")
    game.say("\n".join(sum((_bouquet_lines(game, q, lets[q]) for q in qids), [])))
    game.say("(The flowers go from the left, as the orders give them. The letter before each "
             "bouquet is its label: DECODE <bouquet's letter> BY <book> AS <words> tries a "
             "reading, e.g. DECODE A BY <book> AS <what it says>. HANDBOOKS lists the books.)",
             "system")
    return True


def reading_fits(spec: dict, qid: str, bid: str, text: str) -> tuple[bool, int, int]:
    """Does `text` give, in order, a key of each of the bouquet's flowers that the book
    has? Returns (fits, how many flowers the book has, the index of the first that missed)."""
    q, b = spec["bouquets"][qid], spec["books"][bid]
    ws, pos, n = words(text), 0, 0
    for i, f in enumerate(q["flowers"]):
        e = entry_for(b, f["id"])
        if e is None:
            continue
        n += 1
        keys = [k.lower() for k in e.get("keys", [])]
        for j in range(pos, len(ws)):
            if any(ws[j].startswith(k) for k in keys):
                pos = j + 1
                break
        else:
            return False, n, i
    return n > 0, n, -1


def decode(game, text: str) -> bool:
    lets = letter_of(game)
    if not lets:
        game.fail("I have no bouquets set down to read yet. (DECODE takes a bouquet's letter, "
                  "A, B, C..., as BOUQUETS lists them, not a letter in the post.)", "system")
        return False
    ws = text.split()
    if not ws:
        game.fail("Read which bouquet, by which book? (DECODE <bouquet's letter from BOUQUETS> "
                  "BY <book from HANDBOOKS> AS <the words you read>.)", "system")
        return False
    by_letter = {v: k for k, v in lets.items()}
    first = ws[0].upper().strip(".,")
    if first in ("BOUQUET", "POSY") and len(ws) > 1:
        ws, first = ws[1:], ws[1].upper().strip(".,")
    if len(first) != 1 or first not in by_letter:
        game.fail(f"There is no bouquet {first} among those I have." if len(first) == 1
                  else "Give the bouquet's letter first: e.g. DECODE A BY ... AS ...", "system")
        return False
    qid, rest = by_letter[first], [w for w in ws[1:]]
    low = [w.lower() for w in rest]
    if not low or low[0] not in ("by", "with", "in", "from", "using", "after"):
        game.fail("By which book? (DECODE <bouquet's letter> BY <book from HANDBOOKS> AS ...)", "system")
        return False
    if "as" not in low:
        game.fail("Give the words you read, after AS.", "system")
        return False
    k = low.index("as")
    bid = find_book(game, " ".join(rest[1:k]))
    if bid is None:
        return False
    said = " ".join(rest[k + 1:])
    if not words(said):
        game.fail("Give the words you read, after AS.", "system")
        return False
    spec, q = _spec(game), _spec(game)["bouquets"][qid]
    book = spec["books"][bid]
    if not all(flower_known(game, f) for f in q["flowers"]):
        game.fail("I cannot read it whole while one of its flowers is a blot in the order "
                  "book: I must find out first what it was.", "system")
        return False
    ok, n, miss = reading_fits(spec, qid, bid, said)
    if n == 0:
        game.fail(f"There is not one of those flowers in {book['name']}: it cannot be read by "
                  "that book at all.", "system")
        return False
    if not ok:
        game.fail(f"That is not how {book['name']} reads it: I went through it flower by "
                  f"flower, and the {ORDINALS[miss]}, {q['flowers'][miss]['text']}, does not "
                  "say that there.", "system")
        return False
    key = f"{qid}:{bid}"
    new = key not in game.state.decoded
    if new:
        game.state.decoded.append(key)
    gaps = [f["text"] for f in q["flowers"] if entry_for(book, f["id"]) is None]
    game.say(f"I wrote it out under the order, by {book['name']}: \"{q['readings'][bid]}\"")
    if gaps:
        game.say(f"(There is nothing in {book['name']} for {' or '.join(gaps)}.)")
    if new and q.get("clues", {}).get(bid):
        game.add_clue(q["clues"][bid])
    return True


def on_clue(game, cid: str) -> None:
    """A find that deals a bouquet or a book says where to see it."""
    spec = _spec(game)
    for qid, q in spec.get("bouquets", {}).items():
        if cid in _as_list(q.get("deal")):
            lets = letter_of(game)
            if qid in lets and [c for c in game.state.clues
                                if c in _as_list(q.get("deal"))] == [cid]:
                game.note(f"[The bouquet of {q['label']} is listed under BOUQUETS as "
                          f"{lets[qid]}.]")
    for bid, b in spec.get("books", {}).items():
        if cid in _as_list(b.get("deal")) and [c for c in game.state.clues
                                                if c in _as_list(b.get("deal"))] == [cid]:
            # examining a book copies its table into the notebook; the book itself
            # stays where it is unless taken (user, 2026-12-02: the note read as if taken)
            game.note(f"[I copied the table of {b['name']} into my notebook; HANDBOOK "
                      "shows it from there, so the book itself need not be carried.]")
