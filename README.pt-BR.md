# Fechamento contábil mensal

[![Read in English](docs/readme-en.svg)](README.md)

Acompanhe o fechamento fictício de abril de 2025 desde a conciliação inicial até a aprovação do revisor. O razão e o extrato bancário divergem em R$ 20,00. A aprovação antecipada falha, o preparador registra o ajuste e o revisor aprova a nova revisão.

![Fechamento de abril com a divergência inicial de R$ 20, a aprovação recusada e a segunda revisão aprovada](docs/report-pt.png)

*Resumo da competência de exemplo. A decisão recusada permanece no histórico depois de corrigida a divergência.*

## Executar o fluxo

Use o PowerShell na raiz do repositório com Docker Compose e a porta `8014` disponível. A primeira inicialização constrói os serviços e ativa o [fluxo do n8n](workflows/fechamento-mensal.json). Execute um comando por vez para examinar a competência antes de parar os serviços.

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

Abra o [registro da competência](http://127.0.0.1:8014/competencias/2025-04) e a [documentação FastAPI](http://127.0.0.1:8014/docs) enquanto os serviços estiverem ativos.

### Se a primeira importação falhar

Na primeira inicialização, o serviço pode indicar `pronto: true` em [GET /workflow](http://127.0.0.1:8014/workflow) enquanto o n8n termina de ativar o webhook. O roteiro inclui uma pausa de 12 segundos após a inicialização. Esse intervalo foi suficiente no teste local e pode variar conforme a máquina.

Se o script de inicialização exceder o tempo de espera ou a primeira importação retornar HTTP 502, execute `docker compose logs --tail 30 n8n api`. Aguarde o n8n terminar de carregar o fluxo publicado. Consulte a competência antes de repetir a operação. Se a API retornar HTTP 404 para a competência, repita **Importar**. Caso ela já exista, use **Historico** para identificar a última etapa concluída. A recusa posterior em **DemonstrarBloqueio** é esperada e deve aparecer no histórico como `recusa`.

## Acompanhar as decisões

| Ação | Evidência esperada |
|---|---|
| `Importar` | Razão de R$ 1.500,00 e extrato de R$ 1.480,00. A diferença está na referência `PAG-3`. |
| `DemonstrarBloqueio` | A revisão 1 permanece `em_pendencia`. O último evento do histórico é `recusa`. |
| `AplicarAjuste` | A1 lança −R$ 20,00. Ambos os lados somam R$ 1.480,00 e a revisão 2 aguarda aprovação. |
| `AprovarComoRevisor` | O revisor aprova a revisão 2. A competência fica `fechada`. |
| `Historico` | Consulte as linhas de origem, os hashes dos arquivos, os responsáveis, as revisões solicitadas e as decisões registradas. |

```mermaid
flowchart LR
  A[Importação] --> B[Conciliação por referência]
  B -->|Diferença| C[Pendência]
  C -->|Ajuste| B
  B -->|Sem divergências| D[Revisão]
  D -->|Revisão corrente aprovada| E[Fechada]
```

## Por que uma diferença total zero é insuficiente

As [regras de conciliação](app/regras.py) agrupam valores por conta, referência e sentido em centavos inteiros. Diferenças opostas em referências distintas impedem o aceite. A [API FastAPI](app/main.py) grava as transições no PostgreSQL, inclusive recusas, e serializa as mudanças na mesma competência. Repetir uma importação ou um ajuste idêntico preserva a revisão.

Os [testes](tests/test_fechamento.py) usam SQLite temporário para exercitar a API interna, revisões desatualizadas, autoaprovação, repetição de ações e diferenças compensadas. O roteiro PowerShell também usa n8n e PostgreSQL. Compare os [CSVs de entrada](dados/exemplo/2025-04) com os [estados esperados](dados/esperados/estados.json).

As identidades são simuladas pelos dados do comando. Use somente dados de teste. Para repetir o fechamento após a aprovação, pare os serviços anteriores e defina `$env:COMPOSE_PROJECT_NAME = 'close-demo-02'` antes de iniciar outro ambiente com volumes próprios.

---

[**Desenvolvedor Christian Sousa**](https://christiansousa.dev)
