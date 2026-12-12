# Fechamento contábil mensal

Reproduza a competência fictícia de abril de 2025 com um preparador e um revisor. O workflow local recebe uma ação via webhook, chama a API de conciliação e encerra a execução. O PostgreSQL conserva o andamento entre execuções e reinícios do n8n.

```mermaid
flowchart LR
  carga[Importação] --> conciliar[Conciliação por referência]
  conciliar -->|Diferença| pendencia[Pendência]
  pendencia -->|Ajuste documentado| conciliar
  conciliar -->|Sem divergências| revisar[Revisão humana]
  revisar -->|Aprovação da versão corrente| fechar[Fechada]
```

## Executar e conferir

Use Docker Compose e PowerShell a partir da raiz, em um ambiente novo. A API usa a porta 8014. A primeira inicialização baixa as dependências e habilita o workflow.

```powershell
.\scripts\iniciar.ps1
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao Importar
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao DemonstrarBloqueio
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao AplicarAjuste
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao AprovarComoRevisor
.\scripts\fechamento.ps1 -Competencia 2025-04 -Acao Historico
docker compose exec -T api python -m pytest -q
docker compose stop
```

| Etapa | Evidência esperada |
|---|---|
| Importação | Razão R$ 1.500,00, extrato R$ 1.480,00. PAG-3 difere em R$ 20,00. |
| Revisão prematura | O estado continua em pendência e a recusa é guardada no histórico. |
| Ajuste | A1 lança −R$ 20,00. Revisão 2 aguarda aprovação, ambas as bases totalizam R$ 1.480,00. |
| Aprovação | O revisor fictício aprova a revisão 2. A competência fica fechada. |

Consulte os hashes, lançamentos e decisões em http://127.0.0.1:8014/competencias/2025-04 e o contrato da API em http://127.0.0.1:8014/docs. O [workflow](workflows/fechamento-mensal.json) aciona o mesmo serviço exercitado pelos testes.

## Regras da demonstração

A separação de funções aqui usa identidades simuladas informadas no comando. A importação repetida é idempotente. O ajuste gera nova revisão e a aprovação exige revisão atual, ausência de diferenças por referência e revisor distinto. A aplicação serializa as transições no PostgreSQL e registra as recusas. Valores são centavos inteiros. Para repetir a sequência após encerrar uma competência, use outro projeto Compose com volume independente e pare os serviços anteriores para liberar a porta. As [entradas](dados/exemplo/2025-04) e os [resultados esperados](dados/esperados/estados.json) são sintéticos.
