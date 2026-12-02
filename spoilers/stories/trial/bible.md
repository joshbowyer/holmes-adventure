# The Trial (PRIVATE: spoilers)

Case id `trial`. Sunday 20 October 1901 (case.date): Verey calls late Sunday afternoon; the
trial sits Monday 21 to Wednesday 23 October at the Old Bailey (the old Sessions House;
prisoners lie in Newgate overnight, demolished 1902). Murder: Thursday 10 October 1901.
Sixpences (10). Twist: **no**. Counsel: Lionel Verey, K.C. (defence); Pargiter, K.C.
(Crown); Mr Justice Dallow. Edward VII's reign: King's Counsel.

## The truth

**Augustin Coulthard**, 68, retired tea merchant (Coulthard & Quarles, Mincing Lane), of
9 Camberwell Grove, killed in his study at about 10:20 p.m. with his nephew's malacca
(silver band engraved W. C.) by **Godfrey Ambrey**, solicitor, New Square, his executor
and sole surviving trustee of the late Mrs (Sophia) Coulthard's marriage settlement:
£8,000 Great Western debentures, life interest to Augustin, then to **Wilfrid**. Ambrey
sold the stock in July 1899 (Westralian gold shares, with three other trusts' money) and
since then paid Coulthard's "dividends" into his bank by his own private cheques. Coulthard,
careful with money, noticed whose cheques they were; on Wednesday 9 October the bank
answered him: Ambrey's private cheques since July 1899, not the Company's warrants; the
stock transferred out of the trustees' names that month. Thursday morning he wrote
two letters, press-copied in his letter book: to Ambrey, "Bring the securities ... here
tonight at ten, or I lay the matter before the Law Society on Friday"; to Wilfrid, come at
nine about the settlement and his allowance.

**The night.**
- 9:00 Wilfrid arrives; stick into the hall stand (Mrs Sowden lets him in).
- 9:15 quarrel: the allowance and Lily Tregear (parlourmaid dismissed in June); the
  settlement never reached.
- 9:40 Wilfrid storms out without his stick, in his brown ulster (fawn coat at home on his
  door; Mrs Ashlin brushed it at 9:00). Ambrey leaves the Hermitage, St James's Street
  (hall book: out 9:40), fawn covert coat, takes Merriman's cab at 9:50.
- 9:55 Wilfrid into the Crown and Cushion, East Street, Walworth (Lily at the bar).
- 10:00 Mrs Sowden chains the door; the stick is in the stand.
- 10:15 Ambrey set down at the corner of the Grove; rings; Coulthard unchains and lets
  him in himself: "You are late, sir." Ambrey passes the stand and sees the stick (W. C.).
- 10:20 he has no securities; Coulthard sits at his bureau to write to the Law Society and
  orders him out; Ambrey goes into the hall, takes the stick from the stand, comes back,
  strikes from behind, leaves it by the body, and takes the unfinished letter from the
  flap. The letter book is in the bureau's locked inner drawer, the key on the dead man's
  watch-chain, and Mrs Sowden is moving about below: he leaves it. Same
  minute in Walworth: Wilfrid knocks Spud Murphy down outside the pub (just after the
  quarter by St Peter's); Murphy's nose bleeds on his right cuff; Lily ties his hand.
- 10:30 Ambrey leaves by the front door (his own cane in his hand). Lamp No. 47 at the gate is out (mantle broken
  Tue 8th, relit Fri 11th: Tolley's book). PC Gresley, 291 P, at the corner of Grove Lane
  twenty yards down, in a mist, sees a man in a light coat "with a stick" (Ambrey's cane)
  go up toward Denmark Hill, from behind. Train from Denmark Hill; club again 11:20.
- 11:00 Mrs Sowden finds the body; 11:05 to the station; Hopkins (at Camberwell station on
  the Peckham forgeries) at the house about 11:45, locks and seals the bureau, keeps the
  keys. Ambrey, as executor, asks on Friday that it stay sealed until probate.
- 11:15 Wilfrid leaves the pub (tram both ways, Walworth Road); 11:30 home (Orpwood
  meets him on the stair in the ulster; Orpwood saw the fawn coat on the door at 10:30).
- Friday: Hopkins tells Wilfrid; Gresley writes the whole sentence ("I wish I'd killed
  him myself, the old brute. No, God forgive me, I don't mean that. Who did it?");
  Hopkins deposes only the first half. Wilfrid will not say where he was, to keep Lily's
  name out of it (and he made her promise silence).

## Suspects and doubt

Wilfrid (the Crown's man); Ambrey (club alibi, "the settlement is in perfect order");
Mrs Sowden (alone in the house, £500 under the will, the only account of 10:15); Quarles
(old partner, refused £300 that afternoon, pawn tickets, "alone all evening" at Mrs
Fenner's, Grove Park; cleared by Larkin, the Fox on the Hill's pot-boy, who took him his
porter at his door at 10:15); Lily (dismissed without a character; Pargiter's conspiracy
line); a thief by the garden (the garden door is rusted shut).

## Chains (what opens what)

- Sunday: depositions (Baker Street) → map: Church Street, Stockwell, Scotland Yard
  (New Scotland Yard, the Embankment). Tolley (Grove) → `lamp`. Mrs Sowden →
  `sowden_night` ("You are late, sir"), `stand`, `sowden_lily` (→ East Street),
  `sowden_legacy`. Gresley → `notebook`. Quarles → `quarles` (→ Grove Park) → pot /
  Mrs Fenner → Larkin → `larkin`. Stockwell: Mrs Ashlin → `ashlin_coat`; Orpwood →
  `orpwood`; Wilfrid's room → `uncle_letter`. Walworth: SHOW the illustrated paper to
  Murphy → `murphy`; to Kember → `kember` (he will testify). Lily will not talk.
- Monday (court rises): Ambrey in the Sessions House hall → `ambrey_settlement` ("paid
  into his bank every half-year ... all in perfect order"). Hopkins: SHOW the uncle's
  letter (or ASK about the desk) with uncle_letter + ambrey_settlement → `desk_open` →
  study bureau → `press_copy`, `bank_letter` (withheld). Wilfrid in the cells: with
  murphy or kember → the note → Lily → `lily_will`.
- Tuesday: Ambrey's evidence in chief names the Hermitage (`ambrey_club`, → St James's).
  Evening: SHOW the letter book or bank letter to Verey (or ASK about Ambrey) →
  subpoena → SHOW to Ledsham → `porter_book` (out 9:40, in 11:20; "I whistled him
  Merriman's cab") → Merriman opens on Ambrey → `merriman`.
## Sittings (court.py)

Monday: Gresley (g_face, g_fog, g_lamp[lamp], g_words[notebook]); Lumley (l_time,
l_blood, l_strength); Sowden (s_quarrel, s_stand[stand], s_bell[sowden_night]).
Tuesday (then checkpoint): Hopkins (h_words[notebook, not g_words], h_knuckles, h_desk);
Ambrey (a_will, a_letter[uncle_letter], a_dividends[bank_letter], a_keys); Mrs Ashlin
(ash_coat[ashlin_coat], ash_temper).
Wednesday: recalls if a question is open: Gresley (g2_lamp, g2_words), Sowden (s2_stand,
s2_bell), Ashlin (ash2_coat); defence witnesses when found: Tolley [lamp], Orpwood
[orpwood] (court_coat), Murphy [murphy], Kember [kember] (court_kember), Lily
[lily_will], Merriman [merriman] (court_cab); recall Ambrey, limit 3: amb_club[porter_book],
amb_cab[court_cab], amb_press[press_copy], amb_bank[bank_letter], amb_stick (open once one
of club/cab and one of press/bank are put): "Yes, with the umbrellas, I..." (he swore he
had not been in the house since September). Then the luncheon adjournment: 40 minutes in
the hall (`closing`); ACCUSE there, or the closing runs when the court sits again
(`accuse`); abandoning it plays `no_closing`. ACCUSE before then only says "not yet"
(`final.wait`).

## The closing (right answers, gated on what the jury heard)

seen: a man in a light coat, from behind, by a lamp that was out (lamp put + coat put);
stick: whoever came in at 10:15 took it from the stand (s_stand); blood: a coster's,
Walworth, 10:20 (Murphy); words: the whole sentence (g_words/h_words); where: the Crown
and Cushion with Miss Tregear (Lily); caller: a visitor expected at ten, let in by the
deceased (s_bell or amb_press); who: Ambrey (club|cab and press|bank put); motive: the
settlement theft (press|bank put). Good ending `broken` if amb_stick was put, else
`acquitted`. Wrong: back to the Tuesday checkpoint (restore_on_wrong).

## The clock

Rebuilt 2026-12-02 after play ("figured everything out on the first night with time to
spare"; wants real pressure and prioritising). `left` = minutes before midnight. Sunday
from 4:30 (450); Monday from 4:15 (465, the court rose at four); Tuesday from 6:15 (345)
and it ends at NINE (left 180): Holmes needs Watson at Baker Street (Foreign Office), told
in Tuesday's outro. Costs (case.clock): go 1, take 1, open 2, examine 3, talk 3, ask/show/
tell 6, wait 15 (eased from 4/4/8 at the user's wish, 2026-12-02). Cabs by district (case.travel.time): Baker Street, St James's, the City
(Temple, Old Bailey, Yard), Camberwell (Grove, Grove Park, Church Street), Stockwell,
Walworth; across the river 35-45 min.

Hours: Tolley in the Grove 5:00-7:00 (dusk). No. 9 shut at 10 (Mrs Sowden sees Watson
out). Gresley on nights: at the station from 9:30, on his beat at the Grove corner from
10. Hopkins at the Yard weekdays only, till 9. Hall and cells shut at 8; Ambrey in the
hall Monday till 4:45. Mrs Ashlin locks at 11; Orpwood home weekdays from 7:15. Murphy
till 11. Pubs: Sunday 6-11, weekdays past midnight; Larkin out on his round weekdays
9-11. Merriman on the rank from 7.

Perfect play (the walkthrough, doing everything) takes about two-thirds of the time,
the user's rule: Sunday ends 9:53, Monday about 9:20, Tuesday 8:05 (`[test] pressure`). A normal player will hardly do it all: the threads to
drop are Quarles/Larkin, Kember (Murphy covers the blood), Orpwood (Mrs Ashlin covers the
coat), Hopkins's exhibits, scenery, coins. Missing a Monday question is repaired by
Wednesday's recalls; a wrong verdict goes back to Tuesday 6:15.
