# Month-end accounting close

[![Ler em português (PT-BR)](docs/readme-pt-br.svg)](README.pt-BR.md)

Follow a fictional April 2025 close from the first reconciliation to the reviewer's approval. The general ledger and bank statement disagree by BRL 20.00. An early approval fails, the preparer records an adjustment and the reviewer signs off on the new revision.

![April close showing the original BRL 20 difference, a rejected approval and the approved second revision](docs/report-en.png)

*Summary of the sample period. The rejected decision stays in the history after the discrepancy is resolved.*

## Run the workflow

Use PowerShell from the repository root with Docker Compose and port `8014` available. The first run builds the services and activates the [n8n workflow](workflows/fechamento-mensal.json). Run one command at a time to examine the period before stopping the services.

```powershell
.\scripts\iniciar.ps1
Start-Sleep -Seconds 12
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao Importar
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao DemonstrarBloqueio
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao AplicarAjuste
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao AprovarComoRevisor
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao Historico
docker compose exec -T api python -m pytest -q
docker compose stop
```

Open the [period record](http://127.0.0.1:8014/competencias/2025-04) and [FastAPI documentation](http://127.0.0.1:8014/docs) while the stack is running.

### If the first import fails

On a cold start, the service can report `pronto: true` at [GET /workflow](http://127.0.0.1:8014/workflow) while n8n finishes activating the webhook. The walkthrough includes a 12-second pause after startup because that delay was sufficient in a local test. Startup time varies by machine.

If the startup script times out or the first import returns HTTP 502, run `docker compose logs --tail 30 n8n api`. Wait for n8n to finish loading the published workflow. Check the period record before retrying. If the API returns HTTP 404 for the period, repeat **Importar**. If the period already exists, use **Historico** to find the last completed action. The later refusal during **DemonstrarBloqueio** is expected and should appear as `recusa`.

## Trace the decisions

| Action | Expected evidence |
|---|---|
| `Importar` | Ledger BRL 1,500.00, statement BRL 1,480.00. The discrepancy is on reference `PAG-3`. |
| `DemonstrarBloqueio` | Revision 1 remains `em_pendencia`. The latest history event is `recusa`. |
| `AplicarAjuste` | Entry A1 subtracts BRL 20.00. Both sides now equal BRL 1,480.00 and revision 2 awaits approval. |
| `AprovarComoRevisor` | The reviewer approves revision 2. The period becomes `fechada`. |
| `Historico` | Inspect the source rows, file hashes, actors, requested revisions and recorded decisions. |

```mermaid
flowchart LR
  A[Import] --> B[Match by reference]
  B -->|Discrepancy| C[Pending]
  C -->|Adjustment| B
  B -->|All clear| D[Review]
  D -->|Current revision approved| E[Closed]
```

## Why a zero difference is insufficient

The [matching rules](app/regras.py) reconcile by account, reference and sign in integer cents. Opposite discrepancies on different references still block approval. [FastAPI](app/main.py) persists each transition in PostgreSQL, including rejected decisions, and serializes changes to the same period. Repeating an identical import or adjustment does not create a new revision.

The [tests](tests/test_fechamento.py) use temporary SQLite storage to exercise the internal API, stale approvals, self-approval, repeated actions and offsetting differences. The PowerShell walkthrough also uses n8n and PostgreSQL. Compare the [input CSVs](dados/exemplo/2025-04) with the [expected states](dados/esperados/estados.json).

Identities are simulated by the command payload. Use only test data. To repeat the close after approval, stop the original stack and set `$env:COMPOSE_PROJECT_NAME = 'close-demo-02'` before starting a new run with separate volumes.

---

[**Developer Christian Sousa**](https://christiansousa.dev)
