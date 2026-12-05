# Holmes Adventure — project brief

A personal hobby project: a single-player Sherlock Holmes text adventure / puzzle game,
played entirely in a terminal on Linux (and later over telnet/ssh).

This has nothing to do with the user's day job. Never reference their employer, work repos,
work GitHub org, or work tooling.

**Remote (added 2026-11-26):** `origin` = `git@github-holmes:joshbowyer/holmes-adventure.git`
(private, the user's personal account). Pushes go over SSH with a repo-only deploy key
(`~/.ssh/holmes_deploy`, host alias `github-holmes` in `~/.ssh/config`). Never use `gh` or
HTTPS for this repo: on this machine `gh` and the credential manager are signed in to the
user's work account (via `GH_TOKEN`). Commits use the repo-local personal email; keep it.

## The player is also the audience — spoiler rules

The user wants to *play* these mysteries, so Claude designs every solution and the user
must never learn it outside the game.

- Never state culprits, twists, solutions, or the meaning of clues in chat.
  **This includes describing a fix by whom it concerns** (user, 2026-11-30: "the guide
  gives himself away too readily" named the Saleroom's culprit). Say "some clues point
  too hard", "one witness volunteers too much"; never name a character, role, or thing
  as what the clues point at, nor which character a change is about. Talk about
  stories in terms of structure ("case 3's third clue chain is done"), not content.
- Keep the private story bible (culprit, motive, true timeline, clue graph) in `spoilers/`.
  The user agrees not to open that folder or the story data files.
- Story data that ships with the game should be lightly obfuscated on disk (e.g. a simple
  encoding decoded at load time) so a stray `cat` or `grep` can't spoil anything.
- When asking the user design questions, ask about tone, difficulty, mechanics and UX —
  never "should the butler have done it?"
- Ask before any step that would show the user story text they haven't reached in play
  (e.g. test output). Prefer tests that assert structure, not printed prose.

## Writing style

- Imitate Arthur Conan Doyle's prose: Watson's first-person narration, period vocabulary,
  Holmes's dry deductive dialogue, Victorian London texture. No modern idiom.
- Mysteries must be clever but realistic: fair-play (every clue needed is findable),
  period-accurate technology and procedure, no supernatural solutions, no deus ex machina.
- **Obvious culprit, hard proof** is the house style so far, and the user likes it
  ("these are absolutely perfect", 2026-11-27; they expect dozens of cases).
- **Misdirection cases, interspersed** (user, 2026-11-27): some cases should let the
  clues, narrative and descriptions point at someone innocent, with the real culprit
  someone "obviously innocent" in context and circumstance, turned by one lynchpin clue
  that comes later or is harder to find than the rest. Still fair-play. Rules:
  - **Not the case after Two Clocks** (the next one built).
  - **Never tell the user which cases have the twist**, not even that a given case
    doesn't. Not in chat, commits, CLAUDE.md, case titles, menu blurbs or the lineup
    tables. Decide privately when writing each bible and record it only in `spoilers/`
    (the bible and `spoilers/twists.md`). Mix them in irregularly so there's no pattern.
- Entirely original stories. The user has read all the canon and played the Frogwares
  games, so avoid retreading them. Known near-misses already rejected:
  - a fake arrangement hiding a crime (too close to *The Red-Headed League*)
  - a Kew Gardens botanical case (Frogwares, *Crimes & Punishments* — "The Kew Gardens Drama")
  - church change-ringing alibis (Dorothy Sayers, *The Nine Tailors*)
  - typewriter identification (canon, *A Case of Identity*); the Underground (*Bruce-Partington*)
- Canon characters (Holmes, Watson, Mrs Hudson, Lestrade, Mycroft, Wiggins…) are fine to use.
- **Never reuse a name across cases** (user, 2026-11-27: the Wax Cylinder Will reused Vane,
  Orme, Clara, Edmund from the Bell-Board and Dunn from Bazalgette; renamed). Check every
  new character's first and last names against all other cases' sources before writing.
- The Irregulars are **street urchins**. Don't call them "street Arabs" (the user's request,
  2026-11-26, even though the canon uses the phrase).
- **Prose must match the game state** (user feedback on the practice case, 2026-11-26):
  - When text reveals things found (in a pocket, under a cushion), name only things the
    player can actually take. No incidental clutter ("a pencil-stub, a cab-ticket") that
    can't be picked up.
  - Nothing can be taken before it is found (user, 2026-11-27: TAKE FARTHING worked
    blind). The engine keeps a container's contents out of reach until the container
    has been examined (`state.searched`) or, if it opens, opened.
  - A description must not keep hinting at something once it has been taken (user,
    2026-11-27: a grate still promised "something that had not burnt so well" after the
    find was taken). Any hint of a takeable thing goes in a `details` entry gated on
    `loc:ITEM:CONTAINER`, never in the base description. The same goes for a thing lying loose in a
    room (user, 2026-11-29: the Rock Light's store book stayed "on the shelf" after it
    was taken): name it in a room `details` entry gated on `loc:ITEM:ROOM`.
    `test_takeable_things_are_not_in_fixed_room_text` enforces it; a plural ("a row of
    lamps") is fine.
  - **No grasping at straws** (user feedback on Below Bazalgette, 2026-11-26): every word
    the player needs must appear in text they have seen. Scenery is named in its room's
    text (or in something else there), in the description itself and not only in the
    room's title (user, 2026-11-29: "the footboard" was only in the heading); parts worth examining are named in the parent's
    description; every ASK topic is raised in that person's greeting (e.g. "last night"),
    and topics get generous aliases (asking about the lamp should reach the account of the
    night in which the lamp figures). Tests enforce this: `test_scenery_is_named`, and
    `test_walkthrough_words_are_signposted`, which needs walkthroughs to TALK TO before
    ASK and to use the words the screen shows.
  - **Write clock times as 9:05** (user, 2026-11-26), never the period-style "9.5" or
    "9.05", which read as decimals. Words ("five past nine") are fine. A test enforces it.
    Aliases for typed times use spaces ("9 05"), since the parser turns ":" into a space.
  - **A change made out of sight shows in the room it changed** (user, 2026-11-29: Pugh
    broached the cask on Daubeny's order, but the landing never said so; Gregson's
    sergeant appeared only inside Gilchrist's bedroom). When a topic, show or action
    opens, unlocks or sets something in another room, give that room a `details` entry
    gated on the new state. `test_changes_made_elsewhere_show_in_the_room` enforces it.
  - **The Oxford comma decides what is a separate thing** (user, 2026-11-29). Always
    use the Oxford comma in lists. In a room's description, every item of a
    comma-separated list is its own examinable thing with its own description ("a
    photograph over the mantel, and a bureau of papers" is two things); what is joined
    to a thing without a comma ("a table with a vase of roses and a doily") belongs to
    it and shares its description. This is an authoring rule, not something the code
    parses, since period prose uses commas for much besides lists.
  - **Check initials and nicknames for accidental matches** (user, 2026-11-29: the Cab
    Yard's cheque stubs "P.L." were read as "Potman Lofty"). Before using initials as a
    clue, make sure no other person in the case fits them, counting nicknames and
    trades; otherwise spell the name out.
  - **Don't lump different things under one item** (user, 2026-11-29: the Cab Yard's
    photograph answered with the bureau's text, and the office's desk, ledgers and
    books all gave one description). A thing named in a room that matters, or that a
    player is likely to look at, gets its own scenery item. Extra names on an item are
    for the same thing in other words, or for a thing it lies on or in. The engine now
    answers a passing mention briefly ("nothing about it worth setting down") when a
    plain scenery item is examined by a name its text never mentions; items with clues,
    finds or contents are left alone, so check their extra names by hand.
  - Never narrate an action the player hasn't performed. If the text says Watson pockets
    something, an effect must really do it; otherwise just describe where it lies and let
    the player TAKE it.

## Game structure

- Main menu with **story select**. Each story is self-contained.
- **Every case is MUD-style exploration first** (`[verb] [object|place]`: go, examine, take,
  open, follow…). The player walks the scenes and gathers evidence, and each case's final
  puzzle is something done *with* what they found (confirmed by the user, 2026-11-26).
- **No real audio** (user, 2026-11-26): the game never plays sound. Sounds described in text
  are fine, so the Wax Cylinder case stays. Visual tables are fine.
- **Morse is read, not heard:** in The Operator's Fist the player decodes dots and dashes from
  a telegraph inker's printed paper tape; an operator's "fist" shows as spacing on the tape.
- **Hints are paid for with coins found by exploring** (user, 2026-11-26). Coins are hidden
  around each case's scenes; spending one buys a hint from Holmes. Hints must be
  state-aware: chosen from the player's current inventory, notebook and progress so a coin
  is never wasted on something already found or solved. Repeated hints on the same step get
  firmer. A step that covers several finds gives its plainest tier as `parts`
  [{done, text}], and only the parts not yet done are told (user, 2026-11-27: hints
  repeated things already done, and a step stuck on one missed piece). A step's vaguer
  `texts` tiers must not point at a particular find that may already be done (user,
  2026-11-28: a two-find hint sent them after the find they had); give such finds a step
  each. If something the player will want to find is gone for good, the game says so. Hint commands
  must really work as typed; ASK HIM / ASK HER reach the one person present or the
  last one spoken to. ASK works without "about" too (ASK TIDCOMBE WHAT HE FOUND). But
  ASK ABOUT X with no one named, in a room with more than one person, always answers
  "Ask whom?" (user, 2026-11-29): never guess whom the player means. Topics ignore which pronoun or name is
  used for the speaker: "what I found" answers to ASK TIDCOMBE ABOUT WHAT HE FOUND,
  WHAT THEY FOUND or WHAT TIDCOMBE FOUND (user, 2026-11-29).
  **When the player has it, say so** (user, 2026-11-30, on the Mint: "I figured out who
  did it a while ago but now I'm stuck in the drudge of satisfying steps that tell me
  what I've already seen"). A hint step with `ready = true` (the reckoning) is given
  ahead of undone steps once every right final answer is offered, and HINT then says
  free of charge that the player may ACCUSE (`case.hint_ready` overrides the words).
  Check with a walkthrough that this comes late (the Mint: 84%). Once any part of a
  step is done its vague tiers are skipped. **Hints follow the player, not the list**
  (user, 2026-11-30): in a case with a `ready` step, once half the clues are found a
  hint goes first to a step holding a clue that a not-yet-offered right answer waits
  on, then to steps with a `when` (opened by progress), then the rest in order. Give
  every step a `done` that any route to its point satisfies (`clue:a|clue:b`), so a
  player who learned it another way is never sent back. **A wrong idea a player can
  reasonably hold must be an answer choice** (user, 2026-11-30: the Mint had no choice
  for the motive the sergeant's own story suggests). A case with nothing left to unlock should
  let the police answer any name or exhibit with one neutral "put your whole case to
  me" (ACCUSE), the same for everyone so it is no tell. **A not-yet reply must not
  sound final or wider than its topic** (user, 2026-11-30: the Mint constable's "I'll
  not tattle about my sergeant's friends" read as "I won't discuss the sergeant", so
  the player never asked about the sergeant): refuse only the gated thing, and point to
  what the person will talk about.
  **Hint coins are only coppers, sixpences or shillings** (user,
  2026-11-29), by the setting's wealth: coppers where the case is poor (sewers, docks,
  yards, a lighthouse, a village, a remote station), sixpences for middling places, and
  shillings among the rich. All cases were converted: coppers for the tutorial (pennies),
  Bazalgette, Two Clocks, the Fist, the Ainsley, the Ice Wells and the Rock Light;
  sixpences for the Medium, the Crystal Palace and the Chess Column; shillings for the
  Bell-Board, the Wax Cylinder, the Sun Prints and the Panorama. Secret cheat word `persianslipper` (typed alone, spaces/case ignored) grants one
  coin of the current case's coinage, free of time; not listed in HELP (user, 2026-11-26).
- **When working something out is the puzzle, make the answer the key** (user,
  2026-11-29, on the Poison Book: "the math was pointless, the game just gives me the
  answers once I've read the books"). Unlock text may recount the working only once the
  player has supplied the answer. Two tools:
  - **Followup accusation** (Columbo style; user's design, 2026-11-29, now used by the
    Poison Book): `final.followup` = {intro, prompt, options [{id, label}], answer,
    right_text?, wrong_ending}. If the main answers are all right, the intro plays (the
    accused protests, the police want proof), then one more question; a right answer
    plays right_text (the proof is fetched and checked) then the good ending, a wrong one
    plays wrong_ending. Any final type can have one. **Use it where it fits, but only
    sometimes** (user, 2026-11-29: "where fitting but only sometimes"), so it never
    becomes expected. Best when the decisive proof lies
    somewhere the player must not reach in play (the Poison Book shuts the accused's
    room for good), or the accusation would be pointless.
  - **TELL <person> <answer>** (in the engine, no case uses it at present): a character's
    `tells` table {key: [variants with aliases, when, text, effects]} matched exactly
    (no partial words); a wrong answer gets `unknown_tell` and costs nothing. A
    variant may also give `keywords` (all must be said), for a message to pass on
    rather than an answer to guess. **When someone says "tell him I said he may
    speak", TALK TO him must work too, and TELL in any words naming the sender**
    (user, 2026-11-30, the Mint's feeder boy). For a
    worked answer that should open something mid-case.
  - Never word an answer choice so it gives the culprit away (user, 2026-11-29: "Miss
    Wylde's own heart tabloids"; "own" told them whose).
  - **The right answer must not stand out by its look** (user, 2026-11-30, after the
    Hammam: the right one was usually the longest and the only one with times or a
    precise range). Give every choice in a question about the same length and the same
    kind of detail; wrong choices are specific red herrings drawn from the case.
    `test_right_answers_do_not_stand_out` enforces it (longest in at most a third of
    questions, never by much; a time or figure in the right one means one in a wrong one).
- **Gate near-conclusive evidence** (user, 2026-11-28: the Margaret Ainsley's coat,
  findable early, settled the case at once and the rest was "going through the required
  motions"). Anything that all but names the culprit must be reachable only late (behind
  a lock, a permission or a place that needs earlier finds) or mean nothing until other
  chains supply its context. Ainsley now padlocks the coal box until Lestrade can be
  given grounds. The user's friend may play these too. **A permission gate opens by showing the
  evidence to the police** (user, 2026-11-28, on the Chess Column: "ask about anybody's
  rooms" was unguessable). Let SHOW <the key find> TO <inspector> grant it, keep an ASK
  topic too with generous aliases (the suspect's name, the thing searched). The not-yet
  reply must NOT list which grounds are missing (user, 2026-11-29: "lets not make the
  inspector give us clues"); a general refusal ("more than a guess") is enough. If a
  player is stuck at a gate, look for a broken item or word first.
- **No character announces they will matter later** (user, 2026-12-01, on the Shide
  Pendulum: too many people said, in effect, "ask me about the thing once you've found
  it, not without the police"; "we don't want characters to announce I WILL BE
  IMPORTANT LATER, LOOK FOR THIS SPECIFIC CLUE"). People may be reticent ("I don't
  speak of the gentlemen", a face that shuts), but no greeting, topic, refusal or
  blocked exit may name what would open them: not the police's leave, not "show me
  anything of mine gone astray", not "a time I can stand on". Nor may anyone advertise
  knowledge they are holding back ("I saw who came and went", "I know who has which
  machine"), and no record that only matters later should be offered or visible before
  it is earned. The player meets the person, then later finds something and works out
  for themself whom to take it to. The pointer lives in the find (a maker's stamp, a
  police note that asks "any person" to answer), never in the witness. The police too:
  an inspector's greeting does not announce what he won't search, and his refusal is
  general ("not on a fancy"), never a list of grounds. Every case was swept for this
  on 2026-12-01 (greetings, refusals, blocked exits, item text and hints). Where a gate
  had opened only by ASKing about the thing announced, it now opens by telling the
  police what was worked out (the Chess Column's locker: ASK GREGSON ABOUT THE GAS).
- **Never only two real suspects** (user, 2026-11-28, on the Margaret Ainsley): with two
  plausible culprits one piece of evidence settles it, which is too binary. Every case
  needs at least four or five people with a believable motive, opportunity and a hole in
  their story, and no single find should eliminate all but one; the field should narrow
  in stages as the chains come together.
- **No telling reactions for free** (user, 2026-11-28): a SHOW reply that all but names
  the answer, yet logs nothing and changes nothing, is just a spoiler. Mark such evidence
  `withhold = true` on the item: Watson then thinks better of showing it to anyone but a
  `confidant = true` character (Holmes, the police), at no cost in turns, unless that
  show has effects. Withhold it from everyone, not only the person it damns, so the
  refusal itself is no tell. Use sparingly; the validator flags dead show replies.
  The user prefers **ambiguity to misdirection** here (2026-11-28): a held-back show that
  leaves doubt beats a loud reaction meant to point the wrong way. A little misdirection
  in reactions is still fine, for variety, so long as none reads as damning (no
  near-confessions); lean mostly on doubt.
- **Wrong final answer:** the player sees that answer's bad ending in full, then may resume
  the case and try again. Wrong attempts are counted and shown on the case-closed screen.
- **Accusing is never blocked** (user, 2026-11-27): ACCUSE works from the first turn, so a
  player who thinks they have it may rush to a wrong answer. Don't set `final.when`.
  Instead, each answer choice that names something found in play (a person, a route, a
  means, a motive) has `when` and is offered only once it is found: `met:PERSON` (spoken
  to) or `clue:` alternatives. Gate wrong choices as well as right ones, so a new choice
  appearing is no tell. Every question keeps at least one choice offered from the start.
  **Gate an answer on the evidence that lets the player deduce it, not on a confession**
  (user, 2026-11-29, on the Panorama: they had worked out whom the killer meant to kill
  from the cloak, the mark and the programme, but the answer waited on one man's admission
  they had not asked for). Use `when` = a list of OR-strings so any sufficient set opens it.
  A timeline case accused with cards missing plays `incomplete_ending` if the cards found
  are in the right order. Tests: `test_unexplored_case_cannot_be_solved`; the validator
  needs an ungated choice per question.
- **Colour:** ANSI colour and bold used sparingly (room names, items, exits), with a plain
  mode that turns it off.
- Deduction cases, each built around a *different* final-puzzle style:

| # | Story | Year | Puzzle style |
|---|---|---|---|
| 1 | The Wax Cylinder Will | 1894 | Sound deduction (sounds described in text) |
| 2 | The Two Clocks of Hatherleigh | 1881 | Timeline building |
| 3 | The Medium's Last Sitting | 1890 | Seating / hand-chain logic |
| 4 | The Operator's Fist | 1887 | Morse decoding & timing |
| 5 | Census Night | 1891 | Record cross-checking; collection finale |
| Unlock | Letters from Sussex | 1905 | Delayed-telegram strategy |

- Exploration-heavy cases (added 2026-11-26; all five approved by the user), where walking
  the scene is the main event rather than a lead-in:

| # | Story | Year | Setting to explore |
|---|---|---|---|
| E1 | The Bell-Board at Pelham Square | 1888 | Mayfair townhouse, family rooms + servants' passages |
| E2 | Below Bazalgette | 1886 | London sewers, tides, flood gates, lantern oil |
| E3 | The Crystal Palace by Night | 1895 | Sydenham palace courts after closing, watchman's rounds |
| E4 | The Ice Wells of Battlebridge Basin | 1883 | Ice wells, canal basin, barges, carters' yard |
| E5 | The *Margaret Ainsley* in Dry Dock | 1897 | Merchant ship in a Rotherhithe dry dock, deck by deck |

- Added 2026-11-28 (chosen by the user from a list of hooks):

| # | Story | Year | Kind and puzzle style |
|---|---|---|---|
| 6 | The Sun Prints | 1888 | Deduction: dating photographs by shadow length and direction |
| 7 | The Chess Column | 1889 | Deduction: cipher (chess problems carrying messages) |
| E6 | The Rock Light | 1882 | Exploration: rock lighthouse off the Welsh coast, relief boat held off |
| E7 | The Panorama | 1890 | Exploration: Leicester Square panorama rotunda, canvas and machinery |
| E8 | The Cab Yard | 1886 | Exploration: hansom cab yard; waybills and fares rebuild routes on a map |

  Hooks: **The Sun Prints**: an amateur photographer's garden-party plates show a man
  alive when he was supposedly already dead. **The Chess Column**: the setter of a
  weekly newspaper chess problem is found dead; his problems have been carrying
  messages. **The Rock Light**: a keeper dead in a rock lighthouse, the relief boat held
  off by weather; lamp-watch rotas, oil, the tide on the rock. **The Panorama**: a
  death on the dark viewing platform; the painted canvas, the false foreground, the
  machinery beneath. **The Cab Yard**: the night's fares; waybills, mileage and fares
  rebuild routes across a street map. Not chosen: hop tallies, the caisson, below the
  stage.

- Added 2026-11-29 (chosen by the user; crimes need not be murder, which opens more
  room for difficulty):

| # | Story | Year | Kind and puzzle style |
|---|---|---|---|
| 8 | The Bullion Van (working title) | 1887 | Deduction: a theft of gold from a locked van on a non-corridor express. Final puzzle combines a compartment grid (who sat where on each leg between stops, from testimony with gaps) with the tunnels (timetable and gradient give the dark minutes in which anyone could move along the outside footboard unseen). Not the Christie everyone-did-it shape |
| 9 | The Poison Book | 1884 | Deduction: a chemist's poison register, his prescription file, and dose arithmetic |
| E9 | The Hammam | 1889 | Exploration: a Turkish bath in Jermyn Street at night; hot rooms, plunge, furnace, attendants' passages |
| E10 | The Royal Mint | 1888 | Exploration: a coining die missing from the Mint on Tower Hill (counterfeiting, not a death); presses, melting house, assay, vaults |
| E11 | The Saleroom | 1895 | Exploration: an old master swapped for a forgery the night before a great auction; saleroom, strongroom, restorers' studio, porters' yard. (Moved from 1891 by the user: the Great Hiatus) |

  Not chosen: The Signal Box as a train graph (folded into The Bullion Van as a clue
  mechanic), Snow Tracks, The Watermark, Winter Quarters, The Waxworks, The Department
  Store, The Time Ball, The Tea Warehouse.

- Added 2026-12-01 (chosen by the user from ten hooks, now the timeline runs to 1903;
  each to be built big and open, per "Direction from here"):

| Story (working title) | Year | Hook and puzzle style |
|---|---|---|
| The Postponed Coronation | June 1902 | A death in a hired window on the route; alibis built round a day that was cancelled. Rebuild what people really did |
| The Thousand Miles Trial | 1900 | The motor-car trial, Bristol to Edinburgh: a driver dead between control stations; control cards, hill-climb times, the 12 mph limit |
| The Balloon Race | 1902 | Gas balloons from a London gasworks; one comes down in Kent with its pilot dead. Reconstruct the flight from wind, ballast, gas and sightings |
| The Exchange | 1902 | A telephone exchange's call tickets show a call that could not have been made. Switchboard logic: who was connected to whom, and when |
| The Game Book | August 1898 | A death on a Highland grouse moor; the lodge's game book, butts, beaters, loaders and drives fix who could have fired |
| Polling Day | 1900 | The khaki election: an agent dead on polling day; the marked register, canvass books and the carriages hired to bring voters |
| The Reading Room | 1897 | The British Museum: a scholar dead, a manuscript forged; call slips, numbered desks, readers and dates to cross-check |
| The Trial | 1901 | Holmes thinks the man in the dock is innocent; investigate London between sittings and choose the defence's questions in court; the verdict is the deadline |

  Not chosen: Mafeking Night, The Cresta Run.

- **Cipher cases** (the user wanted another after The Chess Column; chosen 2026-12-01):

| Story (working title) | Year | Hook and cipher |
|---|---|---|
| The Playfair Telegrams (built) | 1900 | A War Office cipher clerk dead; Boer War telegrams to and from the Cape have been read. Playfair (digraphs from a 5×5 keyword square, really used in that war): recover the keyword from fragments, then decode by hand |
| The Language of Flowers (built) | 1896 | A florist's book shows anonymous weekly bouquets to a Kensington house; after the last, a woman there is dead. Floriography: flower, colour, number and order make a sentence; the period's handbooks disagree, and that is part of the puzzle |

  Not chosen: The Score (musical notes), The Cable Code, The Piano Roll, The Sampler.
  Avoid the canon's ciphers: the dancing men, *The Valley of Fear*'s book cipher, *The
  Gloria Scott*'s every-third-word, *The Red Circle*'s signals.

- **The long London case** (user's idea, 2026-11-30; next to be built, before The
  Saleroom). A serial killer, Holmes and Watson one step behind him across London. Three
  to four times a usual case (about 50-60 rooms, 40+ people, 150-200 clues). Agreed
  shape, all approved by the user:
  - **Dark is fine** (user, 2026-11-30): a series of killings, still in the Doyle
    register (horror in the detail, not gore).
  - **Acts as chapters**, four or five, each opening a new part of London, each a
    small case of its own with real inferences; the acts' conclusions together link
    the victims. Depth, not volume. A hub carries over (Baker Street, the Yard, a cab
    rank); the notebook groups by act.
  - **Cab travel** between districts once they have been named in play, costing time.
  - **Behind him, by the player's progress, not a fixed clock**: cracking the chain
    that points to the next place takes the player there just after him, and the
    scene he just left is the richest to explore. TELL (Holmes or the police) is the
    natural way to make a mid-case deduction that opens the next act.
  - **The final act turns to getting ahead of him**: predict where and when he strikes
    next, under a real deadline (user, 2026-11-30: "a great idea"); arriving too late
    plays a bad ending and the player may resume, as with a wrong accusation. Earlier
    acts never fail on time.
  - **Avoid**: the Ripper (no Whitechapel, no autumn 1888; Frogwares did it), *The ABC
    Murders* (random-seeming series hiding one real target), *The Six Napoleons*
    (working down a list of targets). Mind the Great Hiatus for the year.
  - Build and test it act by act, over several sessions.
  - **In progress** (started 2026-11-30): case id `fog`, "The November Fog", 1885,
    sixpences, five parts planned. Parts one (Baker Street hub and Chelsea), two
    (Shadwell), three (Regent Street and Scotland Yard), and four (the night: Gray's
    Inn, the Temple, Holborn, Bloomsbury, Bermondsey) are written and tested: 40 rooms,
    30 people, 99 clues, 16 sixpences. **Finished 2026-11-30**: part five (Greenwich,
    against the clock) and the accusation (seven questions, no followup; the good
    ending varies with `good_when`) are written; the case ships: 46 rooms, 32 people,
    105 clues, 16 sixpences. The clock is the counter `left` (minutes to the deadline),
    shown by STATUS. `[test.deadline]` {after, counter, arrive, spare, late} checks
    that the right route from the checkpoint arrives with time to spare and that a late
    route goes back to the checkpoint. Played and finished 2026-11-30, and it **missed
    its point**: the user worked it out, accused before reading the set-offs, got the
    telegraph ending, and never met the race ("this just played like a normal case").
    Also "not as long and expansive as I had imagined, and not as hard". Lessons:
    **a case's climax must not be skippable**: an early right accusation should lead
    into it (Holmes agrees, then realises the man is on his way), never around it, and
    hints must not announce "ready" before the climax has been played; **long means
    expansive, not a corridor**: parts were short, linear scenes joined by a TELL with
    an obvious answer; let each part be roamed, and make the next target a deduction;
    **too many routes to one fact is as bad as one**: once the turn came, five people
    stated it outright; one or two routes, found, not handed over; and chains, not
    single clues that each settle a point.
    **Then, at the user's wish (2026-11-30), the race was taken out of this case
    entirely**: no clock, no Greenwich part; reading the set-offs now has Holmes ask
    for the whole case to wire to the police, and the one good ending is the wire
    ending the user got. The case now has 40 rooms, 30 people, 99 clues, 16 sixpences.
    The race goes to the next case instead (see "Direction from here"). Each part's greetings and topics for a
    recurring person (Holmes, Lestrade) carry `when`s that exclude one another, since
    the parts' files merge their lists in file order.
    **The deadline must never be baked in** (user, 2026-11-30: "how far back do you
    get sent?"): the final part's clock starts from a fixed value at a `checkpoint`
    effect, earlier parts never spend it, a too-late `ending:` is always followed by
    `restore` (the validator insists), and the final part needs a test that its right
    route, played from the checkpoint, arrives with time to spare. The bible in
    `spoilers/stories/fog/bible.md` holds the whole plan; each part goes in its own
    `actN.toml` (hints in file order, so parts' hints come in act order).

- **Backlog: new technology of the era** (added 2026-11-29 at the user's choice; to be
  built after the 2026-11-29 premises; each is a hook or a clue mechanic, not yet a full
  premise). Mind the Great Hiatus (May 1891 to 1894): X-rays and the films mean cases
  after 1894.
  - **Seismograph** (Milne's horizontal pendulum, Isle of Wight, 1895): the instrument
    timed a distant "thunder" that was really an explosion.
  - **Fingerprints** (Faulds 1880, Galton 1892, Henry's classification 1897): the first
    time prints are offered as evidence, and nobody trusts them yet.
  - **X-rays** (Röntgen, Dec 1895; London demonstrations Jan 1896): a sealed parcel or a
    patient "photographed through" at a scientific evening shows what is hidden.
  - **Moving pictures** (Friese-Greene 1889; Lumière 1896): a few seconds of street film
    shot for a demonstration catch something in the background; studied frame by frame.
  - **Magnesium flash powder** (1887): a photograph taken in a pitch-dark room by
    someone the person who arranged the darkness did not expect.

Numbering and running order are not final. The unlock condition is undecided (was "solve all
five"; needs revisiting now there are more cases).

### Premises (agreed hooks only — solutions are Claude's to invent)

1. **The Wax Cylinder Will.** An inventor records his will on a phonograph cylinder and dies
   within the week; the family calls the recording a forgery. The player "listens" through
   text: play at different speeds, isolate background sounds (bells, train whistle, rain, a
   cough) to work out where and when it was really recorded.
2. **The Two Clocks of Hatherleigh.** A stubborn West Country village whose church clock keeps
   local solar time while the railway station keeps London time (~16 minutes apart). Every
   suspect has an airtight alibi by one clock or the other. The player assembles statements
   into a timeline that the game validates. (A rejected idea — rival editions of Bradshaw's
   railway timetable — could be folded in here as a sub-clue if it fits.)
3. **The Medium's Last Sitting** (moved from 1892 to 1890: Holmes is "dead" from May
   1891 to 1894; mind the Great Hiatus when dating cases). A fashionable medium dies mid-séance in a pitch-dark room;
   all sitters swear the hand-held circle never broke. Built on the real *hand substitution*
   trick. The player deduces from testimony whose hand was actually free. (Nice irony: Doyle
   himself became a committed spiritualist.)
4. **The Operator's Fist.** A telegraph operator at a remote relay station is found dead; his
   station sent its last message two hours after his death. Every operator's sending rhythm
   ("fist") is distinctive. The player decodes real Morse with an in-game codebook and
   compares timing to prove who sent it.
5. **Census Night.** On census night, 5 April 1891, a household schedule lists a visitor who
   could not have been there; next morning the visitor is found dead forty miles away. Census
   schedules render as terminal tables to cross-check (names, ages, birthplaces,
   occupations). This is Holmes's last case before Reichenbach (May 1891) — a bittersweet
   finale for the collection.
6. **Letters from Sussex (unlockable).** Holmes has retired to keep bees. The player is
   **Wiggins**, the grown-up former Baker Street Irregular, doing London legwork; Holmes
   helps only by telegram, and replies arrive turns later, so what to ask becomes strategy.

Exploration premises:

- **E1 The Bell-Board at Pelham Square.** A guest dies during a Mayfair dinner party. The
  house has two worlds: the family's rooms and the servants' back stairs, dumb-waiter,
  speaking tubes and servants'-hall bell-board. Some rooms are reachable from only one side.
- **E2 Below Bazalgette.** A body is found at a sewer outfall nobody should have been able to
  reach. The player goes down with a tosher and a sewer-company foreman; tides, flood gates
  and lantern oil limit where and how long they can go.
- **E3 The Crystal Palace by Night.** A night-watchman is found dead in the Crystal Palace at
  Sydenham. The themed courts (Egyptian, Alhambra, Pompeian, the dinosaur grounds) must be
  searched by lamplight after closing, timed around a second watchman's rounds.
- **E4 The Ice Wells of Battlebridge Basin.** A man is found dead in an ice merchant's deep
  brick ice wells by the Regent's Canal at King's Cross. Explore wells, warehouses, barges
  and the ice-carters' yard; the setting itself is part of the mystery.
- **E5 The *Margaret Ainsley* in Dry Dock.** A ship's officer dies aboard a merchant ship in a
  Rotherhithe dry dock, crew paid off. A vertical maze: holds, cabins, chain locker, and the
  dock floor beneath the hull.

## Technical direction

- Must run in a plain Linux terminal; later servable over telnet/ssh. Keep I/O to stdin/stdout
  so a wrapper can serve it.
- **Language: Python 3 (decided 2026-11-26), standard library only** — no pip installs, so it
  runs anywhere Python already is. Go was considered (single binary, easy ssh hosting) and
  passed over; ssh serving can be done with `sshd` `ForceCommand` or a small wrapper.
- Data-driven: engine code separate from story content so new cases are data, not code.
- **Engine built (2026-11-26).** Runtime targets Python 3.10+; the build step needs 3.11+
  (tomllib). On this Windows dev machine Python is reached as `py` (3.15).
  - `holmes/engine/`: game loop and verbs (`game.py`), parser, conditions/effects language,
    state, hints (coins), saves, text/colour. `holmes/puzzles/`: final-puzzle types: `accuse`
    (multiple choice) and `timeline` (accuse plus an ordering step: `final.timeline` has
    `cards` {clue id: label giving the time as stated}, `order`, `wrong_ending`; during
    play TIMELINE shows found cards lettered in the order found, ARRANGE <letters> orders
    them, saved in `state.arrangement`; a wrong order plays `wrong_ending`). **Any statement
    that fixes an event to a clock time must deal a card** (user, 2026-11-26: Pook gave
    the shot's time and TIMELINE stayed empty; 2026-11-27: Vodden's own account gave
    times and dealt nothing). A card can be any clue id, so the clue a witness's answer
    gives can itself be the card. When several witnesses time the same event, the card is
    `{event, says = {clue: statement}}`: whichever is heard first deals it, and the label
    lists every statement heard. `test_timed_statements_deal_cards` scans timeline cases
    for clock readings in texts that deal no card; timetables and appointments go in
    `[test] untimed` by path. `seating` (accuse plus a seating plan: `final.seating` has
    `places` [{id, label}] in order round to each sitter's left, the first at the top;
    `people` {key: {name, aliases, when, fixed}}; `answer` {place: person};
    `wrong_ending`, `incomplete_ending`. SEATING draws the round table, SEAT <name> AT <n>
    and UNSEAT <name> edit `state.seating`; sitters appear once their `when` holds).
    `morse` (accuse plus attributing tape passages to senders: `final.morse` has `fists`
    {key: {dot, dash, gap, letter, word, split?, slip?, wobble?}} in mark units,
    `passages` {pid: {deal (clue), label, text, fist, sender? (known sample), clue?
    (noted when decoded)}}, `senders`, `answer` {pid: sender} for passages without a
    known sender, `codebook_when`, `wrong_ending`, `incomplete_ending`. Tape is drawn
    from the text and fist at runtime as `=` marks and spaces, so the prose never
    states it. Commands: TAPES, TAPE <letters>, DECODE <letter> AS <words> (accepts the
    literal reading of split letters; on a miss it says how many letters fit),
    ATTRIBUTE <letters> TO <name>, CODEBOOK; state in `state.decoded`/`attribution`).
    `cylinder` (accuse plus tracing a questioned cylinder's parts to their sources:
    `final.cylinder` has `sounds` {key: {name, freq? | rate?, voice?}} at true pitch,
    `cylinders` {cid: {deal, label, parts [{id, voice?, words?, true_speed, sounds?,
    clue?}], background? [{sound, true_speed, clue?}]}}, `answer` {part: source cid},
    `play_when`, `min_speed`/`max_speed`, `wrong_ending`, `incomplete_ending`. PLAY
    <letter> AT <speed> describes every sound with pitch/rate scaled by speed /
    true_speed and says how voices sound (words lost when far off); a `clue` is noted
    on first hearing that part or sound within 2% of its true speed. Parts of the
    questioned cylinder are numbered; SOURCE <n> FROM <letter>; CYLINDERS lists.
    Sources kept in `state.attribution`).
    `holmes/menu.py`: story select. `holmes/validate.py`: structural checks.
  - Story sources: `spoilers/stories/<id>/*.toml` (all files in a folder are merged).
    `python -m holmes.build` validates and writes scrambled `holmes/data/<id>.case`.
  - Each source has a private `[test]` section: `walkthrough` (must solve the case, find
    every clue, and hit no misfire replies) and optional `wrong_path` (must reach a bad
    ending). Run `python -m unittest`. Tests never print story text.
  - Shipped so far: `tutorial` (practice case, played and approved by the user),
    `bellboard` (E1, 19 rooms, 12 people; played and approved, "perfect") and
    `bazalgette` (E2, 16 rooms, 10 people, 31 clues; played, finished: "a little clunkier
    than the previous one" because the syntax had grown and the text hadn't caught up,
    since fixed by the signposting rule) and `clocks` (deduction case 2, The Two Clocks of
    Hatherleigh, 21 rooms, 14 people, 39 clues, 9 timeline cards, 8 halfpence; first
    `timeline` case; set "a little harder" than E2 at the user's request; played and
    finished: "very good case") and `medium` (deduction case 3, The Medium's Last
    Sitting, 14 rooms, 12 people, 34 clues, 8 threepenny bits; first `seating` case;
    difficulty "about the same" as Two Clocks; played and finished: "very good", but
    the seating was "too easy": testimony placed every sitter outright) and `fist`
    (deduction case 4, The Operator's Fist, 1887, Lizard coast, 15 rooms, 11 people,
    47 clues, 8 farthings; first `morse` case; a step harder than the Medium, with
    passages whose sender must be inferred; played and finished 2026-11-27. Tape
    reading and DECODE/ATTRIBUTE worked; the snag was noise: a minor fault in one
    fist (an occasional short dash) looked like another fist's wobble, and the player
    chased every discrepancy. Removed. **Every visible quirk in a puzzle should mean
    something; don't add texture that resembles a real tell.** Verdict on difficulty
    (user, 2026-11-27): "wasn't actually that hard". Lots of times and facts turned out
    superfluous; only a few mattered. Next case harder by **depth, not volume**: some
    noise is fine, but the solution should need more pieces logically linked, with
    chains where one inference unlocks the next (fact A + fact B gives C, which only
    matters beside D), rather than single clues that each settle a point.
    And `palace` (E3, The Crystal Palace by Night, 1895, 21 rooms, 10 people, 46 clues,
    8 sixpences; `accuse` with six questions; built for depth per the note above;
    played and finished 2026-11-27: "that was good"; one bug, Pike's keys named a
    screen door they could not open, fixed). Its timed mechanic: the second watchman walks a round (counter
    `round`, `move:` effects, `loc:crouch:ROOM` conditions), stands still while Watson
    is in his room, and a gallery stair opens only while he is there; STATUS shows
    where he is.
    And `cylinder` (deduction case 1, The Wax Cylinder Will, 1894, 15 rooms, 10 people,
    54 clues, 8 shillings; first `cylinder` case; a step above the Palace: the
    questioned cylinder has parts true at two speeds, and several parts' words fit
    two sources; played and finished 2026-11-27: "that was tricky", but it "got easy
    once I realized" the source cylinders fell into two speed groups; after that the
    SOURCE step was just matching phrases. Lesson: **a final puzzle should not collapse
    to bookkeeping after one insight**; build in a second, independent insight (or a
    group that splits again) so the last stretch still needs thought).
    And `ainsley` (E5, The Margaret Ainsley in Dry Dock, 1897, 19 rooms, 12 people,
    40 clues, 8 florins; `accuse` with six questions; a vertical maze from the
    forecastle head to the dock floor; aboard ship FORE/AFT/PORT/STARBOARD are parser
    directions (north/south/west/east); built per the lesson above, with several
    independent strands; played and finished 2026-11-28: one find early on settled it
    and the rest was "going through the required motions"; that find is now gated, see
    "Gate near-conclusive evidence". Also gave rise to withheld SHOW evidence).
    And `icewells` (E4, The Ice Wells of Battlebridge Basin, 1883, 19 rooms, 13 people,
    45 clues, 8 half-crowns; `accuse` with six questions; built to the 2026-11-28 rules:
    five plausible suspects narrowed in stages, nothing near-conclusive found alone,
    no telling reactions; the yard's books are ruled tables to cross-check; played and
    finished 2026-11-28: "very good". The user liked that almost everybody seemed
    suspicious about something, liked the second, separate crime (a red-herring crime
    with its own question), and could not narrow it to the culprit until the end.
    **Take the principle, not the template** (user, 2026-11-28): uncertainty is good,
    and it should be hard to narrow it down to anyone until the end. Don't make every
    case "many suspicious people plus a second crime", or it becomes predictable. Vary
    the source of doubt: someone being framed, people who plotted something but never
    carried it out, a second crime sometimes, honest people with embarrassing secrets,
    and so on).
    And `sunprints` (deduction 6, The Sun Prints, 1888, 16 rooms, 12 people, 39 clues,
    8 crowns; first `shadows` case: `final.shadows` has `plates` {pid: {deal, label,
    noted}}, `answer` {pid: "3:05" | "another day"}, `tolerance` (minutes), and
    `wrong_ending`/`incomplete_ending`; PLATES lists the plates found, DATE <letter> AT
    <time> or DATE <letter> ANOTHER DAY fixes one (kept in `state.attribution`); the
    case supplies a sun table and a garden plan in prose and the player works out each
    plate's time from its shadow's bearing and length; seven questions after; played
    and finished 2026-11-28: "that was a good case". Fixed in play: a "stable clock"
    named in text with no stable or clock behind it (stray texture, removed); the
    culprit's Christian name used by others but never given by her (now in her
    greeting: **anyone referred to by another name must be introduced by it**). The
    user misread one plate by missing the table rows past due west: "a little sneaky
    but not really", which is about the right pitch for a trap in the working).
    And `chess` (deduction 7, The Chess Column, 1889, 18 rooms, 13 people, 51 clues,
    8 double florins; first `cipher` case: `final.cipher` has `problems` {pid: {deal,
    label, stipulation, board (8 strings, rank 8 first; KQRBNP White, kqrbnp Black,
    `.` empty, `?` a man of unknown colour), text, key, turned, clue}} and `keys`
    {kid: {deal, label, letters (64), grid (as seen, `?` illegible)}}, plus
    `incomplete_ending`. PROBLEMS lists, PROBLEM <letter> draws a diagram, KEYS lays
    out keys found, DECODE <letter> AS <words> checks a reading (on a miss it says only
    whether the letter count fits the black men). `key`/`turned` are for the
    validator, which checks each board reads as its text. The final needs every
    problem read, then seven questions; built a step harder than the Sun Prints,
    with several independent insights in the reading. In play 2026-11-28: reading a
    turned board in the head is "hard, but a good hard"; Gilchrist's search was gated
    on an unguessable ASK topic, now opened by SHOW PROOF TO GREGSON; finished
    2026-11-28: "that was a good one". Also missed in play: a whole location
    (Kensington) named only once in a street description; worth naming far-off places
    in more than one person's talk).
    And `rocklight` (E6, The Rock Light, 1882, 13 rooms, 8 people, 40 clues,
    8 half-sovereigns; `accuse` with seven questions; a rock lighthouse whose rooms
    are stacked one above another, with a tide on the rock (counters as in E2: the
    gully and the old stump only at low water, the landing shut at high water);
    the source of doubt this time is a frame-up; permission gates open by SHOW to the
    Coastguard officer as well as by ASK; played and finished 2026-11-29. Fixed in
    play: "cask" named the row, not the broached cask; the journal could be tested only
    by re-examining it (now TAKE the wash-leather from the bucket and USE it ON the
    journal: **a test the player can think of should be an action they can do, with
    the obvious tool**); and the culprit's cut hand was never explained (now blood on the
    forced cupboard hasp): **every suspicious detail planted on the culprit needs its
    cause findable in play**).
    And `panorama` (E7, The Panorama, 1890, 11 rooms, 11 people, 37 clues,
    8 sovereigns; `accuse` with six questions; a panorama rotunda off Leicester Square:
    dark passage, viewing platform, limelight gallery above, machinery room below, the
    false foreground between rail and canvas, the ring passage behind the canvas; no
    timer; played and finished 2026-11-29: "the bait and switch was a good a-ha
    moment (it all collapsed then but that's how it was meant to be)". Fixed in play:
    the answer for the intended victim waited on a confession the player had not asked
    for, and the cloak topic did not answer to "coat").
    And `cabyard` (E8, The Cab Yard, 1886, 14 rooms, 13 people, 41 clues, 8 coppers;
    `accuse` with seven questions; Hemsworth's cab yard in Lisson Grove, Dorset
    Square, the Baker Street rank and the Volunteer, Hanover Gate. The route puzzle is
    done in the head, like the Sun Prints: a Register Book (sealed registers count only
    hired miles), four waybills, and a Cabman's Distance Book table in quarter miles
    (written as fractions, 1¼, so the clock-time test is not tripped); the player
    finds each cab's unaccounted miles. A blotted figure is the gap to infer. Not yet
    played; in play the user asked that each register reading be noted, not only
    shown: **any figure the player must calculate with goes in the notebook**;
    finished 2026-11-29: "that was good". The user's snags were mostly their own, but
    two were real: the potman's SHOW trigger had nothing pointing to it (now he says
    what would make him talk, and the whip works as well as the cuff-link). That
    lesson, "a reluctant witness should say what it would take", is **superseded** by
    "No character announces they will matter later" (2026-12-01); and the
    proprietor was "the governor" without ever being named so).
    And `bullion` (deduction 8, The Bullion Van, 1887, 16 rooms, 15 people, 35 clues,
    8 shillings; a theft, not a murder; first `compartments` case: `final.compartments`
    has `leg`, optional `diagram` lines, `places` [{id, label}] front to rear, `people`
    {key: {name, aliases, when, fixed}}, `answer` {person: place}, `wrong_ending`,
    `incomplete_ending`; TRAIN shows the carriage, PLACE <name> IN <n> (several may share
    a compartment), UNPLACE <name>; kept in `state.attribution`. Exits may now be plain
    names as well as directions ("compartment 4", "off-side", "bullion van"), so a held
    train's doors are walkable: GO COMPARTMENT 4. Played and finished 2026-11-29.
    Fixed in play: a cigar end described in an ashtray but not takeable (anything a
    player would plausibly pick up and show should be an item); a witness's telltale
    detail blurted out unprompted (now it grows from his story); the footboard named only
    in the room title; ASK needed "about" and the speaker's own pronoun).
    And `poison` (deduction 9, The Poison Book, 1884, 13 rooms, 10 people, 33 clues,
    8 sixpences; `accuse` with seven questions; a chemist's shop and surgery in Upper
    Street, Islington, and the dead man's house in Compton Terrace. The puzzle is dose
    arithmetic in grains and fluid ounces, worked in the head from the analyst's figures,
    a dosing chart, the poison book, the prescription book and a stock bottle; decimals
    are written in words ("two grains and two tenths") so the clock-time test is not
    tripped. A multi-line table inside a `details` entry is written as an
    [[items.X.details]] array table with a """ string, not inline with 
 escapes.
    In play, partway: the sums were "a good hard", but the books then gave the answers
    away, so the decisive count moved into a followup accusation; finished 2026-11-29:
    the user liked the followup mechanic and the ending). Item names are now matched as
    the parser reads a typed line, so "No. 7" answers to "no 7".
    And `hammam` (E9, The Hammam, 1889, 15 rooms, 12 people, 51 clues, 8 shillings;
    `accuse` with seven questions; the Stamboul Baths, a Turkish bath in Jermyn Street,
    the morning after a death in the laconicum, with the night's bathers held in their
    sheets. Bathers are known by numbered brass checks, and the records are tables: the
    attendant's hot-room slate and his temperature book. The laconicum can be borne for
    three actions, then Watson staggers out (counter `heat`). A character can carry a
    `clue` noted when examined, so a body seen in a bath sheet can be evidence. Built a
    step harder by depth: several records to cross-check against what people saw. No
    followup stage. Played and finished 2026-11-30. Fixed in play: Holmes called Watson
    "sir"; the alcoves did not answer to their numbers, and two occupied ones had no text
    of their own; the cigarette ends said whose they were outright. The user's main
    note, the right accusation answers standing out by length, led to the rule above
    and a pass over every case).
    And `mint` (E10, The Royal Mint, 1888, 15 rooms, 13 people, 57 clues, 8 sixpences;
    a theft, not a death: a half-crown reverse die missing at the evening count;
    `accuse` with seven questions plus a followup (where the police will find the die,
    which leaves the Mint and cannot be reached in play). Exploration of the coining
    process: die room and die book, hardening shop, press room, engine house, melting
    house, rolling room, weighing room, assay office, gate lodge with the police's
    gate and key books. Built a step harder by depth. Played and finished 2026-11-30:
    the user had the culprit well before the end, then bogged down because one missed
    conversation held back a right answer, and hints kept sending them over old ground
    (fixed: hints follow the player; a not-yet refusal that sounded final; a passed
    message that only one ASK accepted; "the search" covering only one of two; a
    reasonable wrong motive with no choice; "longest" sentence for "shortest").
    **One missed conversation should not stall a whole case**: if a right answer hangs
    on a single talk, make that talk easy to reach and give it more than one route).
  - **Every case has a date** (user, 2026-12-01): `case.date = "Monday 14 May 1900"`,
    the day the case is played, shown under the title in NOTEBOOK.
    `test_every_case_has_its_date` checks the weekday against the calendar and the year
    against `case.year`. Work it out from the case's own dates when writing the bible,
    and don't put Holmes in two cases on one day (the Cab Yard was moved a week for
    that).
  - **Long-case engine** (added 2026-11-30 for the London case):
    - `case.draft = true`: validated and tested (every clue written so far must be
      found by the walkthrough), but not shipped to the menu and needs no `final`.
    - `case.parts` [{id, title}] and `part` on each clue: NOTEBOOK groups notes under
      the parts; NOTEBOOK <part> shows one.
    - `case.travel` {from [rooms where a cab may be had], not_here, text, effects,
      places {room: {name, aliases, when, text?, effects?}}}: CAB TO / TAKE A CAB TO /
      DRIVE TO <place>, or GO TO <place> where no exit answers; MAP lists the places
      known (`when` holds). A ride is one timed turn plus its effects.
    - Effect `ending:ID`: a bad ending met in play (too late), shown in full and counted
      as a wrong conclusion; it must be followed by `restore`. Effect `checkpoint`
      saves the whole world (where a deadline begins); `restore` puts it back, keeping
      the notebook, wrong conclusions, and hints bought.
    - `presence` may be [{when, text}] for someone who goes about with the player.
    - `surface = true` on a container: "On the table you see...".
    - **Don't hang a step the case depends on on `once = true` in `every_turn`**: its
      key is its place in the list, which an edit shifts, so a save made before the edit
      can think it has fired (user, 2026-11-30: the Saleroom's reply never came). Give
      such events a `when` that is false once they have done their work instead.
    - HELP lists a case's own verbs: `case.help` (lines written out with usage) or, by
      default, the verb names. Give every new verb a `case.help` line (user, 2026-11-30).
    - `follows_when` on a person: while it holds, they go wherever the player goes.
      A `presence` entry with `silent = true` says nothing (Holmes at Watson's elbow).
    - EXAMINE <thing> IN/WITH <thing> tries the story's actions for the pair (reading
      a book in a looking-glass); an unknown second thing is ignored.
    - **A real clock** (added 2026-12-02 for The Trial): `case.clock` = {counter, end
      ("24:00" is midnight), costs {verb: minutes}, default, when}: each timed command
      spends minutes by its verb (a failed one nothing), and status lines may show the
      hour as {time} ("7:46 p.m.", "midnight"; don't follow it with a full stop).
      `case.travel.time` = {counter, same, between {"zone zone": minutes}} with a `zone`
      on each place: a ride spends its own time and no command cost; "city city"
      overrides `same`; MAP in the street shows each ride's minutes. Hours are
      `visible_when` on people, `when`+`blocked` on doors, and `every_turn` events that
      see the player out at closing or move someone at an hour. `[test] pressure` =
      {at, counter, spare [per day]} fails if the walkthrough ends a day with time to
      spare. WAIT spends `wait_turns` ticks at the `wait` cost.
    - The passing-mention reply no longer catches part of a hyphened name ("table" for
      the "writing-table") or a container that holds a find (user, 2026-12-02).
  - **Difficulty trajectory** (user, 2026-11-27): make each new case a little harder than
    the last, unless the user says the latest one was a little too hard. Don't ask about
    difficulty each time; just step it up.
  - **Final puzzles must leave gaps to infer** (user, 2026-11-27, on the Medium's seating):
    testimony should not hand over the whole answer piece by piece. Leave a gap or two
    (a seat, a card, a field) that no one states and the player must work out from
    constraints: elimination, "two places from", "had the fire at her back", a detail
    in a room. Validate privately that the gaps have exactly one consistent answer.
    Bibles live in
    `spoilers/stories/<id>/bible.md`.
  - Timed cases (added for E2): `case.counters` (named ints), conditions `lt:/ge:/eq:NAME:N`,
    effects `add:NAME:N` / `setn:NAME:N`, `case.every_turn` events run after each timed
    command (meta verbs like NOTEBOOK, HINT, LOOK, STATUS are free, and so is any command
    that came to nothing: engine refusals go through `Game.fail()`, user's request
    2026-11-26), `case.status` lines
    shown after each room and by STATUS, and WAIT running `case.wait_turns` turns (stops
    early when something happens). E2 uses these for a tide cycle and lantern oil.
  - A scripted walkthrough must respect the clock: plan the order so tide-gated places are
    visited in a low-water window. Trace a walkthrough's room/counters/clues without prose
    before committing it.
  - The walkthrough test also fails on any character's own "unknown topic/show" reply, so
    every ASK and SHOW in a walkthrough must hit a written answer.
- Puzzle mechanics needed by the lineup: room/inventory/examine parser, notebook of clues,
  "listen at speed" for cylinders, timeline builder, logic-grid/seating input, Morse
  input/codebook, tabular record viewer, delayed-message queue, save/load per story.

## Working with the user

- They pay per token on other plans; this plan has no usage cost, so thoroughness is fine.
- **Direction from here** (user, 2026-11-30, after The November Fog):
  - **Cases from now on are bigger than cases 1 to 19**, and **less linear, more
    expansive, a little more "open world"**: places the player can roam and come back
    to, several threads open at once, the next step worked out rather than handed over.
  - **Noise that costs time, and a "wrong track" ending** (user, 2026-12-02, while
    playing The Language of Flowers). In timed cases, put in real noise: places, people
    and whole threads that seem relevant and yield clues and items, but serve a wrong
    theory, not the solution. Against a clock, following the wrong train of thought
    burns time, so "talk to and examine everything everywhere" stops being a strategy.
    When the case ends wrong (accusation or final mechanic) and the player LACKS what
    the right answer needs (the right choices were never opened), play the worst
    ending: Watson went off on the wrong track. That ending sends the player back to the
    START of the case, not to a checkpoint. A wrong answer given when the evidence for
    the right one was in hand keeps the usual wrong-ending behaviour. Never tell the
    user which threads are noise. Starts with The Balloon Race (user's choice); The
    Language of Flowers keeps its loose clock as built. It needs a clock tight enough
    that following everything does not fit.
  - **The next case has the race** that The November Fog was meant to have, built so
    it cannot be skipped (an early right accusation leads into it, never around it;
    hints say "ready" only after it). The engine already has `checkpoint`/`restore`,
    `ending:`, `case.travel` and `[test.deadline]` for it.
  - **How a chase case ends** (user, 2026-11-30, after playing The Saleroom: accusing
    after the chase "made the accuse pointless", and TALK caught the man so ARREST was
    never used). The order is:
    1. When the player has found what the right answers need, Holmes comes to Watson
       unasked (a state-based `every_turn`, not `once`), asks if he has put it together,
       and points to ACCUSE. A player may accuse sooner.
    2. A right accusation (`final.lead_in`) is not the end: Holmes agrees but names one
       thing still unproved, and the step that proves it (a wire, a search) opens only
       now. A wrong one plays its bad ending as usual.
    3. The proof starts the chase, with a `checkpoint`.
    4. The chase is a real choice of where to go (three stations, say), told to the
       player when it starts; the right one is deducible from a quiet find made earlier
       that never names it outright. **No place the chase needs is on the map or
       reachable before the chase starts**, so it cannot be scouted or rushed.
    5. TALK to the quarry gives banter only; **ARREST** (or the case's verb) catches him
       and closes the case with `solve:`, since the accusation is already made.
- **The Saleroom's villain is Arsène Lupin** (user, 2026-11-30: "a little more fun,
  even if it's already been done"). Leblanc's work is public domain; Leblanc's own
  Herlock Sholmès stories and Frogwares' *Sherlock Holmes versus Arsène Lupin* (2007)
  have done the pairing, so don't follow their plots. The user knows Lupin is behind
  the swap; **who he is among the people met is the mystery, not to be learned until
  near the very end**, and **naming him leads to the race** (he is getting the real
  painting away). **He slips out of custody in the conclusion**, as Lupin always does.
  In 1895 he is young, early in his career (Leblanc's first story is 1905).
  - **Built 2026-11-30, then recast the same day** (I let slip who it was; the user
    asked for a different answer, chosen privately, plus a subtlety and linearity pass
    from a fresh reviewer): case id `saleroom`, "The Saleroom", 1895, shillings: 41
    rooms, 24 people, 70 clues, 9 shillings. A wire to Paris whose reply arrives some
    turns later is part of the late chain; `final.lead_in` may be a list; the plan is in
    `spoilers/stories/saleroom/bible.md` (private). Open from the start: the auction
    house in King Street, and across London the restorer (Fitzroy Square), the framers
    (Long Acre), the St James's Street rank, Vine Street station, the agency (Soho),
    the Savoy, the Charing Cross Hotel, Belgrave Square, and Pimlico (gated on finds).
    Played and finished 2026-11-30; the user liked the misdirection but not the
    ending's order, so it was rebuilt to the chase-case order above: Holmes's nudge,
    the accusation, then the wire to Paris as proof (the telegraph office appears only
    then), then a chase to one of three stations (Cannon Street, Charing Cross,
    Victoria; none reachable for the chase before it starts), ended by ARREST.
    `[test.deadline]` checks the race; `follows_in` keeps the guide inside the house.
    Now 41 rooms, 24 people, 73 clues, 9 shillings.
- **The Seismograph built** (2026-12-01, first of the technology backlog): case id
  `seismo`, "The Shide Pendulum", 1896, Isle of Wight, shillings: 39 rooms, 26 people,
  68 clues, 9 shillings. Open across the island: Cowes (hotel, Parade, Castle,
  coastguard, High Street, quay), a house and works between Cowes and Newport with a
  river inn and wildfowlers' huts, Newport, Shide (Milne's observatory), and Ryde. The
  record is drawn as a text strip, a character to a minute; working it out is a TELL to
  Holmes that opens the next stage. Built to the chase-case order above. Island travel:
  FLY TO / TAKE THE TRAIN TO / TRAIN TO (engine: "fly" is a CAB verb, and fly/train
  phrases). Plan in `spoilers/stories/seismo/bible.md`. A fresh reviewer's subtlety and
  linearity pass was applied before play (2026-12-01). In play (2026-12-01): ASK ABOUT
  THE PETREL failed because "petrel" was also the skipper's name (the engine now tries
  the words as a topic first); six people announced what would open them up (rewritten,
  and the rule above added); one answer choice was gated on a find that hinted at its
  thread without supporting it, so HINT said "ready" while the find that does support
  it was still to make (now gated on that find). **Gate a right answer on what
  supports it, not on its first faint hint**: `ready` trusts those gates. A clue's
  meaning must not be equally explained by the innocent story (mud on boots that the
  river path would also give). **A door named in a room is read as a way through**
  (user, 2026-12-01): if it isn't an exit, give it a blocked exit (an exit with no
  `to`) that says why and points to what can be seen, and let plural and singular
  ("huts", "hut") reach the same item. OPEN on such a door gives the same reason
  (unless a story action or an openable item answers first). Every case was swept
  for this on 2026-12-01.
  Finished 2026-12-01: "that was good"; several people stayed suspect until a couple
  of pieces of evidence were put together.
- **The rest of the technology backlog is set aside** (user, 2026-12-01: "not really
  feeling the other tech plots"). Next, explore **the 1900s, up to 1903** (user,
  2026-12-01: the timeline now runs through 1903, Holmes and Watson's last years
  together before his retirement; nothing later for now).
  Mind the canon: Holmes and Watson are together at Baker Street until about 1902;
  Watson has married again and moved to Queen Anne Street by January 1903 (*The
  Blanched Soldier*); Holmes retires to the Sussex Downs in late 1903 or 1904, and
  later cases (*The Lion's Mane*, 1907) are his alone, narrated by him.
- **The Playfair Telegrams built** (2026-12-01, chosen by the user from the ten above):
  case id `playfair`, 1900, London, sixpences: 33 rooms, 25 people, 87 clues,
  10 sixpences. The user's choices: **no chase** (the accusation ends it, after two chase
  cases in a row); **the keyword is the puzzle**, then a few short wires decoded by hand;
  **about the Saleroom's size**. Open across London from the start (Baker Street, Pall
  Mall, Pimlico, the mortuary, Throgmorton Street), more places as they are named. New
  engine: `case.playfair` = {wires {wid: {deal (clue or list of clues), label, groups,
  text, key (validator only), clue}}}; WIRES lists (WIRES <letter> shows pairs), SQUARE
  <keyword> draws any square (a tool that never says if the keyword is right), DECODE
  <letter> AS <words> checks a reading (J as I, the X's dropped; only once that wire's
  square has been drawn, so a reading guessed from the news is no use; a miss says only
  whether the letter count fits). The validator checks every wire enciphers to its groups
  with its key, and that no text has an X. Plan in `spoilers/stories/playfair/bible.md`.
  In play (2026-12-01): places came onto the map with no note naming them (a note
  said "the Morning Clarion" but the map said "Fleet Street"): **a place joins the map
  only when a note names it by the map's name or an alias**
  (`test_map_places_are_in_the_notebook`; a chase's deliberate reveals go in `[test]
  map_untold`). "Ways on" no longer lists doors that lead nowhere (exits with no `to`).
  Places too alike to tell apart in passing (Kennington, Kensington) should not share a
  case. HINT says "ready" at about 87% of the walkthrough. Also fixed in play: a
  thing mentioned inside another's description (the Clarion's night book) gets its own
  item with its contents; an aside that invites a guess (the surgeon on "a right-handed
  man") was cut; a character's suggestion to show something to Holmes that led nowhere
  was cut, not answered; SQUARE now explains reading a pair with worked examples.
  **Finished 2026-12-01: "that was good."** A fresh reviewer's pass was applied
  before play. Not yet played.
- **The Exchange built** (2026-12-01, chosen by the user): case id `exchange`, Friday 14
  March 1902, London, sixpences: 29 rooms, 22 people, 69 clues, 10 sixpences. The
  user's choices: ending my call (accusation plus a followup); **rebuild the board**;
  about Playfair's size. New final type `switchboard` (`holmes/puzzles/switchboard.py`):
  `final.switchboard` = {title, intro, positions [{id, label}], nowhere, calls {key:
  {name, aliases, when, start, end, fixed}}, answer {call: position or "none"},
  wrong_ending, incomplete_ending}; BOARD draws it (positions with their calls in time
  order), PLUG <letter> INTO <position> or NOWHERE, UNPLUG <letter>; the board is
  settled before the questions, like the carriage. BOARD used to be an alias of
  TIMELINE; it now goes to whichever the case has. HINT "ready" at about 75% of the
  walkthrough. A fresh reviewer's pass was applied before play (the first draft gave its
  twist away in the theatre and its board was mostly lookup). Played and finished
  2026-12-02: "good and hard". Three real gaps, fixed after: **the order of events must
  be fixed by a find, not left to inference** (nothing said the call came after the murder;
  now an untouched cup of beef tea fixes the death, and the call office's nearness is said
  in the story); **an innocent suspect's account needs a witness with no reason to lie**
  (the leading man's story rested on his own word and his dresser's, and a letter could
  explain his state as well; now the call boy saw him go down after the pass door);
  **an alibi's hole must be a place the player can see** (the back stair past the porter
  was never named; now it is, in the hall and in the flat).
- **The Trial built** (2026-12-02, chosen by the user): case id `trial`, Sunday 20
  October 1901, London, sixpences: 29 rooms, 21 people, 62 clues, 11 sixpences. The
  user's choices: **days and sittings** (three evenings to roam London, each followed by
  a sitting of the court in which the player picks counsel's questions); **a real but
  forgiving clock**; about Playfair's size. New engine, `holmes/puzzles/court.py`:
  `case.sittings` = {sid: {title, intro, witnesses [{who, when, evidence, effects,
  recall, limit (default 2), questions [{id, label, when, text, effects}], none}],
  outro, effects}}; the effect `sitting:SID` plays one; a question put sets the flag
  `asked_<id>` (the validator knows these); a `recall` witness is called only if one of
  his questions is open; `case.counsel` names defence counsel. At the question prompt
  NOTEBOOK works, a number out of range is refused, and Enter asks "No more questions?"
  before giving a witness up. The last sitting ends in a **luncheon adjournment** (a
  short clock in the hall) where ACCUSE gives counsel the case; when it runs out the
  effect `accuse` plays the closing anyway. `final.wait` = {when, text} (a trial only;
  the validator insists) makes an earlier ACCUSE say "not yet" at no cost: the closing
  comes on a fixed day whatever has been found, so this is not the gate on evidence the
  accusing rule forbids. `final.restore_on_wrong` sends a wrong verdict back to the
  checkpoint (taken at the start of the last evening). The clock: counters `left`
  (minutes to midnight) and `day`; the next sitting plays when time runs out; RETIRE
  ends the evening early. **Rebuilt after play (user, 2026-12-02: "figured everything
  out on the first night with time to spare... the player should have to prioritize his
  work")**: real costs per action, rides by distance, people's hours and doors that
  shut, evenings to midnight (Sunday from 4:30, Monday from 4:15, Tuesday 6:15 to nine, when
  Holmes needs Watson), so that doing everything takes every minute and a normal player
  must choose what to drop; `[test] pressure` keeps it so. Then eased (a question 6 minutes, a look 3, longer Sunday and Monday) to the user's rule: **in a timed case, perfect play (doing everything) takes about two-thirds of the time available, leaving a third for wiggle room** (user, 2026-12-02); `[test] pressure` checks each evening. And at the closing, the player wondered whether something was to be fetched for counsel: say plainly (in the text and the "not yet" reply) that ACCUSE is the whole of it; `final.restore_text` tells a player sent back where they are and what to do. **A clock is only pressure if
  the work exceeds the time**: measure the walkthrough against it, evening by evening.
  Turn events stop once the case is closed.
  The closing's right answers are gated on what was **put in court** (asked_ flags,
  defence witnesses' flags), not only on finds: a fact must be in a witness's mouth to
  count. **Witnesses change after they testify** (greetings by day or by what was put to
  them). A fresh reviewer's pass was applied before play: the decisive papers moved
  behind Monday's and Tuesday's evidence, a further suspect's thread was added (three
  rooms), a second route for one witness's evidence, and the endings tell only what was
  put. Plan in `spoilers/stories/trial/bible.md`. Clock rebuilt mid-play (above).
  **Finished 2026-12-02: "that was good"** (played on the old timetable). Also fixed
  in play: at the luncheon adjournment an evening closing-time event put Watson in the
  street, which read as failure (evening events now skip that day). The best ending,
  won by saving Ambrey's last recall question for the right one, is to stay a hidden
  "S-rank" ending with no nudge (user: "a fun easter egg sort of conclusion"); a case
  may have such an ending, with only the silver ending's last line pointing at it.
- **The Language of Flowers built** (2026-12-02, chosen by the user; The Balloon Race
  comes next, at the user's wish): case id `flowers`, Friday 24 April 1896, Kensington
  and about London, shillings: 44 rooms, 30 people, 122 clues, 11 shillings. The
  user's choices: **accusation plus a followup**; **find the right handbook** (several
  period flower books disagree; which one the sender used is the puzzle, with the best
  clues in the bouquets themselves); **a loose clock** (Friday 11 a.m. to midnight,
  Saturday 8 a.m. until the inquest at four, when the accusation plays; after that the
  clock stops; perfect play takes about 60% of the time); **bigger than Playfair**. New
  engine, `holmes/puzzles/posy.py`: `case.posies` = {books {bid: {deal, name, aliases,
  preface, entries [{names, meaning, keys, flowers}]}}, bouquets {qid: {deal, label,
  ribbon, flowers [{id, text, when?, unknown?}], readings {bid: text}, clues {bid:
  clue}}}}. BOUQUETS / BOUQUET <letter> list them, HANDBOOKS / HANDBOOK <book> show the
  books, LOOK UP <flower> IN <book> one entry ("look up" alone still looks upward), and
  DECODE <letter> BY <book> AS <words> checks a reading (one key per flower the book has,
  in order, matched by prefix; any book's reading is accepted, since choosing the book
  is the player's work; a flower still blotted blocks it). Readings are kept in
  `state.decoded` as "qid:bid"; finds that deal a bouquet or book say where to see it.
  The validator checks every reading fits its book. HINT "ready" at about 95% of the
  walkthrough. A fresh reviewer's subtlety and fairness pass was applied before play. Plan
  in `spoilers/stories/flowers/bible.md`. Played and finished 2026-12-03: "that was
  good". Fixed in play: a bare exit name ("back") did not move; a find's note implied
  a book was taken; a book a character held could not be had (now she hands it over);
  a hint named a place not on the map; a reply due "in ten minutes" counted commands
  (now clock timers); ASK <person> TO <request> and TELL <person> ABOUT <subject> now
  reach topics; **two answer choices of the same kind (two money motives) must each say
  whose or which**, or a player's right idea reads as the wrong choice.
- **The Balloon Race, the user's choices** (2026-12-03): **accusation only** (no
  followup, no chase); **plot the track**: the final puzzle places the balloon on a
  gridded map hour by hour from winds aloft, ballast and gas, checked against
  sightings, with an hour or two left to infer; **the two-thirds clock** (the
  solution's work about two-thirds of the time; everything, noise included, far more);
  **bigger still** than Flowers (50+ rooms, more noise threads to get lost in).
- **The Balloon Race built** (2026-12-03): case id `balloon`, Sunday 14 September 1902,
  London and Kent, sixpences: 55 rooms, 33 people, 71 clues, 12 sixpences. **A day and
  a half** (user, 2026-12-05, after running out of time twice): Sunday from 1 p.m. to
  midnight (RETIRE ends it), then Monday 8:30 a.m. to 9 p.m., when the Aero Club's
  committee sits and the accusation is put (forced: no drawing back). On Sunday offices
  and shops are shut and the scene in Kent is fresh. The first build was one Monday, and
  it **forced an order**: the scene a rational player makes for first (where the balloon
  came down) could not be used until the start (Nine Elms) and two London offices had
  been seen. **In a timed case, the place a sensible player goes first must pay, and no
  map place or key find may hang on visiting one particular place first.** Costs: go,
  look, talk 2 minutes; ask, show, tell 7. The solution's work takes about 60% of the
  time; the noise threads take more than all of it. HINT "ready" at about 96%. Plan
  in `spoilers/stories/balloon/bible.md`. New engine:
  - Final type `track` (`holmes/puzzles/track.py`): `final.track` = {title, intro, cols
    ("ABCDEFGHIJ"), rows, legend, marks {square: {short (6 letters at most), name}},
    craft {key: {name, mark (one letter), aliases, when}}, hours [{id, label, aliases}],
    answer {"craft:hour": square}, wrong_ending, incomplete_ending}. CHART draws the
    squared map with what is plotted, PLOT <craft> <hour> AT <square>, UNPLOT; kept in
    `state.attribution`. The chart is settled before the questions, like the carriage.
    `wrong_note` (user, 2026-12-05: a wrong chart gave no idea where it went wrong) notes
    which craft's track is wrong, never which hour. **A hint that teaches a method must
    teach it exactly**: "the height at each hour" sent the player to the wrong square.
  **Played 2026-12-05, given up at the chart** (every answer right, one square wrong;
  the user asked to have it explained). The user's verdict: the killer was plain from the
  start (only three balloons aloft, and an early account cleared the man on the ground),
  so the case was all proof and no doubt; and an exact chart with no slack made one
  square a whole failure. Lessons: **the setting must not shrink the field to one by
  itself** (who could physically have done it has to include several people, with the
  doubt lasting until late, per "Never only two real suspects"); **a worked final
  puzzle should judge what matters, with slack where the evidence is loose** (a
  tolerance, or only the hours a deduction rests on), and should help find the error.
  - **The wrong track** (the rule above): `final.wrong_track` = {ending, text} plays when
    an answer is wrong and some right choice was never offered (or a craft never known);
    `Game.restart_case()` then begins the case again from the start, keeping only the
    tally (wrong conclusions, hints bought, turns). A wrong answer with the evidence in
    hand is an ordinary wrong ending.
  - The `accuse` effect now forces the question: no Enter to draw back, no "final word?"
    (`final.forced_text` says so).
  - Travel places may have a `region` ("london", "kent"), so one `between` entry
    ("london gravesend") times a ride from any zone of it; `case.travel.title` heads MAP.
  - `[test] noise`: lists of commands, each from a fresh game, that walk the threads the
    walkthrough cannot fit into the day; with the walkthrough they must find every clue.
  Not yet played.
- Next step from here (2026-12-03): the user plays The Balloon Race, then chooses again from
  the hooks left above (Coronation, Thousand Miles, Game Book, Polling Day, Reading
  Room), bigger and more open, per the direction above. Census Night stays the
  finale (built last of the main cases); Letters from Sussex (the Wiggins unlockable)
  is put off further, at the user's wish.
