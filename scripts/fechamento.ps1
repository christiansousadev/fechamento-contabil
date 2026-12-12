param([Parameter(Mandatory)][string]$Competencia, [Parameter(Mandatory)][ValidateSet('Importar','DemonstrarBloqueio','AplicarAjuste','AprovarComoRevisor','Historico')]$Acao)
$ErrorActionPreference='Stop'
$base = 'http://127.0.0.1:8014'
if ($Acao -eq 'Historico') { Invoke-RestMethod "$base/competencias/$Competencia" | ConvertTo-Json -Depth 10; return }
$operacoes = @{ Importar='importar'; DemonstrarBloqueio='aprovar'; AplicarAjuste='ajustar'; AprovarComoRevisor='aprovar' }
$pedido = @{ competencia=$Competencia; acao=$operacoes[$Acao]; ator='preparador-demo' }
if ($pedido.acao -eq 'aprovar') { $pedido.ator='revisor-demo'; $pedido.revisao=(Invoke-RestMethod "$base/competencias/$Competencia").revisao }
try { $resposta=Invoke-RestMethod "$base/executar" -Method Post -ContentType application/json -Body ($pedido | ConvertTo-Json) }
catch { if ($Acao -ne 'DemonstrarBloqueio') { throw } }
$estado = Invoke-RestMethod "$base/competencias/$Competencia"
if ($Acao -eq 'DemonstrarBloqueio' -and ($estado.estado -ne 'em_pendencia' -or $estado.historico[-1].evento -ne 'recusa')) { throw 'O bloqueio esperado não foi demonstrado.' }
$estado | Select-Object competencia,estado,revisao,resultado
