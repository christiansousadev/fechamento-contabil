from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import main
from app.regras import conferir


def test_ciclo_com_historico(monkeypatch, tmp_path):
    monkeypatch.setattr(
        main, "engine", create_engine("sqlite:///" + str(tmp_path / "fechamento.db"))
    )
    with TestClient(main.app) as c:

        def acao(tipo, ator="preparador-demo", rev=None):
            return c.post(
                "/interno/etapa",
                json={
                    "acao": tipo,
                    "competencia": "2025-04",
                    "ator": ator,
                    "revisao": rev,
                },
            )

        assert acao("importar").json()["resultado"]["diferenca"] == 2000
        assert acao("importar").json()["revisao"] == 1
        assert acao("aprovar", "revisor-demo", 1).status_code == 409
        assert acao("ajustar").json()["resultado"]["diferenca"] == 0
        assert acao("ajustar").json()["revisao"] == 2
        assert acao("aprovar", rev=2).status_code == 409
        assert acao("aprovar", "revisor-demo", 1).status_code == 409
        assert acao("aprovar", "revisor-demo", 2).json()["estado"] == "fechada"
        assert acao("ajustar").status_code == 409
        estado = c.get("/competencias/2025-04").json()
        assert len(estado["evidencias"]) == 3
        assert len([e for e in estado["historico"] if e["evento"] == "aprovacao"]) == 1


def test_pendencias_compensadas():
    linha = {"conta": "A", "referencia": "REF", "centavos": 100}
    res = conferir([linha], [{**linha, "referencia": "OUTRA"}])
    assert res["diferenca"] == 0
    assert len(res["pendencias"]) == 2
