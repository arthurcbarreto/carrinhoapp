from datetime import date
from openpyxl import load_workbook  # abre um arquivo .xlsx já existente pra leitura

from classes import Pessoa, Horario, Local
from regras import (
    horario_pref, local_pref, dia_pref, sexo_compativel,
    privilegio_compativel, idade_compativel, parceiro_obrigatorio, horario_block
)  # reaproveita as MESMAS funções de regra usadas na geração da escala
from gerador import dia_enum  # converte uma data (date) no enum Dia correspondente

# dicionário pra converter o texto do mês (ex: "AGOSTO") de volta pro número (8),
# já que a planilha guarda o nome por extenso na célula A5
MESES_REVERSO = {
    "JANEIRO": 1, "FEVEREIRO": 2, "MARÇO": 3, "ABRIL": 4, "MAIO": 5, "JUNHO": 6,
    "JULHO": 7, "AGOSTO": 8, "SETEMBRO": 9, "OUTUBRO": 10, "NOVEMBRO": 11, "DEZEMBRO": 12,
}

# mapeia cada horário pra coluna onde ele começa na planilha (a pessoa 2 fica sempre na coluna seguinte)
HORARIOS_COLUNAS = [
    (Horario.H08_10, 5),   # coluna E
    (Horario.H10_12, 7),   # coluna G
    (Horario.H13_15, 9),   # coluna I
    (Horario.H15_17, 11),  # coluna K
]


def _buscar_pessoa_por_nome(nome: str, pessoas: list[Pessoa]) -> Pessoa | None:
    # busca uma Pessoa na lista de cadastro comparando pelo nome (ignorando maiúsculas/minúsculas e espaços nas pontas)
    nome_normalizado = nome.strip().lower()
    return next((p for p in pessoas if p.nome.strip().lower() == nome_normalizado), None)


def carregar_escala_do_arquivo(caminho_arquivo: str, pessoas: list[Pessoa]) -> tuple[list[dict], list[str]]:
    """
    Lê o arquivo Excel (já editado manualmente) e reconstrói a escala no mesmo formato
    usado pelo gerador. Retorna (escala, avisos) — avisos aponta nomes não encontrados no cadastro.
    """
    # data_only=True: quando a célula tem uma FÓRMULA, pega o VALOR já calculado dela, não o texto da fórmula
    wb = load_workbook(caminho_arquivo, data_only=True)
    ws = wb["Escala"]  # abre especificamente a aba "Escala" (não a "Resumo" nem qualquer outra)

    # lê o mês e o ano gravados nas células A5 e C5 (mesmo formato que exportar_excel.py escreveu)
    mes_texto = str(ws["A5"].value).strip().upper()
    ano = int(ws["C5"].value)
    mes = MESES_REVERSO.get(mes_texto)

    if mes is None:
        # se o texto do mês não bater com nenhuma chave do dicionário, para aqui e avisa o motivo
        return [], [f"Não consegui reconhecer o mês '{mes_texto}' na célula A5."]

    escala = []  # lista final que vai imitar o formato usado pelo gerador.py
    avisos = []  # lista de problemas encontrados NA LEITURA (não nas regras — isso vem depois, no validar_escala)
    linha = 7  # linha 7 é onde começam os dados na planilha (linhas 1-6 são título/cabeçalho)

    # percorre linha por linha até encontrar uma linha vazia na coluna A (fim da tabela de dados)
    while ws.cell(row=linha, column=1).value is not None:
        dia_numero = int(ws.cell(row=linha, column=1).value)  # número do dia, ex: 12
        try:
            data_linha = date(ano, mes, dia_numero)  # monta a data completa (ano, mês, dia)
        except ValueError:
            # protege contra dia inválido (ex: dia 31 num mês de 30 dias, se alguém editou a planilha errado)
            avisos.append(f"Linha {linha}: dia {dia_numero} inválido para {mes_texto}/{ano}, pulando.")
            linha += 1
            continue

        dia_semana = dia_enum(data_linha)  # descobre o enum Dia (ex: Dia.QUARTA_FEIRA) a partir da data
        local_texto = str(ws.cell(row=linha, column=3).value or "").strip().lower()  # lê o texto da coluna Local
        # busca o enum Local cujo .value bate com o texto lido (ex: "monte serrat" -> Local.MONTE_SERRAT)
        local_enum = next((l for l in Local if l.value == local_texto), None)

        # para cada um dos 4 horários, lê os 2 nomes (pessoa 1 e pessoa 2) das colunas correspondentes
        for horario_enum, coluna_base in HORARIOS_COLUNAS:
            nome1 = str(ws.cell(row=linha, column=coluna_base).value or "").strip()
            nome2 = str(ws.cell(row=linha, column=coluna_base + 1).value or "").strip()

            # converte o texto do nome de volta pro objeto Pessoa; célula vazia ou "-" vira None (slot sem gente)
            p1 = None if nome1 in ("", "-") else _buscar_pessoa_por_nome(nome1, pessoas)
            p2 = None if nome2 in ("", "-") else _buscar_pessoa_por_nome(nome2, pessoas)

            # se tinha um nome escrito mas não achou ninguém no cadastro com esse nome, avisa
            # (evita, por exemplo, erro de digitação silencioso virando "slot vazio" sem você perceber)
            if nome1 not in ("", "-") and p1 is None:
                avisos.append(f"{data_linha.strftime('%d/%m')} {horario_enum.value}: nome '{nome1}' não encontrado no cadastro.")
            if nome2 not in ("", "-") and p2 is None:
                avisos.append(f"{data_linha.strftime('%d/%m')} {horario_enum.value}: nome '{nome2}' não encontrado no cadastro.")

            # monta o slot no MESMO formato de dicionário usado pelo gerador.py, pra reaproveitar tudo depois
            escala.append({
                "data": data_linha, "dia": dia_semana, "horario": horario_enum,
                "local": local_enum, "p1": p1, "p2": p2,
            })

        linha += 1  # avança pra próxima linha (próximo dia) da planilha

    return escala, avisos


def _todas_as_datas_por_pessoa(escala: list[dict]) -> dict[int, list[date]]:
    # monta um mapa: id da pessoa -> lista de TODAS as datas em que ela foi escalada nessa escala inteira
    # (diferente do histórico do gerador, aqui guardamos TODAS as datas, não só a última — precisamos comparar em ambas as direções)
    mapa: dict[int, list[date]] = {}
    for item in escala:
        for chave in ("p1", "p2"):
            pessoa = item.get(chave)
            if pessoa is not None:
                mapa.setdefault(pessoa.id, []).append((item["data"], item["horario"]))
    return mapa


def validar_escala(escala: list[dict], minimo_dias_individual: int = 2, minimo_dias_dupla: int = 4) -> list[str]:
    """Roda todas as regras contra a escala carregada e retorna a lista de problemas encontrados."""
    problemas = []  # lista de textos descrevendo cada violação de regra encontrada
    datas_por_pessoa = _todas_as_datas_por_pessoa(escala)  # pré-calcula uma vez só, fora do loop principal

    for item in escala:  # percorre cada slot (dia+horário+local) da escala carregada
        p1, p2 = item.get("p1"), item.get("p2")
        data, dia, horario, local = item["data"], item["dia"], item["horario"], item["local"]
        # monta um texto legível pra identificar o slot nas mensagens de erro
        rotulo = f"{data.strftime('%d/%m')} ({dia.value}) {horario.value} - {local.value.title() if local else '?'}"

        # checa se tem gente designada num horário que deveria estar bloqueado (ex: quarta à tarde)
        if (p1 or p2) and horario_block(dia, horario):
            problemas.append(f"{rotulo}: horário deveria estar bloqueado, mas há designação.")
            continue  # não faz sentido validar mais nada desse slot, já que ele nem deveria existir

        if p1 is None or p2 is None:
            continue  # slot vazio ou com só 1 pessoa — não dá pra validar regras de dupla aqui, pula

        # ---- preferências individuais de horário/local/dia ----
        for p in (p1, p2):
            if not horario_pref(p, horario):
                problemas.append(f"{rotulo}: {p.nome} não aceita esse horário.")
            if not local_pref(p, local):
                problemas.append(f"{rotulo}: {p.nome} não aceita esse local.")
            if not dia_pref(p, dia):
                problemas.append(f"{rotulo}: {p.nome} não aceita esse dia.")

        # ---- sexo, privilégio (publicador), parceiro obrigatório ----
        if not (sexo_compativel(p1, p2) or sexo_compativel(p2, p1)):
            problemas.append(f"{rotulo}: {p1.nome} e {p2.nome} são de sexos diferentes sem serem parceiros obrigatórios nem opcionais.")
        if not (privilegio_compativel(p1, p2) or privilegio_compativel(p2, p1)):
            problemas.append(f"{rotulo}: {p1.nome} e {p2.nome} são ambos publicadores (só deveria ocorrer em último caso, sem pioneiro disponível).")
        if not (idade_compativel(p1, p2) or idade_compativel(p2, p1)):
            problemas.append(f"{rotulo}: {p1.nome} e {p2.nome} são ambos idosos sem serem parceiros obrigatórios nem opcionais.")
        if not parceiro_obrigatorio(p1, p2):
            problemas.append(f"{rotulo}: {p1.nome} ou {p2.nome} tem parceiro obrigatório e não é essa dupla.")

        # ---- intervalo mínimo individual: a MESMA pessoa não pode ter 2 designações muito próximas ----
        for p in (p1, p2):
            for outra_data, outro_horario in datas_por_pessoa.get(p.id, []):
                if outra_data == data and outro_horario == horario:
                    continue  # não compara a data do próprio slot com ela mesma
                diferenca = abs((data - outra_data).days)  # abs: funciona tanto pra data anterior quanto posterior
                if diferenca == 0:
                    # NOVO: mensagem específica pra quando a pessoa está duas vezes no MESMO dia
                    problemas.append(f"{rotulo}: {p.nome} já está designada nesse mesmo dia em outro horário. ({outro_horario.value})")
                elif diferenca < minimo_dias_individual:
                    problemas.append(f"{rotulo}: {p.nome} tem outra designação em {outra_data.strftime('%d/%m')}, intervalo menor que {minimo_dias_individual} dias.")

        # ---- dupla repetida cedo demais: a MESMA DUPLA não pode se repetir muito próximo no tempo ----
        for outro in escala:  # compara esse slot com TODOS os outros slots da escala
            if outro is item:
                continue  # não compara o slot com ele mesmo
            # monta o conjunto de ids do outro slot, pra comparar sem se importar com a ordem (p1/p2)
            outros_ids = {p.id for p in (outro.get("p1"), outro.get("p2")) if p is not None}
            if outros_ids == {p1.id, p2.id}:  # achou a mesma dupla em outro slot
                diferenca = abs((data - outro["data"]).days)
                if diferenca < minimo_dias_dupla:
                    problemas.append(f"{rotulo}: dupla {p1.nome} + {p2.nome} se repete em {outro['data'].strftime('%d/%m')}, intervalo menor que {minimo_dias_dupla} dias.")

    return problemas  # lista vazia = nenhum problema encontrado, planilha está de acordo com as regras