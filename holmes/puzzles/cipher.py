"""Chess-problem cipher: read the messages hidden in printed chess problems, then answer.

spec: everything an `accuse` spec has, plus
  cipher = {
    intro          shown before the board, when the player accuses
    problems = {pid: {deal = clue id, label = "No. 401, by 'Motto'",
                      stipulation = "White to play and mate in two moves",
                      board = [8 strings of 8, rank 8 first, files a to h:
                               KQRBNP White, kqrbnp Black, '.' empty, '?' a man
                               whose colour cannot be made out],
                      text = "what it says", key = key id, turned = bool,
                      clue = clue id noted when it is first read rightly}}
                   a problem is dealt when its clue is noted; letters go in the order dealt.
                   `key` and `turned` are for the validator only: how the case's own
                   system hides `text` in `board` is the case's business, and the
                   engine never tells the player.
    keys = {kid: {deal = clue id, label, letters = 64 letters (the truth),
                  grid = 64 characters as the player sees them, '?' where illegible
                  (defaults to letters)}}
    incomplete_ending   ending id when some problem was never found or never read
  }

During play, PROBLEMS lists the problems found, PROBLEM <letter> draws one, KEYS lays
out every key found as a square of eight by eight, and DECODE <letter> AS <words> tries a
reading. Readings are kept in `state.decoded`.
"""

from __future__ import annotations

from holmes.puzzles.accuse import AccusePuzzle

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
FILES = "abcdefgh"


def has_cipher(game) -> bool:
    return game.story.final.get("type") == "cipher"


def _spec(game) -> dict:
    return game.story.final["cipher"]


def _letters_only(s: str) -> str:
    return "".join(ch for ch in s.upper() if ch.isalpha())


def _dealt(game, kind: str) -> list[str]:
    things = _spec(game)[kind]
    out: list[str] = []
    for clue in game.state.clues:
        out += [k for k, v in things.items() if v["deal"] == clue and k not in out]
    return out


def dealt(game) -> list[str]:
    return _dealt(game, "problems")


def keys_dealt(game) -> list[str]:
    return _dealt(game, "keys")


def letter_of(game) -> dict[str, str]:
    return {pid: LETTERS[i] for i, pid in enumerate(dealt(game))}


def black_men(board: list[str]) -> int:
    return sum(ch.islower() for row in board for ch in row)


# --- reading a board with a key (the case's system; used by the validator) ---------------

def square(j: int, turned: bool) -> tuple[int, int]:
    """The j-th square read 'as a book' by someone sitting at White's side (or, turned,
    at Black's): (row index from the top of the diagram, file index)."""
    if not turned:
        return j // 8, j % 8
    return 7 - j // 8, 7 - j % 8


def read(board: list[str], letters: str, turned: bool) -> str:
    out = []
    for j in range(64):
        r, f = square(j, turned)
        if board[r][f].islower():
            out.append(letters[j])
    return "".join(out)


# --- drawing -------------------------------------------------------------------------------

def draw_board(board: list[str]) -> list[str]:
    head = "|        " + "  ".join(FILES)
    lines = [head]
    for i, row in enumerate(board):
        rank = 8 - i
        cells = "  ".join(ch if ch != "." else ("." if (i + f) % 2 == 0 else ":")
                          for f, ch in enumerate(row))
        lines.append(f"|    {rank}   {cells}   {rank}")
    lines.append(head)
    return lines


def draw_key(grid: str) -> list[str]:
    return ["|        " + "  ".join(grid[r * 8:(r + 1) * 8]) for r in range(8)]


# --- commands ------------------------------------------------------------------------------

def show_list(game) -> None:
    spec, letters = _spec(game), letter_of(game)
    game.say("PROBLEMS", "heading")
    if not letters:
        game.say("I have not yet a single chess problem to my name.")
        return
    lines = []
    for pid, ch in letters.items():
        p = spec["problems"][pid]
        read_ = (f'reads: "{p["text"].upper()}"' if pid in game.state.decoded
                 else "not yet read")
        lines += [f"| {ch}  {p['label']}: {p['stipulation']}", f"|      {read_}."]
    game.say("\n".join(lines))
    game.say("(PROBLEM <letter> draws one; KEYS lays out any keys you have; DECODE "
             "<letter> AS <words> tries a reading.)", "system")


def show_problems(game, text: str) -> bool:
    spec, letters = _spec(game), letter_of(game)
    if not letters:
        game.fail("I have not yet a single chess problem to my name.")
        return False
    by_letter = {v: k for k, v in letters.items()}
    picked = [ch for ch in text.upper() if ch.isalpha()]
    if not picked or text.strip().lower() == "all":
        pids = list(letters)
    else:
        bad = [ch for ch in picked if ch not in by_letter]
        if bad:
            game.fail(f"There is no problem {bad[0]} among those I have.", "system")
            return False
        pids = [by_letter[ch] for ch in dict.fromkeys(picked)]
    for pid in pids:
        p = spec["problems"][pid]
        body = [f"| {letters[pid]}  {p['label']}", f"|    {p['stipulation']}", "|"]
        body += draw_board(p["board"])
        game.say("\n".join(body))
    smudged = any("?" in r for pid in pids for r in spec["problems"][pid]["board"])
    game.say("(Capitals are White's men, small letters Black's: K king, Q queen, R rook, "
             "B bishop, N knight, P pawn. Empty squares are . or :, light and dark."
             + (" A ? is a man whose colour cannot be made out." if smudged else "") + ")",
             "system")
    return True


def show_keys(game) -> bool:
    spec = _spec(game)
    kids = keys_dealt(game)
    if not kids:
        game.fail("I have no key to any cipher.")
        return False
    game.say("KEYS", "heading")
    for kid in kids:
        k = spec["keys"][kid]
        grid = k.get("grid") or k["letters"]
        game.say("\n".join([f"| {k['label']}", "|"] + draw_key(grid)))
    if any("?" in (spec["keys"][k].get("grid") or "") for k in kids):
        game.say("(A ? is a square that cannot be read.)", "system")
    return True


def problems_dealt_by(game, clue: str | None) -> list[str]:
    if not clue or not has_cipher(game):
        return []
    return [p for p, v in _spec(game)["problems"].items() if v["deal"] == clue]


def note_item_problem(game, clue: str | None) -> None:
    """Examining a problem draws it, with the letter PROBLEMS uses; examining a key
    says that KEYS will lay it out."""
    if not clue or not has_cipher(game):
        return
    if any(k["deal"] == clue for k in _spec(game)["keys"].values()):
        game.say("(KEYS lays out every key you have found, square by square.)", "system")
    pids = [p for p in problems_dealt_by(game, clue) if p in dealt(game)]
    if not pids:
        return
    letters = letter_of(game)
    show_problems(game, "".join(letters[p] for p in pids))


def decode(game, text: str) -> bool:
    spec = _spec(game)
    words = text.split()
    letters = letter_of(game)
    if not letters:
        game.fail("I have no chess problems to read.", "system")
        return False
    if not words:
        game.fail("Read which problem, and how? (For example: DECODE A AS THE WORDS YOU "
                  "READ.)", "system")
        return False
    by_letter = {v: k for k, v in letters.items()}
    first = words[0].upper()
    if first in ("PROBLEM", "NO", "NUMBER") and len(words) > 1:
        words, first = words[1:], words[1].upper()
    if len(first) != 1 or first not in by_letter:
        game.fail(f"There is no problem {first} among those I have." if len(first) == 1
                  else "Give the problem's letter first: e.g. DECODE A AS ...", "system")
        return False
    pid, rest = by_letter[first], words[1:]
    if rest and rest[0].lower() in ("as", "to", "reads", "is"):
        rest = rest[1:]
    if not rest:
        game.fail("Give the words you read, after the letter.", "system")
        return False
    p = spec["problems"][pid]
    mine, target = _letters_only(" ".join(rest)), _letters_only(p["text"])
    if mine == target:
        new = pid not in game.state.decoded
        if new:
            game.state.decoded.append(pid)
        game.say(f'I wrote it out fair beneath the diagram: "{p["text"].upper()}"')
        if new and p.get("clue"):
            game.add_clue(p["clue"])
        return True
    men = black_men(p["board"])
    unsure = sum(row.count("?") for row in p["board"])
    if len(mine) not in range(men, men + unsure + 1):
        count = (f"{men} black men in that diagram" if not unsure else
                 f"{men} black men in that diagram, or {men + unsure} if the smudged "
                 f"man{' is' if unsure == 1 else 'en are'} black")
        game.fail(f"That cannot be it: you have read {len(mine)} letter"
                  f"{'s' if len(mine) != 1 else ''}, and there are {count}.", "system")
    else:
        game.fail("I tried it every way, and that is not what it says.", "system")
    return False


class CipherPuzzle(AccusePuzzle):
    def run(self) -> None:
        if not self.gate():
            return
        sp = self.spec["cipher"]
        if sp.get("intro"):
            self.game.say(sp["intro"])
        show_list(self.game)
        answers = self.ask()
        if answers is None or not self.confirm():
            return self.stop()
        if self.verdict() != "right":
            return self.judge(sp["incomplete_ending"], False)
        self.judge(*self.ending_for(answers))

    def verdict(self) -> str:
        g, problems = self.game, self.spec["cipher"]["problems"]
        if all(p in g.state.decoded for p in problems):
            return "right"
        return "incomplete"
