import tkinter as tk                      # Importa o módulo base do Tkinter (widgets simples, constantes como tk.END)
from tkinter import ttk, messagebox        # ttk = widgets "temáticos" (mais bonitos); messagebox = janelas de alerta/erro
from datetime import date                  # Classe para representar datas (usada para validar a data digitada)

from classes import Horario, Local         # Enums/classes do projeto que representam horários e locais possíveis
from consulta import candidatos_para_slot  # Função que faz a lógica de negócio: descobre quem pode ocupar uma vaga

# Dicionário que liga o texto mostrado no combobox de horário ao valor real do Enum Horario
OPCOES_HORARIO = {"08-10": Horario.H08_10, "10-12": Horario.H10_12,
                   "13-15": Horario.H13_15, "15-17": Horario.H15_17}

# Dicionário que liga o texto mostrado no combobox de local ao valor real do Enum Local
OPCOES_LOCAL = {"Luiz Tarquinio": Local.LUIZ_TARQUINIO, "Monte Serrat": Local.MONTE_SERRAT,
                 "Boa Viagem": Local.BOA_VIAGEM, "Bonfim": Local.BONFIM}


class AbaConsulta(ttk.Frame):
    """Representa a aba (Frame) de 'Consulta' dentro da aplicação, com formulário e área de resultado."""

    def __init__(self, parent, app):
        super().__init__(parent)           # Inicializa o Frame pai (ttk.Frame) recebendo o widget "parent" (ex: um Notebook)
        self.app = app                     # Guarda referência ao objeto principal da aplicação (contém pessoas, escala, etc.)

        self._montar_formulario()          # Constrói a parte de cima: campos de entrada e botão de consulta
        self._montar_resultado()           # Constrói a parte de baixo: área onde o resultado da consulta é exibido

    def _montar_formulario(self):
        """Cria e organiza todos os widgets do formulário de consulta."""
        frame_form = ttk.LabelFrame(self, text="Consultar quem pode ocupar uma vaga")  # Cria um quadro com borda e título
        frame_form.pack(fill="x", padx=10, pady=10)  # Posiciona o quadro esticando horizontalmente, com margens

        # --- data (formato dd/mm/aaaa, digitado à mão) ---
        ttk.Label(frame_form, text="Data (dd/mm/aaaa):").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        # ^ Rótulo de texto fixo, posicionado na grade (linha 0, coluna 0), alinhado à esquerda ("w" = west)
        self.entry_data = ttk.Entry(frame_form, width=15)          # Campo de texto onde o usuário digita a data
        self.entry_data.grid(row=0, column=1, padx=5, pady=5)      # Posiciona o campo ao lado do rótulo (linha 0, coluna 1)

        # --- horário ---
        ttk.Label(frame_form, text="Horário:").grid(row=0, column=2, sticky="w", padx=5, pady=5)  # Rótulo "Horário"
        self.combo_horario = ttk.Combobox(frame_form, values=list(OPCOES_HORARIO.keys()), state="readonly", width=12)
        # ^ Combobox (lista suspensa) com as chaves de OPCOES_HORARIO como opções; "readonly" impede digitação livre
        self.combo_horario.grid(row=0, column=3, padx=5, pady=5)   # Posiciona o combobox na grade (linha 0, coluna 3)
        self.combo_horario.current(0)                              # Seleciona a primeira opção ("08-10") como padrão

        # --- local ---
        ttk.Label(frame_form, text="Local:").grid(row=1, column=0, sticky="w", padx=5, pady=5)     # Rótulo "Local"
        self.combo_local = ttk.Combobox(frame_form, values=list(OPCOES_LOCAL.keys()), state="readonly", width=15)
        # ^ Combobox com as chaves de OPCOES_LOCAL como opções, também somente leitura
        self.combo_local.grid(row=1, column=1, padx=5, pady=5)     # Posiciona na linha 1, coluna 1
        self.combo_local.current(0)                                 # Seleciona a primeira opção como padrão

        # --- parceiro fixo (opcional) ---
        ttk.Label(frame_form, text="Já tem alguém confirmado? (opcional):").grid(row=1, column=2, sticky="w", padx=5, pady=5)
        # ^ Rótulo explicando que esse campo é opcional
        self.combo_parceiro_fixo = ttk.Combobox(frame_form, state="readonly", width=25, postcommand=self._atualizar_opcoes_parceiro_fixo)  # NOVO: recarrega a lista ao abrir)
        # ^ Combobox para escolher uma pessoa já confirmada; valores serão preenchidos dinamicamente
        self.combo_parceiro_fixo.grid(row=1, column=3, padx=5, pady=5)  # Posiciona na linha 1, coluna 3
        self._atualizar_opcoes_parceiro_fixo()                          # Preenche esse combobox com a lista de pessoas

        # Botão que dispara a consulta; ocupa as 4 colunas da grade (columnspan=4) e fica centralizado
        ttk.Button(frame_form, text="Consultar", command=self._consultar).grid(row=2, column=0, columnspan=4, pady=10)

    def _atualizar_opcoes_parceiro_fixo(self):
        # """Monta a lista de nomes (id - nome) para o combobox de parceiro fixo, ordenada alfabeticamente."""
        # NOVO: guarda a seleção atual pra não perdê-la quando a lista é recarregada
        selecao_atual = self.combo_parceiro_fixo.get()
        # NOVO: ids marcados como indisponíveis na aba Gerar Escala (conjunto vazio se ainda não existir)
        ids_indisp = getattr(self.app, "ids_indisponiveis", set())
        nomes = ["Nenhum (mostrar qualquer candidato)"] + [
            f"{p.id} - {p.nome}" for p in sorted(self.app.pessoas, key=lambda x: x.nome.lower())
            if p.id not in ids_indisp  # NOVO: pessoa indisponível não pode ser parceiro confirmado
        ]
        # ^ Cria uma lista começando com a opção "Nenhum", seguida de cada pessoa cadastrada em app.pessoas,
        #   ordenadas ignorando maiúsculas/minúsculas (key=lambda x: x.nome.lower())
        self.combo_parceiro_fixo["values"] = nomes   # Define essas strings como as opções do combobox
        # NOVO: mantém a seleção se ela ainda é válida; senão volta pra "Nenhum"
        if selecao_atual in nomes:
            self.combo_parceiro_fixo.set(selecao_atual)
        else:
            self.combo_parceiro_fixo.current(0)      # Seleciona "Nenhum" como opção padrão

    def _montar_resultado(self):
        """Cria a área visual onde o resultado da consulta (quem está hoje e candidatos) será exibido."""
        frame_resultado = ttk.LabelFrame(self, text="Resultado")           # Quadro com borda e título "Resultado"
        frame_resultado.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        # ^ Preenche todo o espaço disponível (horizontal e vertical) e expande conforme a janela cresce

        self.label_quem_esta = ttk.Label(frame_resultado, text="", font=("", 10, "bold"))
        # ^ Rótulo (inicialmente vazio) em negrito, que mostrará quem está designado no momento
        self.label_quem_esta.pack(anchor="w", padx=10, pady=(10, 5))       # Alinhado à esquerda, com margens

        self.lista_candidatos = tk.Listbox(frame_resultado, height=15)     # Lista com 15 linhas visíveis
        self.lista_candidatos.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        # ^ Faz a lista ocupar todo o espaço restante do quadro, esticando com a janela

    def _consultar(self):
        """Lê os dados do formulário, valida, chama a lógica de consulta e exibe o resultado."""
        texto_data = self.entry_data.get().strip()   # Pega o texto digitado no campo de data e remove espaços nas pontas
        try:
            dia, mes, ano = texto_data.split("/")     # Quebra a string "dd/mm/aaaa" em três partes usando "/" como separador
            data_alvo = date(int(ano), int(mes), int(dia))  # Converte as partes em inteiros e cria um objeto date válido
        except (ValueError, AttributeError):
            # ^ Captura erro se a data estiver em formato errado (poucas partes, valores não numéricos, dia/mês inválidos)
            messagebox.showerror("Erro", "Digite a data no formato dd/mm/aaaa (ex: 12/08/2026).")  # Mostra popup de erro
            return                                     # Interrompe a função, não continua a consulta

        if not self.app.escala_gerada:
            # ^ Verifica se já existe uma escala gerada (guardada no objeto app); sem ela não há o que consultar
            messagebox.showwarning("Aviso", "Gere uma escala primeiro na aba 'Gerar Escala'.")     # Popup de aviso
            return                                     # Interrompe a função

        horario_alvo = OPCOES_HORARIO[self.combo_horario.get()]   # Converte o texto selecionado no combobox para o Enum Horario
        local_alvo = OPCOES_LOCAL[self.combo_local.get()]         # Converte o texto selecionado no combobox para o Enum Local
        # NOVO: revalida o combobox de parceiro (se a pessoa selecionada virou indisponível, volta pra "Nenhum")
        self._atualizar_opcoes_parceiro_fixo()
        texto_parceiro = self.combo_parceiro_fixo.get()           # Pega o texto selecionado no combobox de parceiro fixo
        parceiro_fixo_id = None if texto_parceiro.startswith("Nenhum") else int(texto_parceiro.split(" - ")[0])
        # ^ Se o texto começa com "Nenhum", não há parceiro fixo (None);
        #   caso contrário, extrai o número antes de " - " e converte para inteiro (o id da pessoa)

        resultado = candidatos_para_slot(
            escala=self.app.escala_gerada,        # Passa a escala já gerada para a função de consulta
            pessoas=self.app.pessoas,             # Passa a lista completa de pessoas cadastradas
            data_alvo=data_alvo,                  # Passa a data que o usuário digitou (já validada)
            horario_alvo=horario_alvo,            # Passa o horário selecionado (Enum)
            local_alvo=local_alvo,                # Passa o local selecionado (Enum)
            parceiro_fixo_id=parceiro_fixo_id,     # Passa o id do parceiro fixo, ou None se não houver
            ids_indisponiveis=getattr(self.app, "ids_indisponiveis", set()),  # NOVO: exclui quem está indisponível no mês
        )
        # ^ Chama a função externa que efetivamente calcula quem está na vaga e quem poderia ocupá-la

        if "erro" in resultado:
            # ^ Se a função de consulta retornou uma mensagem de erro (ex: slot inválido)
            self.label_quem_esta.config(text=resultado["erro"])   # Mostra a mensagem de erro no rótulo
            self.lista_candidatos.delete(0, tk.END)                # Limpa a lista de candidatos
            return                                                  # Interrompe a função, não processa mais nada

        p1, p2 = resultado["quem_esta_hoje"]        # Desempacota a dupla de pessoas atualmente designadas (podem ser None)
        nome1 = p1.nome if p1 else "ninguém"         # Se p1 existir, usa o nome; senão, mostra "ninguém"
        nome2 = p2.nome if p2 else "ninguém"         # Mesma lógica para p2
        self.label_quem_esta.config(text=f"Atualmente designado(s): {nome1} e {nome2}")
        # ^ Atualiza o rótulo com os nomes das pessoas atualmente escaladas nesse slot

        self.lista_candidatos.delete(0, tk.END)      # Limpa toda a lista de candidatos antes de preencher de novo
        candidatos = resultado["candidatos"]         # Pessoas aptas pelas regras normais
        ultimo_caso = resultado.get("candidatos_ultimo_caso", [])  # NOVO: pessoas que só servem em último caso
        if not candidatos and not ultimo_caso:
            self.lista_candidatos.insert(tk.END, "Nenhum candidato válido encontrado pra essa combinação.")
        else:
            for pessoa in sorted(candidatos, key=lambda p: p.nome.lower()):
                self.lista_candidatos.insert(tk.END, f"{pessoa.nome}  ({pessoa.sexo.value.title()}, {pessoa.privilegio.value.title()})")
            if ultimo_caso:
                # NOVO: separa visualmente quem só serve pela exceção de dois publicadores
                if candidatos:
                    self.lista_candidatos.insert(tk.END, "")
                self.lista_candidatos.insert(tk.END, "— Só em último caso (dois publicadores) —")
                for pessoa in sorted(ultimo_caso, key=lambda p: p.nome.lower()):
                    self.lista_candidatos.insert(tk.END, f"{pessoa.nome}  ({pessoa.sexo.value}, {pessoa.privilegio.value})")