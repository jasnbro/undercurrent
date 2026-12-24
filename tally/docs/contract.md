# Plan contract, v1

The models in `budget/contract/` define the plan file, what the engine
returns, and what gets approved and recorded. The import, API, screens and
engine all use them. Product rules live in Notion:
[Tally](https://app.notion.com/p/412f09a477208142ad86d8f11e93f7e0),
[Budget engine](https://app.notion.com/p/3faf09a47720814191d1e9ffe8118d79).

## Decided by the owner, December 24, 2026

| Decision | Why |
|---|---|
| **Money is whole cents.** Floats are rejected, even `12.0` | JSON has no decimal type. Cents mean the same thing in the file, API and database |
| **Income is what every month is sure to have**, not a yearly average | $2,000 biweekly averages $4,333 a month, but ten months of the year bring $4,000 |
| **Plan items have permanent readable IDs** (`car-insurance`). Budgets, revisions and proposals get UUIDs | People and AI tools edit these files. An ID never changes, even when the name does |
| **Paying off debt is a kind of goal** (`"kind": "pay_off"`), for additional payments only. The required payment is a bill, so it's a commitment | Extra paychecks can pay down debt, and the minimum is never counted twice |
| **Estimated income counts as reliable only if it's the primary income** | A guess at side income shouldn't raise spending room |
| **Every file has `schema_version`, and unknown fields are errors** | `"ammount"` should fail, not drop a bill |

### Reliable and extra income

| Paid | Paydays counted per month |
|---|---|
| Weekly | 4 |
| Biweekly | 2 |
| Semimonthly | 2 |
| Monthly | 1 |
| Quarterly, annual, one-time, irregular | 0 |

Any payday beyond that is **extra income**, and so is estimated pay from
anything but the primary income. It never raises spending room.
`policies.extra_income` says where it goes:

| Option | What happens |
|---|---|
| `ask` (default) | It's held, and the user picks one of the options below |
| `bonus` | Free to spend that month |
| `top_goal` | Goes to the highest-priority unfinished goal, debt included |
| `fund` | Goes to one named goal or reserve |

**Expenses round the other way.** A weekly bill counts as 52 ÷ 12 a month,
rounded up, because five-week months do happen. Income is counted low and
costs are counted in full.

Monthly totals aren't enough by themselves, so the engine also walks real
paydays and due dates to find bills that land before the money does.

## From the budget lifecycle section, December 24, 2026

- **Every balance has its own `observed_on` date** and an optional `source`. A
  three-week-old savings balance can't pass as today's. How old is too old is
  still open (#88).
- **A known future change stays on the same item.** Income and commitments can
  list `amount_changes`, so rent going up in March keeps the ID `rent`. A new
  pay schedule is a new item.
- **Putting money into a goal is recorded by updating its balance.** A planned
  contribution never counts as one that happened.

## Chosen while building

- **Interest isn't modeled in v1**, so payoff dates will look slightly early.
- **One income must be marked `primary`** whenever a plan has any income, so the
  rule above never depends on a guess.
- **`in_cash_balance` stops double counting.** It says a goal's money is in the
  same accounts as `cash.balance`, so the engine subtracts it. It defaults to
  true, the cautious answer.
- **Unknown is `null`, never 0.** One unknown bill makes spending room `null`,
  with a reason naming the bill.
- **A change is a whole proposed plan.** Editing one field and importing a file
  go through the same `simulate`. Approving saves exactly the plan previewed.
- **Reasons are codes with numbers, not sentences.** Clients write the words
  and may only use those numbers.
- **Dates are calendar dates; timestamps carry a time zone.** Calculations start
  from the plan's `as_of`, never from today, so results repeat exactly.

## Changing the contract

- Adding an optional field, or a reason code, keeps version 1. Old files still
  load. Run `uv run python -m budget.export_schemas` and commit the result.
- Renaming, removing or requiring a field makes version 2, with a converter for
  saved version 1 plans. Approved revisions are never rewritten.

## Left out on purpose

- **Import diff** (added, changed, omitted items): #72.
- Household members, several budgets (#89), MCP, bank sync.

## Limits of the JSON Schema

`schemas/v1/` can't express rules that compare fields, such as unique IDs or
"unknown means null". It also accepts `12.0` as a whole number. It helps people
and tools write a file; `load_plan` has the final say.
