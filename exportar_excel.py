from datetime import date, timedelta
from openpyxl import Workbook  # cria o arquivo Excel do zero
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side  # estilos visuais
from openpyxl.utils import get_column_letter  # converte número de coluna (1,2,3...) pra letra (A,B,C...)

from gerador import dia_enum, gerar_dias_mes  # converte date -> Dia; lista todos os dias do mês
from classes import Horario, Pessoa


# ==================== CORES (extraídas do arquivo modelo original) ====================
COR_TITULO = "1F3864"        # azul escuro do cabeçalho principal (linha 1)
COR_MES_ANO = "D9D9D9"       # cinza claro do mês/ano e do cabeçalho "Data"/"Local"
COR_MANHA_TARDE = "D0D0D0"   # cinza um pouco mais escuro do "MANHÃ"/"TARDE"
COR_08_10 = "A6C9EC"         # azul
COR_10_12 = "F5C6AB"         # laranja
COR_13_15 = "B5E6A2"         # verde
COR_15_17 = "FF8080"         # vermelho/salmão

# ==================== FONTES ====================
FONTE_TITULO = Font(name="Cambria", size=20, bold=True, italic=True, color="FFFFFF")
FONTE_SUBHEADER = Font(name="Calibri", size=14, bold=True, italic=True)
FONTE_DADO_DIA = Font(name="Cambria", size=9, bold=True)          # número do dia e dia da semana
FONTE_DADO_LOCAL = Font(name="Cambria", size=9, bold=True)
FONTE_DADO_PESSOA = Font(name="Cambria", size=9, bold=True)

# ==================== BORDAS ====================
BORDA_MEDIA = Side(style="medium", color="000000")
BORDA_FINA = Side(style="thin", color="000000")
BORDA_HEADER = Border(left=BORDA_MEDIA, right=BORDA_MEDIA, top=BORDA_MEDIA, bottom=BORDA_MEDIA)
BORDA_DADO = Border(left=BORDA_FINA, right=BORDA_FINA, top=BORDA_FINA, bottom=BORDA_FINA)

CENTRALIZADO = Alignment(horizontal="center", vertical="center")

NOMES_DIAS_ABREV = {
    "segunda-feira": "Segunda", "terça-feira": "Terça", "quarta-feira": "Quarta",
    "quinta-feira": "Quinta", "sexta-feira": "Sexta", "sábado": "Sábado", "domingo": "Domingo",
}

MESES = {
    1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril", 5: "Maio", 6: "Junho",
    7: "Julho", 8: "Agosto", 9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro",
}

HORARIOS_ORDEM = [
    (Horario.H08_10, "08-10h", COR_08_10),
    (Horario.H10_12, "10-12h", COR_10_12),
    (Horario.H13_15, "13-15h", COR_13_15),
    (Horario.H15_17, "15-17h", COR_15_17),
]


def exportar_escala_excel(escala: list[dict], ano: int, mes: int, caminho_saida: str, pessoas: list[Pessoa]):
    wb = Workbook()
    ws = wb.active
    ws.title = "Escala"

    # ---------- LINHA 1-4: título grande mesclado (A1:L4) ----------
    ws.merge_cells("A1:L4")
    titulo = ws["A1"]
    titulo.value = "PROGRAMAÇÃO DE TESTEMUNHO PUBLICO (CARRINHOS)"
    titulo.font = FONTE_TITULO
    titulo.fill = PatternFill("solid", fgColor=COR_TITULO)
    titulo.alignment = CENTRALIZADO
    for linha in range(1, 5):
        ws.row_dimensions[linha].height = 15.75
        for col in range(1, 13):
            ws.cell(row=linha, column=col).border = BORDA_HEADER

    # ---------- LINHA 5: mês | ano | MANHÃ | TARDE ----------
    ws.merge_cells("A5:B5")
    ws["A5"] = MESES[mes].upper()
    ws.merge_cells("C5:D5")
    ws["C5"] = ano
    ws.merge_cells("E5:H5")
    ws["E5"] = "M A N H Ã"
    ws.merge_cells("I5:L5")
    ws["I5"] = "T A R D E"
    for cel, cor in [("A5", COR_MES_ANO), ("C5", COR_MES_ANO), ("E5", COR_MANHA_TARDE), ("I5", COR_MANHA_TARDE)]:
        ws[cel].font = FONTE_SUBHEADER
        ws[cel].fill = PatternFill("solid", fgColor=cor)
        ws[cel].alignment = CENTRALIZADO
    ws.row_dimensions[5].height = 19.5
    for col in range(1, 13):
        ws.cell(row=5, column=col).border = BORDA_HEADER

    # ---------- LINHA 6: Data | Local | 08-10h | 10-12h | 13-15h | 15-17h ----------
    ws.merge_cells("A6:B6")
    ws["A6"] = "Data"
    ws.merge_cells("C6:D6")
    ws["C6"] = "Local"
    ws["A6"].fill = PatternFill("solid", fgColor=COR_MES_ANO)
    ws["C6"].fill = PatternFill("solid", fgColor=COR_MES_ANO)

    coluna_inicial = 5  # coluna E
    for horario, texto, cor in HORARIOS_ORDEM:
        col_letra_1 = get_column_letter(coluna_inicial)
        col_letra_2 = get_column_letter(coluna_inicial + 1)
        ws.merge_cells(f"{col_letra_1}6:{col_letra_2}6")
        celula = ws[f"{col_letra_1}6"]
        celula.value = texto
        celula.fill = PatternFill("solid", fgColor=cor)
        coluna_inicial += 2

    for col in range(1, 13):
        celula = ws.cell(row=6, column=col)
        celula.font = FONTE_SUBHEADER
        celula.alignment = CENTRALIZADO
        celula.border = BORDA_HEADER
    ws.row_dimensions[6].height = 30.75

    # ---------- LINHAS DE DADOS: uma por dia do mês (incluindo dias totalmente bloqueados, como domingo) ----------
    por_data: dict[date, dict] = {}
    for item in escala:
        por_data.setdefault(item["data"], {})[item["horario"]] = item

    todos_os_dias = gerar_dias_mes(ano, mes)  # NOVO: lista com TODOS os dias do mês, mesmo os sem nenhum slot

    def resolver_local_da_semana(data: date) -> str:
        # pra dias sem slot próprio (ex: domingo bloqueado), busca o local de outro dia da MESMA semana
        inicio_semana = data - timedelta(days=data.weekday())
        for outra_data, slots in por_data.items():
            if outra_data - timedelta(days=outra_data.weekday()) == inicio_semana:
                algum_slot = next(iter(slots.values()))
                return algum_slot["local"].value.title()
        return "-"  # fallback, caso a semana inteira não tenha nenhum slot (situação extrema)

    linha_atual = 7
    indice_linha_dado = 0  # conta as linhas de dados (0, 1, 2...) pra saber se essa linha é "par" ou "ímpar"
    for data in todos_os_dias:  # agora percorre TODOS os dias, não só os que têm slots gerados
        slots_do_dia = por_data.get(data, {})  # dict vazio se o dia inteiro foi bloqueado (ex: domingo)
        dia_texto = NOMES_DIAS_ABREV[dia_enum(data).value]

        if slots_do_dia:
            algum_slot = next(iter(slots_do_dia.values()))
            texto_local = algum_slot["local"].value.title()
        else:
            texto_local = resolver_local_da_semana(data)  # dia sem slot: pega o local da semana mesmo assim

        # decide se essa linha recebe a cor do horário ou fica sem cor (alternância a cada linha, começando sem cor)
        linha_colorida = (indice_linha_dado % 2 == 1)

        # coluna A: número do dia
        cel_a = ws.cell(row=linha_atual, column=1, value=data.day)
        # coluna B: nome do dia da semana
        cel_b = ws.cell(row=linha_atual, column=2, value=dia_texto)
        for cel in (cel_a, cel_b):
            cel.font = FONTE_DADO_DIA
            cel.alignment = CENTRALIZADO
            cel.border = BORDA_DADO
            # colunas Data e Local NUNCA recebem a cor do horário, ficam sempre brancas

        # colunas C:D mescladas: local
        ws.merge_cells(start_row=linha_atual, start_column=3, end_row=linha_atual, end_column=4)
        cel_local = ws.cell(row=linha_atual, column=3, value=texto_local)
        cel_local.font = FONTE_DADO_LOCAL
        cel_local.alignment = CENTRALIZADO
        for col in (3, 4):
            ws.cell(row=linha_atual, column=col).border = BORDA_DADO

        # colunas E até L: 2 colunas por horário (pessoa 1 e pessoa 2)
        coluna = 5
        for horario, _texto, cor_horario in HORARIOS_ORDEM:
            slot = slots_do_dia.get(horario)  # None tanto pra horário bloqueado quanto pra dia inteiro bloqueado
            if slot is None:
                nome1, nome2 = "-", "-"
            else:
                nome1 = slot["p1"].nome if slot["p1"] else "-"
                nome2 = slot["p2"].nome if slot["p2"] else "-"
            for offset, nome in enumerate((nome1, nome2)):
                cel = ws.cell(row=linha_atual, column=coluna + offset, value=nome)
                cel.font = FONTE_DADO_PESSOA
                cel.alignment = CENTRALIZADO
                cel.border = BORDA_DADO
                if linha_colorida:
                    # nas linhas "coloridas", pinta com a cor do próprio horário (mesma do cabeçalho)
                    cel.fill = PatternFill("solid", fgColor=cor_horario)
            coluna += 2

        ws.row_dimensions[linha_atual].height = 18
        linha_atual += 1
        indice_linha_dado += 1

    # ---------- larguras de coluna, fiéis ao modelo original ----------
    larguras = {
        "A": 4.6, "B": 10.9, "C": 6.9, "D": 6.4,
        "E": 19, "F": 19, "G": 19, "H": 19, "I": 19, "J": 19, "K": 19, "L": 19,
    }
    for letra, largura in larguras.items():
        ws.column_dimensions[letra].width = largura

    ultima_linha_escala = linha_atual - 1  # NOVO: calcula o número da última linha de dados
    _criar_aba_resumo(ws, ultima_linha_escala, pessoas)

    wb.save(caminho_saida)


def _criar_aba_resumo(ws, ultima_linha_escala: int, pessoas: list[Pessoa]):
   
    # --- monta um dicionário id -> nome, usado pra resolver o nome do parceiro obrigatório ---
    nomes_por_id = {p.id: p.nome for p in pessoas}
    
    
    coluna_inicial_resumo = 14  # coluna N — ao lado, não embaixo
 
    # ---------- título da seção de resumo ----------
    ws.merge_cells(start_row=5, start_column=coluna_inicial_resumo, end_row=5, end_column=coluna_inicial_resumo + 7)
    celula_titulo = ws.cell(row=5, column=coluna_inicial_resumo, value="RESUMO DE DESIGNAÇÕES DO MÊS")
    celula_titulo.font = FONTE_SUBHEADER
    celula_titulo.fill = PatternFill("solid", fgColor=COR_MANHA_TARDE)
    celula_titulo.alignment = CENTRALIZADO

    colunas = ["Designações no mês", "Nome", "Sexo", "Privilégio", "Horário pref.", "Local pref.", "Dia pref.",
               "Parceiro obrig."]
    for offset, texto in enumerate(colunas):
        celula = ws.cell(row=6, column=coluna_inicial_resumo + offset, value=texto)
        celula.font = FONTE_SUBHEADER
        celula.fill = PatternFill("solid", fgColor=COR_MES_ANO)
        celula.alignment = CENTRALIZADO
        celula.border = BORDA_HEADER

    # ---------- uma linha por pessoa, ordenada por quantidade de designações (menos escaladas primeiro) ----------
    pessoas_ordenadas = sorted(pessoas, key=lambda p: p.nome.lower())

    linha = 7
    for p in pessoas_ordenadas:
        nome_parceiro = nomes_por_id.get(p.parceiroId, "-") if p.parceiroId is not None else "-"

        # NOVO: junta os múltiplos horários/locais/dias marcados numa string, já que agora são conjuntos
        texto_horarios = ", ".join(h.value for h in p.horarios) if p.horarios else "Todos"
        texto_locais = ", ".join(l.value.title() for l in p.locais) if p.locais else "Todos"
        texto_dias = ", ".join(d.value.title() for d in p.dias) if p.dias else "Todos"
        
        # a coluna do Nome agora é a coluna_inicial_resumo + 1 (letra correspondente); referencia ela na fórmula
        col_letra_nome = get_column_letter(coluna_inicial_resumo + 1)
        
        formula_contagem = f'=COUNTIF(Escala!$E$7:$L${ultima_linha_escala},{col_letra_nome}{linha})'

        valores = [
            formula_contagem,
            p.nome,
            p.sexo.value.title(),
            p.privilegio.value.title(),
            texto_horarios,
            texto_locais,
            texto_dias,
            nome_parceiro
        ]
        for offset, valor in enumerate(valores):
            celula = ws.cell(row=linha, column=coluna_inicial_resumo + offset, value=valor)
            celula.font = FONTE_DADO_PESSOA
            celula.alignment = CENTRALIZADO
            celula.border = BORDA_DADO
        ws.row_dimensions[linha].height = 18
        linha += 1

    # ---------- larguras de coluna ajustadas ao conteúdo ----------
    larguras_resumo = {"N": 23, "O": 20, "P": 20, "Q": 20, "R": 45, "S": 45, "T": 45, "U": 20}
    for letra, largura in larguras_resumo.items():
        ws.column_dimensions[letra].width = largura