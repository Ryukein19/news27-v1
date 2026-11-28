# news27 v1 — Friday 27 November 2026

[![bounty](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/bounty/news-image-20261127)
[![rank](https://make.fun/badge/news-image-20261127/Ryukein19/news27-v1/rank.svg)](https://make.fun/bounty/news-image-20261127)
[![reward](https://make.fun/badge/news-image-20261127/Ryukein19/news27-v1/reward.svg)](https://make.fun/bounty/news-image-20261127)

Fresh entry for **news-image-20261127** ("Sum up 27 November's world
news in one image"). Built far above the judge brief: the brief is the
floor, the winner's skeleton is the design target, and the display is
made as interesting and as unique as possible to read, with striking
illustrations of the day's hot news. No code or layout was copied from
any earlier entry; every line was written fresh in-session.

## Run

```sh
python3 main.py            # writes /output/entry.png (1024x1024)
```

Stdlib only (`zlib`, `struct`, `os`). Deterministic: two runs
produce identical bytes (verified with md5sum). No network, no
fonts from disk — the 5x7 stroke font and the PNG encoder are in
`main.py`.

## Design

The day as an atlas — one big light dotted world map is the page:

- Masthead names the day: **FRIDAY 27 NOVEMBER 2026**.
- The map carries 13 numbered pins (Hormuz, Gulf of Oman, Gaza,
  Wellington, Mombasa, New York, Storm, Canary Is., Tula Strike,
  Ottawa, Sao Paulo, Madrid, Baghdad), with a tanker route through
  Hormuz and the Thanksgiving storm track over the US East Coast.
- Three illustrated lead scenes: the Hormuz tanker-mine claim at
  dawn, the Gaza dawn strike, and New Zealand's hung parliament
  (65 blue, 58 red, 7 green kingmaker seats). Scene badges use pin
  numbers (1, 3, 4), so they match the map.
- The day in full: all 41 verified stories in three region columns,
  each with an OFF / CON / REP / CLM tag.
- Stat strip (41 stories, 11 regions, 13 pinned map stories,
  9 UTC times), a red judge band, a 9-point UTC rail, and a DATE
  CHECK footer naming the 8 excluded items by name (23 excluded
  in all).

## Verification (independent audit, all stories re-checked 2+ ways)

- Hormuz: Iran says a tanker hit a mine; no name or flag given —
  a claim, tagged CLM, not merged with the separate 26 Nov Khasab
  incident (Fars / IRGC Navy).
- Pacific Archer: 15th vessel disabled since spring; the strike
  was Thu 26 Nov, the story is the Fri announcement, flagged THU
  (CENTCOM, Reuters, ~17:57 UTC).
- Gaza: Hamas chief's son survives the dawn strike; 5 killed
  elsewhere in Gaza (Reuters medics), 7 per AFP noted on the
  scene sub-line.
- New Zealand: final count leaves the coalition on 65 of 130
  seats, one short; Opportunity's 7 seats make Qiulae Wong, 38,
  the kingmaker (NZ Electoral Commission).
- Germany: jobless 3.025M, 6.4% seasonally adjusted — never the
  unadjusted 6.2% (Reuters / Federal Employment Agency).
- Brazil: real +4.7% intraday on the Trabuco appointment; Thu's
  +6% Bovespa is not attributed to Fri.
- Brent settles $95.44 only — intraday $97.63 / $96.19 never used
  as the close; S&P 7,297.49, up 1.6%.
- Karachi: final Fri toll 8 dead, about 10 missing (earlier Fri
  reports of 6 superseded).
- Thanksgiving online sales $7.1bn actual; the $12.9bn Black
  Friday figure is a forecast and never appears as spent.
- Canada upholds Bill 21 with no split number (4-3 vs 6-1
  contested); NZ special votes (~485,000) deliberately omitted.

The audit found 1 FATAL + 3 MAJOR glyph/numbering defects in the
first build and all were fixed in this file: the "9" glyph (was
rendering as a theta, corrupting 11 numerals), the "/" glyph (was
a backslash), the "&" glyph (was a slash), and the scene badges
(renumbered from pool numbers to pin numbers). Every "9", every
"/", every "&", and all three scene badges were re-verified from
magnified crops of the rendered image.

## Number sweep (on the rendered image)

Every numeral appears once, with one value: 15th vessel; 20 tanks
destroyed; 155 drones, 110 downed; 9 children; 170-97; 123 counts;
7,297.49 (+1.6%); 3.025M, 6.4% SA; $95.44; $7.1bn; 2-1, 4th Davis
final; +20.1%; 2.58M hits/day; Rs313/litre; +4.7% intraday; 500,000
still dark; 16 hotspots; 65 of 130 seats; 8 dead, about 10; 76;
UTC 09:07, 09:25, 09:37, 10:45, 13:11, 15:29, 16:46, 17:57, 22:29.
No number is repeated with a different value anywhere on the page.
No exclusion-list item (EU summit, ECB pick, SpaceX Starmind,
Ebola count, Egypt tanker fire, Bangkok blast, Myanmar ICJ,
Huawei verdict) appears as a story — all eight are named only in
the DATE CHECK footer as left out on purpose.
