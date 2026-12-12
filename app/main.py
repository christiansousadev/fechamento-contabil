import csv
import hashlib
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Column, Integer, String, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Session

from .regras import conferir


class Base(DeclarativeBase):
    pass


class Competencia(Base):
    __tablename__ = "competencias"
    mes = Column(String, primary_key=True)
    estado = Column(String, nullable=False)
    revisao = Column(Integer, nullable=False)
    preparador = Column(String, nullable=False)
    evidencias = Column(JSON, nullable=False)
    resultado = Column(JSON, nullable=False)


class Evento(Base):
    __tablename__ = "historico"
    id = Column(Integer, primary_key=True)
    mes = Column(String, index=True, nullable=False)
    dados = Column(JSON, nullable=False)


engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./fechamento.db"))
AMOSTRAS = Path(__file__).resolve().parents[1] / "dados/exemplo"


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Fechamento contábil", lifespan=lifespan)


class Acao(BaseModel):
    competencia: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    acao: Literal["importar", "ajustar", "aprovar"]
    ator: Literal["preparador-demo", "revisor-demo"]
    revisao: int | None = Field(default=None, ge=1)


def arquivo(mes, nome):
    caminho = AMOSTRAS / mes / (nome + ".csv")
    if not caminho.is_file():
        raise HTTPException(404, "Sem massa de teste para essa competência")
    linhas = []
    with caminho.open(encoding="utf-8", newline="") as dados:
        for linha in csv.DictReader(dados):
            linhas.append({**linha, "centavos": int(linha["centavos"])})
    return {
        "arquivo": caminho.name,
        "sha256": hashlib.sha256(caminho.read_bytes()).hexdigest(),
        "linhas": linhas,
    }


def estado(reg):
    return {
        "competencia": reg.mes,
        "estado": reg.estado,
        "revisao": reg.revisao,
        "resultado": reg.resultado,
        "evidencias": reg.evidencias,
    }


def anotar(s, reg, pedido, evento, motivo=""):
    s.add(
        Evento(
            mes=reg.mes,
            dados={
                "evento": evento,
                "motivo": motivo,
                "ator": pedido.ator,
                "revisao": reg.revisao,
                "revisao_solicitada": pedido.revisao,
                "quando": datetime.now(timezone.utc).isoformat(),
                "estado": reg.estado,
                "diferenca": reg.resultado.get("diferenca"),
                "arquivos": [x["sha256"] for x in reg.evidencias],
            },
        )
    )


@app.post("/interno/etapa")
def aplicar(pedido: Acao):
    recusa = None
    with Session(engine) as s, s.begin():
        if s.bind.dialect.name == "postgresql":
            s.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:mes))"),
                {"mes": pedido.competencia},
            )
        reg = s.get(Competencia, pedido.competencia)
        if pedido.acao == "importar" and reg is None:
            if pedido.ator != "preparador-demo":
                raise HTTPException(403, "Importação exige perfil de preparador")
            banco, razao = (
                arquivo(pedido.competencia, n) for n in ("extrato", "razao")
            )
            resultado = conferir(banco["linhas"], razao["linhas"])
            reg = Competencia(
                mes=pedido.competencia,
                revisao=1,
                estado="em_pendencia"
                if resultado["pendencias"]
                else "aguardando_aprovacao",
                preparador=pedido.ator,
                evidencias=[banco, razao],
                resultado=resultado,
            )
            s.add(reg)
            anotar(s, reg, pedido, "importacao_e_conciliacao")
        elif reg is None:
            raise HTTPException(409, "Importe a competência primeiro")
        elif pedido.acao == "importar":
            atuais = [
                arquivo(pedido.competencia, n)["sha256"] for n in ("extrato", "razao")
            ]
            if atuais != [x["sha256"] for x in reg.evidencias[:2]]:
                raise HTTPException(409, "A carga inicial já possui outra versão")
        elif reg.estado == "fechada":
            recusa = "Competência encerrada"
        elif pedido.acao == "ajustar":
            ajuste = arquivo(pedido.competencia, "ajuste")
            if pedido.ator != reg.preparador:
                recusa = "Ajuste exige o preparador"
            elif ajuste["sha256"] not in [e["sha256"] for e in reg.evidencias]:
                reg.evidencias = [*reg.evidencias, ajuste]
                linhas = [linha for e in reg.evidencias[1:] for linha in e["linhas"]]
                reg.resultado = conferir(reg.evidencias[0]["linhas"], linhas)
                reg.revisao += 1
                reg.estado = (
                    "em_pendencia"
                    if reg.resultado["pendencias"]
                    else "aguardando_aprovacao"
                )
                anotar(s, reg, pedido, "ajuste_e_conciliacao")
        elif pedido.ator == reg.preparador:
            recusa = "Revisor deve ser diferente do preparador"
        elif pedido.revisao != reg.revisao:
            recusa = "Revisão desatualizada"
        elif reg.resultado["pendencias"]:
            recusa = "Existem pendências por referência"
        else:
            reg.estado = "fechada"
            anotar(s, reg, pedido, "aprovacao")
        if recusa:
            anotar(s, reg, pedido, "recusa", recusa)
        resposta = estado(reg)
    if recusa:
        raise HTTPException(409, recusa)
    return resposta


@app.get("/competencias/{mes}")
def consultar(mes: str):
    with Session(engine) as s:
        reg = s.get(Competencia, mes)
        if reg is None:
            raise HTTPException(404, "Competência desconhecida")
        eventos = s.scalars(select(Evento).where(Evento.mes == mes).order_by(Evento.id))
        return {**estado(reg), "historico": [e.dados for e in eventos]}


@app.get("/workflow")
def pronto():
    try:
        with urlopen("http://n8n:5678/healthz/readiness", timeout=3):
            return {"pronto": True}
    except URLError as exc:
        raise HTTPException(503, "n8n iniciando") from exc


@app.post("/executar")
def executar(pedido: Acao):
    req = Request(
        "http://n8n:5678/webhook/fechamento-demo",
        data=pedido.model_dump_json().encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=15) as resp:
            return json.load(resp)
    except URLError as exc:
        raise HTTPException(
            502, "O workflow retornou falha. Consulte o histórico da competência."
        ) from exc
