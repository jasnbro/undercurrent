# Money Moves

A living money plan that removes repeated financial decisions. **Not an app
yet:** this folder has the plan contract and a stub engine (#35).

| | |
|---|---|
| Product scope | [Notion: MVP & Build Plan](https://app.notion.com/p/412f09a477208142ad86d8f11e93f7e0) |
| Plan format and why | [docs/contract.md](docs/contract.md) |
| Sample plan | [fixtures/fits.json](fixtures/fits.json) |
| JSON Schema | [schemas/v1/plan.schema.json](schemas/v1/plan.schema.json) |

- `budget/contract/`: the models everything shares
- `budget/loader.py`: reads and checks a plan file
- `budget/engine.py`: the engine's interface and a **stub with fake numbers**,
  until #20 replaces it

```
cd money_moves
uv sync
uv run pytest
uv run python -m budget.export_schemas   # after changing a model
```

**This repo is public. Never commit a real budget.**
