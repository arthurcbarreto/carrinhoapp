import tkinter as tk  # biblioteca gráfica nativa do Python
from tkinter import ttk, messagebox  # ttk = widgets modernos (Notebook/abas); messagebox = janelinhas de aviso/pergunta

import salvar  # módulo que lê/grava preferências e escalas em arquivo
from ui.aba_pessoas import AbaPessoas  # aba de cadastro de pessoas
from ui.aba_escala import AbaEscala  # aba de geração da escala
from ui.aba_exportar import AbaExportar  # aba de exportação da escala pro Excel
from ui.aba_consulta import AbaConsulta  # aba de consulta de substitutos
from ui.aba_verificar import AbaVerificar  # aba de verificação da planilha
from ui.aba_dados import AbaDados  # NOVO: aba de importar/exportar dados


class App(tk.Tk):  # herda de tk.Tk: essa classe JÁ É a janela principal
    def __init__(self):  # monta a janela
        super().__init__()  # inicializa a janela (Tk) por trás dos panos
        self.title("Gerador de Escala")  # texto da barra de título
        self.geometry("900x600")  # tamanho inicial (largura x altura)

        # lê as preferências salvas (dict vazio na primeira execução). NÃO usar o nome "config": Tk já usa
        self.preferencias = salvar.carregar_config()  # preferências compartilhadas entre as abas

        self.pessoas = []  # lista de pessoas (a AbaPessoas preenche com os dados do banco)
        self.escala_gerada = []  # escala atual em memória, usada por várias abas
        self.ano_gerado = None  # ano da escala atual
        self.mes_gerado = None  # mês da escala atual
        self.ids_indisponiveis = set()  # ids das pessoas indisponíveis (a AbaEscala mantém atualizado)
        self.arquivo_atual = None  # caminho do arquivo em que a escala atual foi salva/aberta
        self.escala_alterada = False  # True quando há mudanças ainda não salvas em arquivo

        notebook = ttk.Notebook(self)  # container das abas
        notebook.pack(fill="both", expand=True)  # ocupa toda a janela

        # cria cada aba passando "self" (a App) pra acessarem o estado compartilhado
        self.aba_pessoas = AbaPessoas(notebook, app=self)  # precisa vir antes da AbaEscala (ela carrega app.pessoas)
        self.aba_escala = AbaEscala(notebook, app=self)  # cria a aba Gerar Escala
        self.aba_exportar = AbaExportar(notebook, app=self)  # cria a aba Exportar
        self.aba_consulta = AbaConsulta(notebook, app=self)  # cria a aba Consulta
        self.aba_verificar = AbaVerificar(notebook, app=self)  # cria a aba Verificar Escala
        self.aba_dados = AbaDados(notebook, app=self)  # NOVO: cria a aba Dados

        # adiciona cada aba ao notebook com o texto da "abinha"
        notebook.add(self.aba_pessoas, text="Pessoas")  # mostra a aba Pessoas
        notebook.add(self.aba_escala, text="Gerar Escala")  # mostra a aba Gerar Escala
        notebook.add(self.aba_exportar, text="Exportar")  # mostra a aba Exportar
        notebook.add(self.aba_consulta, text="Consulta")  # mostra a aba Consulta
        notebook.add(self.aba_verificar, text="Verificar Escala")  # mostra a aba Verificar Escala
        notebook.add(self.aba_dados, text="Dados")  # NOVO: mostra a aba Dados

        # atalho Ctrl+S pra salvar a escala, igual ao Excel
        self.bind("<Control-s>", lambda evento: self.aba_escala.salvar_escala())  # liga o Ctrl+S
        # intercepta o clique no X da janela pra rodar nossa rotina antes de fechar
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)  # liga o X à função abaixo

    def _ao_fechar(self):  # roda quando clica no X
        self.aba_escala._gravar_config()  # garante que as preferências estão gravadas
        # só pergunta se existe escala E ela tem mudanças que não foram pro arquivo
        if self.escala_gerada and self.escala_alterada:  # há trabalho não salvo
            # Sim = True, Não = False, Cancelar = None
            resposta = messagebox.askyesnocancel("Salvar escala", "Deseja salvar a escala atual antes de sair?")  # pergunta
            if resposta is None:  # clicou em Cancelar: não fecha o app
                return  # mantém o app aberto
            # clicou em Sim: tenta salvar; se falhar ou cancelar a escolha de pasta, não fecha
            if resposta and not self.aba_escala.salvar_escala(silencioso=True):  # tentou salvar e não conseguiu
                return  # mantém o app aberto
        self.destroy()  # fecha a janela e encerra o app


def iniciar():  # ponto de entrada da interface
    app = App()  # cria a janela
    app.mainloop()  # inicia o loop de eventos (mantém a janela aberta)