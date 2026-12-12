from collections import defaultdict


def conferir(extrato, razao):
    def agrupar(linhas):
        saldos = defaultdict(int)
        for linha in linhas:
            valor = linha["centavos"]
            saldos[(linha["conta"], linha["referencia"], valor >= 0)] += valor
        return saldos

    banco, contabil = agrupar(extrato), agrupar(razao)
    pendencias = []
    for chave in sorted(banco.keys() | contabil.keys()):
        diferenca = contabil[chave] - banco[chave]
        if diferenca:
            pendencias.append(
                {
                    "conta": chave[0],
                    "referencia": chave[1],
                    "sentido": "credito" if chave[2] else "debito",
                    "diferenca": diferenca,
                }
            )
    return {
        "extrato": sum(banco.values()),
        "razao": sum(contabil.values()),
        "diferenca": sum(contabil.values()) - sum(banco.values()),
        "pendencias": pendencias,
    }
