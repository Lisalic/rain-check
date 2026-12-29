# The pricing game: rules and balance plan

Written on 28 December 2026, before the balance simulation was run once. Results go below the line at the end, whichever way they come out.

## What the owner asked for
The visitor is an insurance clerk, prices about ten contracts and competes with our model. The pool of customers must be large, and it must not be possible to win by always going low or high.

## The rules as first planned
Two of them changed later. The rules of the finished game are at the end.
1. A customer pays a fixed premium every year for ten years. The player says how much a wet year pays.
2. The model makes a sealed offer for the same customer, with the live price formula.
3. The higher offer wins, if it reaches the least the customer will take. That number is secret and lies inside a range the customer admits to.
4. The contract then runs through ten real years, 2015 to 2024, on its own date at its own station. Neither side has seen them: the model was trained through 2014, and the clues end in 2014.
5. After ten contracts, the player wins with more profit than the model, and more than nothing.

Clues: wet days by month at 0.10 inch, always. The exact record for the date and amount, three times a game.

## Why it should resist tricks
- **Too low:** the model gets the customer.
- **Too high:** every customer comes, above all those the model thinks are bad business. That is the winner's curse.
- **The same rule for everybody:** the chance of rain differs about eightfold within a game, so one rule wins exactly the wrong customers.
- **Copying the customer's range:** customers misjudge the weather, so the range is a poor clue.

Ten years per contract instead of one is meant to leave less to luck.

## Who plays in the simulation
| Player | What they do |
|---|---|
| Passer | sends everybody away |
| One rule | always pays the same multiple of the premium |
| Range follower | always offers the same place in the customer's range |
| Both | a multiple, kept inside the range |
| Season rule | a multiple for summer and another for winter |
| Careful clerk | reads the chart with a 15% error, scales it for the rain amount, calls the office for the three largest premiums, keeps a margin, turns away customers who want too much |
| Expert | has the exact record every time |

Each trick may choose its best setting on 2,000 deals. It is then judged on 4,000 other deals. That is generous to the tricks.

## Pass marks, fixed now
1. The best trick beats the model in at most 25% of deals, and earns less than the model on average.
2. The careful clerk beats the model in 45 to 65% of deals.
3. The expert beats the model in at least 65%.
4. On the same deals, the careful clerk earns more than the best trick in at least 75%.
5. Ten years per contract separate the careful clerk from the best trick better than one year does.

If a mark is missed, the settings may be changed, but every setting tried is listed. The final settings are judged once more on deals never used before.

---
# Results

## Design 1: sealed offers against the model. Failed
Raw output: `evidence/game-balance-1.txt`. Tricks did not work (best 23.6%), but skill hardly did either: the careful clerk beat the model in 33.2% of deals and an expert with every record in 33.9%. The winner of a sealed auction keeps about a tenth of the premium, and ten customers are far too few for a tenth to show above luck. Marks 2, 3 and 4 missed.

## Design 2: the customer comes to you first
Changed rules, same pass marks. The player makes an offer and may raise it once. The customer takes the first offer that reaches the secret least. Otherwise they walk over to the model, which gets them if its price reaches the least. So a customer who underestimates the rain asks for too much, and one who overestimates it is a bargain. The skill is to tell them apart. Two more tricks were added to the simulation, and every trick may use both offers.

Skill now paid, but tricks won 44 to 50% of deals. One date a year also left too much to luck.

## Design 3: seventy days instead of ten
The event falls on some day of one week, so all seven days count in each of ten years. The best trick still won 27 to 57% of deals, by signing one or two obvious bargains and sending everybody else away.

## Design 4: a minimum of signed customers
Signing at least four or five stops that. Mark 4 now passed, but the best trick still won 28 to 37%.

## Design 5: two desks
The model works the same ten customers at its own desk and does not only get the leftovers. Sending somebody away no longer hurts the model, so tricks fell to 19 to 29%. Only the expert mark was still missed.

## Rounds 6 to 8: a better expert, and customers who are wrong more often
Two things changed. **The simulated expert became smarter**, because the first one followed fixed steps and could not weigh a small profit against the chance of a yes. That change alone moved the expert from 56.7% to 59.9% with the same rules. Then customers were made to misjudge the weather more, and their range was made wider so that it gives less away.

## Every setting that was run
Best trick, clerk, expert: share of deals in which they beat the model. Bold: mark missed. `greed` and `spread` are how far customers misjudge the rain, `wide` is the top of their range divided by the bottom, `chance` is the target chance of rain within a deal.

| Round | greed | spread | wide | chance | must sign | 1 best trick | 2 clerk | 3 expert | 4 clerk above trick |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.74 | 0.36 | 1.9 | - to - | - | 23.6% | **33.2%** | **33.9%** | **58.2%** |
| 2a | 1 | 0.5 | 1.9 | - to - | - | **50.4%** | **70.2%** | 72.1% | **64.0%** |
| 2b | 1.2 | 0.5 | 1.9 | - to - | - | **43.8%** | 63.2% | **64.2%** | **59.7%** |
| 3 | 1 | 0.3 | 1.9 | 0.03 to 0.45 | - | **37.3%** | 64.5% | 68.2% | **66.0%** |
| 3 | 1 | 0.5 | 1.9 | 0.05 to 0.38 | - | **57.1%** | **83.0%** | 85.7% | **74.4%** |
| 3 | 1.1 | 0.3 | 1.9 | 0.03 to 0.45 | - | **31.9%** | 56.6% | **61.4%** | **62.4%** |
| 3 | 1.1 | 0.4 | 1.9 | 0.05 to 0.38 | - | **41.6%** | **70.5%** | 74.1% | **64.5%** |
| 3 | 1.2 | 0.3 | 1.9 | 0.05 to 0.38 | - | **27.3%** | 51.2% | **57.8%** | **63.3%** |
| 3 | 1.2 | 0.4 | 1.9 | 0.03 to 0.45 | - | **33.9%** | 60.5% | 65.1% | **60.4%** |
| 4 | 0.9 | 0.4 | 1.9 | 0.03 to 0.45 | 5 | **37.4%** | 61.5% | 66.9% | 83.8% |
| 4 | 1 | 0.4 | 1.9 | 0.03 to 0.45 | 4 | **28.1%** | 56.3% | **60.8%** | 82.0% |
| 4 | 1 | 0.5 | 1.9 | 0.03 to 0.45 | 4 | **33.5%** | 62.6% | 66.3% | 83.3% |
| 4 | 1 | 0.5 | 1.9 | 0.03 to 0.45 | 5 | **28.6%** | 45.7% | **49.5%** | 88.5% |
| 4 | 1 | 0.6 | 1.9 | 0.03 to 0.45 | 5 | **33.7%** | 49.2% | **53.5%** | 88.1% |
| 5 | 0.9 | 0.5 | 1.9 | 0.03 to 0.45 | 5 | **29.4%** | 55.6% | **60.0%** | 78.6% |
| 5 | 0.95 | 0.5 | 1.9 | 0.03 to 0.45 | 5 | 23.4% | 49.9% | **54.1%** | 79.1% |
| 5 | 1 | 0.4 | 1.9 | 0.03 to 0.45 | 4 | 18.7% | **45.0%** | **48.9%** | 75.8% |
| 5 | 1 | 0.5 | 1.9 | 0.03 to 0.45 | 4 | 24.1% | 53.3% | **56.7%** | 79.7% |
| 6 | 1 | 0.5 | 2.4 | 0.03 to 0.45 | 4 | 19.3% | 47.7% | **56.4%** | 80.2% |
| 6 | 1 | 0.5 | 1.9 | 0.03 to 0.45 | 4 | 24.1% | 53.3% | **59.9%** | 79.7% |
| 6 | 1 | 0.6 | 1.9 | 0.02 to 0.5 | 4 | 24.2% | 56.5% | **62.7%** | 80.4% |
| 6 | 1.05 | 0.6 | 1.9 | 0.03 to 0.45 | 4 | **25.5%** | 54.7% | **61.0%** | 77.2% |
| 7 | 0.95 | 0.7 | 2.3 | 0.02 to 0.5 | 4 | **28.5%** | 62.5% | 69.3% | 83.0% |
| 7 | 0.95 | 0.7 | 1.9 | 0.02 to 0.5 | 5 | **27.7%** | 54.6% | **60.6%** | 81.5% |
| 7 | 1 | 0.7 | 2.3 | 0.02 to 0.5 | 4 | 24.6% | 57.5% | **64.0%** | 79.3% |
| 7 | 1 | 0.7 | 1.9 | 0.02 to 0.5 | 4 | **29.1%** | 60.7% | 66.2% | 78.8% |
| 8 | 0.95 | 0.7 | 2.8 | 0.02 to 0.5 | 4 | 24.3% | 59.2% | 67.6% | 79.2% |
| 8 | 1 | 0.75 | 2.6 | 0.02 to 0.5 | 4 | 24.2% | 57.6% | 65.5% | 76.8% |
| 8 | 1 | 0.8 | 3 | 0.02 to 0.5 | 4 | 24.5% | 58.2% | 65.7% | 81.8% |
| 8 | 1 | 0.8 | 2.6 | 0.02 to 0.5 | 5 | 19.5% | 47.9% | **55.0%** | 84.8% |
| final | 0.95 | 0.7 | 2.8 | 0.02 to 0.5 | 4 | 24.6% | 58.2% | 66.9% | 78.5% |

## Final result: all five marks pass
Rounds 1 to 8 were judged on the same 4,000 deals, so choosing among them flatters the winner. The chosen setting was therefore judged once on 4,000 deals never used before (`evidence/game-balance-final.txt`, 28 December 2026, Apple M4, simulated players):

| Mark | Result |
|---|---|
| 1 Best of seven tricks beats the model in at most 25% and earns less | 24.6%, earns $1,038 against the model's $9,948 |
| 2 Careful clerk, 45 to 65% | 58.2% |
| 3 Expert, at least 65% | 66.9% |
| 4 Clerk earns more than the best trick on the same deals, at least 75% | 78.5% |
| 5 Seventy days separate them better than one year | 78.5% against 69.3% |

**What this does not prove**
- Marks 1 and 3 pass narrowly. The sampling error is about 0.7 points, so read them as "about a quarter" and "about two thirds".
- Only these seven tricks were tried. Somebody may find a better one.
- The players are programs. No person's games have been measured, and fun cannot be simulated.
- A single shift is still partly luck: an expert loses one in three.
- The three calls to the weather office matter little: 58.2% with them, 56.9% without.

## The finished rules
1. A customer pays a fixed premium in each of ten years. The player says what a rainy day pays.
2. The customer has a secret minimum and tells the range it lies in. The player may raise once.
3. The event is on some day of one week. All 70 days of 2015 to 2024 count equally.
4. The model makes one offer to each of the same ten customers, with the live price formula. It was trained through 2014.
5. To win: more profit than the model, more than zero, at least four signed.

## Size of the pool
120 invented events at 693 stations. An event only happens in its season and, for some, only in its states. That leaves 32.8 million possible contracts (event, station, week, rain amount), before premium and range are drawn. A deal never repeats an event or a state. There are 1,000,000 numbered shifts.
