from classes import Pessoa, Sexo, Privilegio, Horario, Local, Dia, Idoso
from db import conectar

def buscar_todas_pessoas() -> list[Pessoa]:
    # abre conexão, executa SELECT, converte cada linha em um objeto Pessoa, fecha conexão
    conexao = conectar()
    cursor = conexao.cursor()  # MUDOU: sem dictionary=True (o row_factory do db.py faz isso)
    cursor.execute("SELECT * FROM irmaos ORDER BY id")  # MUDOU: ORDER BY id mantém a lista sempre na mesma ordem
    linhas = cursor.fetchall()
    
    cursor.execute("SELECT pessoa_id, horario FROM pessoa_horario")
    horarios_por_pessoa: dict[int, set[Horario]] = {}
    for linha in cursor.fetchall():
        horarios_por_pessoa.setdefault(linha["pessoa_id"], set()).add(Horario(linha["horario"]))

    cursor.execute("SELECT pessoa_id, local FROM pessoa_local")
    locais_por_pessoa: dict[int, set[Local]] = {}
    for linha in cursor.fetchall():
        locais_por_pessoa.setdefault(linha["pessoa_id"], set()).add(Local(linha["local"]))

    cursor.execute("SELECT pessoa_id, dia FROM pessoa_dia")
    dias_por_pessoa: dict[int, set[Dia]] = {}
    for linha in cursor.fetchall():
        dias_por_pessoa.setdefault(linha["pessoa_id"], set()).add(Dia(linha["dia"]))

    # NOVO: lê os parceiros opcionais de cada pessoa (a tabela guarda os dois sentidos do vínculo)
    cursor.execute("SELECT pessoa_id, parceiro_id FROM pessoa_parceiro_opcional")
    opcionais_por_pessoa: dict[int, set[int]] = {}
    for linha in cursor.fetchall():
        opcionais_por_pessoa.setdefault(linha["pessoa_id"], set()).add(linha["parceiro_id"])
    
    cursor.close()

    pessoas = []
    for linha in linhas:
        id_pessoa = linha["id"]
        pessoas.append(Pessoa(
            id=id_pessoa,
            nome=linha["nome"],
            sexo=Sexo(linha["sexo"]),
            privilegio=Privilegio(linha["privilegio"]),
            idoso=Idoso(linha["idoso"]),
            horarios=horarios_por_pessoa.get(id_pessoa),
            locais=locais_por_pessoa.get(id_pessoa),
            dias=dias_por_pessoa.get(id_pessoa),
            parceiroId=linha["parceiroPref"],
            parceirosOpcionais=opcionais_por_pessoa.get(id_pessoa),  # NOVO: None se a pessoa não tiver nenhum
        ))
    return pessoas

def _inserir_preferencias(cursor, pessoa_id: int, pessoa: Pessoa):
    # MUDOU: nos comandos SQL deste arquivo, o marcador %s virou ?
    if pessoa.horarios is not None:
        valores = [(pessoa_id, h.value) for h in pessoa.horarios]
        cursor.executemany("INSERT INTO pessoa_horario (pessoa_id, horario) VALUES (?, ?)", valores)

    if pessoa.locais is not None:
        valores = [(pessoa_id, l.value) for l in pessoa.locais]
        cursor.executemany("INSERT INTO pessoa_local (pessoa_id, local) VALUES (?, ?)", valores)

    if pessoa.dias is not None:
        valores = [(pessoa_id, d.value) for d in pessoa.dias]
        cursor.executemany("INSERT INTO pessoa_dia (pessoa_id, dia) VALUES (?, ?)", valores)
        
def atualizar_preferencias(cursor, pessoa_id: int, pessoa: Pessoa):
    # limpa TODAS as preferências antigas dessa pessoa antes de gravar as novas (evita duplicar ou deixar lixo)
    cursor.execute("DELETE FROM pessoa_horario WHERE pessoa_id = ?", (pessoa_id,))
    cursor.execute("DELETE FROM pessoa_local WHERE pessoa_id = ?", (pessoa_id,))
    cursor.execute("DELETE FROM pessoa_dia WHERE pessoa_id = ?", (pessoa_id,))
    
    _inserir_preferencias(cursor, pessoa_id, pessoa)
    
def salvar_parceiros_opcionais(cursor, pessoa_id: int, parceiros_ids) -> None:
    # apaga SÓ a lista desta pessoa (linhas em que ela é a "dona" da lista).
    # as linhas em que ela aparece como parceiro_id na lista de OUTRAS pessoas não são tocadas
    cursor.execute("DELETE FROM pessoa_parceiro_opcional WHERE pessoa_id = ?", (pessoa_id,))

    # parceiros_ids pode vir None quando ninguém está marcado (a tela manda None em vez de set vazio);
    # "or ()" transforma None em vazio, então só apaga e não insere nada
    valores = [(pessoa_id, pid) for pid in (parceiros_ids or ()) if pid != pessoa_id]
    if valores:
        cursor.executemany(
            "INSERT INTO pessoa_parceiro_opcional (pessoa_id, parceiro_id) VALUES (?, ?)",
            valores,
        )

def inserir_pessoa(pessoa: Pessoa) -> int:
    # insere uma nova pessoa no banco; retorna o id gerado automaticamente pelo AUTOINCREMENT
    conexao = conectar()
    cursor = conexao.cursor()
    with conexao:  # MUDOU: faz commit no fim; se der erro no meio, faz rollback de tudo
        cursor.execute(
            "INSERT INTO irmaos (nome, sexo, privilegio, idoso, parceiroPref) VALUES (?, ?, ?, ?, ?)",
            (
                pessoa.nome,
                pessoa.sexo.value,
                pessoa.privilegio.value,
                pessoa.idoso.value,
                pessoa.parceiroId,
            ),
        )
        novo_id = cursor.lastrowid  # pega o id que o SQLite gerou automaticamente pra essa nova linha
        _inserir_preferencias(cursor, novo_id, pessoa)
        salvar_parceiros_opcionais(cursor, novo_id, pessoa.parceirosOpcionais)  # NOVO: grava os parceiros opcionais
    cursor.close()
    return novo_id


def atualizar_pessoa(pessoa: Pessoa) -> None:
    # atualiza os dados de uma pessoa já existente, identificada pelo id
    conexao = conectar()
    cursor = conexao.cursor()
    with conexao:  # MUDOU: substitui o conexao.commit()
        cursor.execute(
            "UPDATE irmaos SET nome=?, sexo=?, privilegio=?, idoso=?, parceiroPref=? WHERE id=?",
            (
                pessoa.nome,
                pessoa.sexo.value,
                pessoa.privilegio.value,
                pessoa.idoso.value,
                pessoa.parceiroId,
                pessoa.id,
            ),
        )
        atualizar_preferencias(cursor, pessoa.id, pessoa)  # apaga as antigas e grava as novas preferências
        salvar_parceiros_opcionais(cursor, pessoa.id, pessoa.parceirosOpcionais)  # NOVO: regrava os parceiros opcionais
    cursor.close()


def remover_pessoa(id_pessoa: int) -> None:
    # remove uma pessoa do banco pelo id
    conexao = conectar()
    cursor = conexao.cursor()
    with conexao:  # MUDOU: substitui o conexao.commit()
        cursor.execute("DELETE FROM irmaos WHERE id=?", (id_pessoa,))
    cursor.close()