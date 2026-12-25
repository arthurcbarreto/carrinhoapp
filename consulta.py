from datetime import date
from classes import Pessoa, Dia, Horario, Local, Privilegio
from regras import (
    horario_pref, local_pref, dia_pref, sexo_compativel,
    privilegio_compativel, parceiro_obrigatorio, horario_block, idade_compativel
)
from gerador import dia_enum


def _datas_trabalhadas_por_pessoa(escala: list[dict], excluir_data: date, excluir_horario: Horario, excluir_local: Local) -> dict[int, list[date]]:
    # monta um mapa: id da pessoa -> lista de TODAS as datas em que ela foi escalada,
    # excluindo o próprio slot que estamos consultando (pra não comparar a pessoa com ela mesma)
    datas_por_pessoa: dict[int, list[date]] = {}
    for item in escala:
        eh_o_proprio_slot = (item["data"] == excluir_data and item["horario"] == excluir_horario
                              and item["local"] == excluir_local)
        if eh_o_proprio_slot:
            continue
        for chave in ("p1", "p2"):
            pessoa = item.get(chave)
            if pessoa is not None:
                datas_por_pessoa.setdefault(pessoa.id, []).append(item["data"])
    return datas_por_pessoa


def _intervalo_individual_ok_bidirecional(pessoa_id: int, data_alvo: date, datas_por_pessoa: dict[int, list[date]], minimo_dias: int) -> bool:
    # verifica TODAS as datas em que a pessoa já trabalha (antes OU depois da data alvo)
    for outra_data in datas_por_pessoa.get(pessoa_id, []):
        diferenca = abs((data_alvo - outra_data).days)
        if diferenca == 0:
            return False  # já trabalha nesse mesmo dia, em outro horário — não pode dobrar
        if diferenca < minimo_dias:
            return False
    return True


def _dupla_recente_bidirecional(p1_id: int, p2_id: int, data_alvo: date, escala: list[dict],
                                 excluir_data: date, excluir_horario: Horario, excluir_local: Local,
                                 minimo_dias: int) -> bool:
    # verifica se essa DUPLA específica já trabalhou junta em qualquer outra data, muito próxima da data alvo
    for item in escala:
        eh_o_proprio_slot = (item["data"] == excluir_data and item["horario"] == excluir_horario
                              and item["local"] == excluir_local)
        if eh_o_proprio_slot:
            continue
        ids_do_slot = {p.id for p in (item.get("p1"), item.get("p2")) if p is not None}
        if {p1_id, p2_id} == ids_do_slot:
            diferenca = abs((data_alvo - item["data"]).days)
            if diferenca < minimo_dias:
                return True
    return False


def candidatos_para_slot(
    escala: list[dict],
    pessoas: list[Pessoa],
    data_alvo: date,
    horario_alvo: Horario,
    local_alvo: Local,
    parceiro_fixo_id: int | None = None,
    minimo_dias_individual: int = 2,
    minimo_dias_dupla: int = 4,
    ids_indisponiveis: set[int] | None = None,
) -> dict:
    """
    Retorna um dicionário com:
    - 'quem_esta_hoje': tupla (pessoa1, pessoa2) já designadas nesse slot na escala atual (ou None, None)
    - 'candidatos': pessoas que PODERIAM ocupar essa vaga, respeitando todas as regras
    - 'candidatos_ultimo_caso': NOVO — pessoas que só servem pela exceção de último caso
      (dois publicadores do mesmo sexo). Só é preenchida quando há parceiro fixo informado.
    """
    dia_alvo = dia_enum(data_alvo)

    if horario_block(dia_alvo, horario_alvo):
        return {"erro": f"{dia_alvo.value} às {horario_alvo.value} é um horário bloqueado — não há designação possível aqui."}

    quem_esta_hoje = (None, None)
    for item in escala:
        if item["data"] == data_alvo and item["horario"] == horario_alvo and item["local"] == local_alvo:
            quem_esta_hoje = (item.get("p1"), item.get("p2"))
            break

    ids_ja_designados = {p.id for p in quem_esta_hoje if p is not None}
    ids_indisponiveis = ids_indisponiveis or set()
    datas_por_pessoa = _datas_trabalhadas_por_pessoa(escala, data_alvo, horario_alvo, local_alvo)
    parceiro_fixo = next((p for p in pessoas if p.id == parceiro_fixo_id), None) if parceiro_fixo_id else None

    candidatos = []
    candidatos_ultimo_caso = []  # NOVO: quem só serve se abrir a exceção de último caso
    excluidos = []
    for pessoa in pessoas:
        if pessoa.id in ids_ja_designados:
            continue
        if pessoa.id in ids_indisponiveis:
            continue
        if not horario_pref(pessoa, horario_alvo):
            excluidos.append({"pessoa": pessoa, "motivo": "não aceita esse horário"})
            continue
        if not local_pref(pessoa, local_alvo):
            excluidos.append({"pessoa": pessoa, "motivo": "não aceita esse local"})
            continue
        if not dia_pref(pessoa, dia_alvo):
            excluidos.append({"pessoa": pessoa, "motivo": "não aceita esse dia da semana"})
            continue
        if not _intervalo_individual_ok_bidirecional(pessoa.id, data_alvo, datas_por_pessoa, minimo_dias_individual):
            continue

        ultimo_caso = False  # NOVO: vira True se a pessoa só passa pela exceção de último caso
        if parceiro_fixo is not None:
            if pessoa.id == parceiro_fixo.id:
                continue
            if not sexo_compativel(pessoa, parceiro_fixo):
                continue
            # NOVO: falhar no privilégio (dois publicadores) NÃO elimina mais; marca como "último caso".
            # o gerador só relaxa essa regra, então sexo, idade, obrigatório e intervalos continuam valendo
            if not privilegio_compativel(pessoa, parceiro_fixo):
                ultimo_caso = True
            if not idade_compativel(pessoa, parceiro_fixo):
                continue
            if not parceiro_obrigatorio(pessoa, parceiro_fixo):
                continue
            if _dupla_recente_bidirecional(pessoa.id, parceiro_fixo.id, data_alvo, escala,
                                            data_alvo, horario_alvo, local_alvo, minimo_dias_dupla):
                continue
        else:
            if pessoa.parceiroId is not None:
                continue

        if ultimo_caso:
            candidatos_ultimo_caso.append(pessoa)
        else:
            candidatos.append(pessoa)

    return {"quem_esta_hoje": quem_esta_hoje, "candidatos": candidatos,
            "candidatos_ultimo_caso": candidatos_ultimo_caso}