from openpyxl import Workbook  # cria o arquivo Excel
from openpyxl.styles import Alignment  # alinhamento e quebra de texto
from openpyxl.worksheet.table import Table, TableStyleInfo  # tabela do Excel, com filtros

from classes import Horario, Local, Dia  # enums das preferências


def _texto(marcados, enum, formatar):  # transforma as preferências em texto
    if not marcados:  # nada marcado significa sem restrição
        return "Todos"  # mesmo texto que o app mostra
    return ", ".join(formatar(e.value) for e in enum if e in marcados)  # junta na ordem do enum


def exportar_pessoas_excel(pessoas, caminho):  # gera a planilha das pessoas
    livro = Workbook()  # arquivo novo
    aba = livro.active  # primeira aba
    aba.title = "Pessoas"  # nome da aba
    aba.append(["Nome", "Lugar", "Dia", "Horário", "Parceiro obrigatório"])  # cabeçalho

    nomes = {p.id: p.nome for p in pessoas}  # id -> nome, pra achar o parceiro
    for p in sorted(pessoas, key=lambda x: x.nome.lower()):  # pessoas em ordem alfabética
        aba.append([  # uma linha por pessoa
            p.nome,  # coluna A: nome
            _texto(p.locais, Local, str.title),  # coluna B: lugares
            _texto(p.dias, Dia, str.capitalize),  # coluna C: dias
            _texto(p.horarios, Horario, str),  # coluna D: horários
            nomes.get(p.parceiroId, "-"),  # coluna E: parceiro, ou "-" se não tem
        ])

    for letra, largura in zip("ABCDE", [30, 32, 42, 26, 30]):  # largura de cada coluna
        aba.column_dimensions[letra].width = largura  # aplica a largura
    for linha in aba.iter_rows():  # percorre todas as linhas
        for celula in linha:  # percorre as células da linha
            celula.alignment = Alignment(vertical="center", wrap_text=True)  # centraliza e quebra texto longo

    tabela = Table(displayName="Pessoas", ref=f"A1:E{max(aba.max_row, 2)}")  # área da tabela (mínimo 2 linhas)
    tabela.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)  # azul com linhas zebradas
    aba.add_table(tabela)  # adiciona a tabela na aba
    aba.freeze_panes = "A2"  # cabeçalho fica fixo ao rolar
    livro.save(caminho)  # salva o arquivo