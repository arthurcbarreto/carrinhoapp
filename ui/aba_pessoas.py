import tkinter as tk
from tkinter import ttk, messagebox
from classes import Pessoa, Sexo, Privilegio, Horario, Local, Dia, Idoso
from crud import buscar_todas_pessoas, inserir_pessoa, atualizar_pessoa, remover_pessoa

# --- dicionários de exibição: texto amigável -> valor do enum (e vice-versa) ---
OPCOES_SEXO = {"Masculino": Sexo.MASCULINO, "Feminino": Sexo.FEMININO}
OPCOES_PRIVILEGIO = {"Publicador": Privilegio.PUBLICADOR, "Pioneiro": Privilegio.PIONEIRO}
OPCOES_IDADE = { "Não": Idoso.NAO ,"Sim": Idoso.SIM}

class ListaSuspensaMultipla(ttk.Frame):
    # campo que parece uma combobox (com seta), mas ao clicar abre uma lista onde dá pra marcar VÁRIOS itens
    def __init__(self, parent, width=32):
        super().__init__(parent)  # inicializa o Frame que serve de "caixa" pro campo
        self.width = width  # largura em caracteres (usada no campo e na lista que abre)
        self.itens = []  # textos das opções (ex.: "5 - Albérico"), na mesma ordem em que foram inseridos
        self.marcados = set()  # índices (posição em self.itens) das opções marcadas
        self._popup = None  # janelinha da lista (None = fechada)
        self._lista_popup = None  # o Listbox que existe dentro da janelinha enquanto ela está aberta
        self.texto = tk.StringVar(value="Nenhum")  # texto de resumo exibido no campo
        # combobox só pra ter a aparência (com a seta); "readonly" impede digitar
        self.combo = ttk.Combobox(self, textvariable=self.texto, state="readonly", width=width)
        self.combo.pack()  # coloca o campo dentro do Frame
        self.combo.bind("<Button-1>", self._abrir)  # clique do mouse abre a nossa lista (em vez da lista nativa)
        for tecla in ("<Down>", "<space>", "<Return>", "<F4>"):  # teclas que também abrem, pra quem usa teclado
            self.combo.bind(tecla, self._abrir)

    def _abrir(self, evento=None):
        if self._popup is not None or not self.itens:  # já está aberta, ou não há opções: não faz nada
            return "break"  # "break" impede o comportamento padrão da combobox
        popup = tk.Toplevel(self)  # janelinha flutuante que vai conter a lista
        popup.overrideredirect(True)  # remove a barra de título e as bordas do Windows
        self._popup = popup  # guarda a referência pra poder fechar depois
        quadro = ttk.Frame(popup, relief="solid", borderwidth=1)  # moldura com borda fina
        quadro.pack(fill="both", expand=True)
        # lista de seleção múltipla: cada clique marca/desmarca um nome; mostra até 8 linhas e rola o resto
        lista = tk.Listbox(quadro, selectmode="multiple", height=min(8, len(self.itens)),
                           width=self.width, exportselection=False, activestyle="none")
        barra = ttk.Scrollbar(quadro, orient="vertical", command=lista.yview)  # barra de rolagem
        lista.configure(yscrollcommand=barra.set)  # liga a lista à barra
        lista.pack(side="left", fill="both", expand=True)
        barra.pack(side="left", fill="y")
        for texto in self.itens:  # preenche a lista com todas as opções
            lista.insert(tk.END, texto)
        for indice in self.marcados:  # re-marca o que já estava selecionado
            lista.selection_set(indice)
        self._lista_popup = lista  # guarda o Listbox pra ler a seleção ao fechar
        popup.update_idletasks()  # deixa o Tk calcular o tamanho da janelinha
        x = self.combo.winfo_rootx()  # posição X do campo na tela
        y = self.combo.winfo_rooty() + self.combo.winfo_height()  # logo abaixo do campo
        popup.geometry(f"+{x}+{y}")  # posiciona a lista colada embaixo do campo

        def clique_fora(e):
            # confere se o clique (em coordenadas da tela) caiu fora da janelinha
            dentro = (popup.winfo_rootx() <= e.x_root <= popup.winfo_rootx() + popup.winfo_width()
                      and popup.winfo_rooty() <= e.y_root <= popup.winfo_rooty() + popup.winfo_height())
            if not dentro:  # clicou fora: fecha e guarda a seleção
                self._fechar()

        popup.bind("<Button-1>", clique_fora, add="+")  # monitora cliques (add="+" não atrapalha a seleção)
        popup.bind("<Escape>", lambda e: self._fechar())  # Esc também fecha
        popup.wait_visibility()  # espera a janelinha aparecer (necessário antes do grab)
        popup.grab_set()  # captura todos os cliques: assim dá pra detectar o clique fora
        lista.focus_set()  # foco na lista pro teclado funcionar
        return "break"

    def _fechar(self):
        if self._popup is None:  # já está fechada
            return
        self.marcados = set(self._lista_popup.curselection())  # guarda o que o usuário marcou
        self._popup.destroy()  # fecha a janelinha (e libera o grab)
        self._popup = None
        self._lista_popup = None
        self._atualizar_texto()  # atualiza o resumo mostrado no campo

    def _atualizar_texto(self):
        if not self.marcados:  # ninguém marcado
            self.texto.set("Nenhum")
            return
        # tira o "id - " do começo de cada texto e junta os nomes na ordem da lista
        # os itens agora já são só nomes, então usa o texto direto (sem cortar nada)
        nomes = [self.itens[i] for i in sorted(self.marcados)]
        self.texto.set(f"{len(nomes)}: " + "; ".join(nomes))  # ex.: "2: Albérico; Aurenice"

    # --- métodos com os mesmos nomes do Listbox, pra o resto do código funcionar sem mudanças ---
    def delete(self, *_):
        self.itens = []  # apaga todas as opções
        self.marcados = set()  # e as marcações
        self._atualizar_texto()

    def insert(self, _posicao, texto):
        self.itens.append(texto)  # adiciona uma opção no fim (o 1º argumento, tk.END, é ignorado)

    def selection_clear(self, *_):
        self.marcados = set()  # desmarca tudo
        self._atualizar_texto()

    def selection_set(self, indice):
        self.marcados.add(indice)  # marca a opção de posição "indice"
        self._atualizar_texto()

    def curselection(self):
        return tuple(sorted(self.marcados))  # índices marcados, no mesmo formato do Listbox


class AbaPessoas(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app  # referência da App, pra ler/escrever em app.pessoas
        self.app.pessoas = buscar_todas_pessoas()  # NOVO: carrega do banco ao abrir a aba
        self.id_em_edicao = None  # guarda o id da pessoa sendo editada (None = modo "adicionar nova")

        self._montar_formulario()
        self._montar_lista()
        self._montar_botoes()
        self._atualizar_lista()  # NOVO: popula a Treeview com os dados já carregados do banco
        # NOVO: pressionar Enter aciona o mesmo comando do botão Adicionar
        self.app.bind("<Return>", lambda event: self._adicionar_ou_atualizar() if self.winfo_ismapped() else None)  # só age se a aba Pessoas estiver visível
        self.app.bind("<Escape>", lambda event: self._cancelar_selecao() if self.winfo_ismapped() else None)  # só age se a aba Pessoas estiver visível

    def _montar_formulario(self):
        frame_form = ttk.LabelFrame(self, text="Cadastro")
        frame_form.pack(fill="x", padx=10, pady=10)

        # --- linha 0: nome + sexo ---
        ttk.Label(frame_form, text="Nome:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.entry_nome = ttk.Entry(frame_form, width=30)
        self.entry_nome.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(frame_form, text="Sexo:").grid(row=0, column=2, sticky="w", padx=5, pady=5)
        self.combo_sexo = ttk.Combobox(frame_form, values=list(OPCOES_SEXO.keys()), state="readonly", width=15)
        self.combo_sexo.grid(row=0, column=3, padx=5, pady=5)
        self.combo_sexo.current(0)

        # --- linha 1: privilégio ---
        ttk.Label(frame_form, text="Privilégio:").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.combo_privilegio = ttk.Combobox(frame_form, values=list(OPCOES_PRIVILEGIO.keys()), state="readonly", width=27)
        self.combo_privilegio.grid(row=1, column=1, padx=5, pady=5)
        self.combo_privilegio.current(0)
        
        ttk.Label(frame_form, text="Idoso:").grid(row=1, column=2, sticky="w", padx=5, pady=5)
        self.combo_idoso = ttk.Combobox(frame_form, values=list(OPCOES_IDADE.keys()), state="readonly", width=15)
        self.combo_idoso.grid(row=1, column=3, padx=5, pady=5)
        self.combo_idoso.current(0)

        # --- linha 2: horários (checkboxes) ---
        ttk.Label(frame_form, text="Horários aceitos:").grid(row=2, column=0, sticky="nw", padx=5, pady=5)
        frame_horarios = ttk.Frame(frame_form)
        frame_horarios.grid(row=2, column=1, columnspan=3, sticky="w", padx=5, pady=5)
        self.vars_horario: dict[Horario, tk.BooleanVar] = {}
        for horario in Horario:
            var = tk.BooleanVar(value=False)
            self.vars_horario[horario] = var
            ttk.Checkbutton(frame_horarios, text=horario.value, variable=var).pack(side="left", padx=5)

        # --- linha 3: locais (checkboxes) ---
        ttk.Label(frame_form, text="Locais aceitos:").grid(row=3, column=0, sticky="nw", padx=5, pady=5)
        frame_locais = ttk.Frame(frame_form)
        frame_locais.grid(row=3, column=1, columnspan=3, sticky="w", padx=5, pady=5)
        self.vars_local: dict[Local, tk.BooleanVar] = {}
        for local in Local:
            var = tk.BooleanVar(value=False)
            self.vars_local[local] = var
            ttk.Checkbutton(frame_locais, text=local.value.title(), variable=var).pack(side="left", padx=5)

        # --- linha 4: dias (checkboxes) ---
        ttk.Label(frame_form, text="Dias aceitos:").grid(row=4, column=0, sticky="nw", padx=5, pady=5)
        frame_dias = ttk.Frame(frame_form)
        frame_dias.grid(row=4, column=1, columnspan=3, sticky="w", padx=5, pady=5)
        self.vars_dia: dict[Dia, tk.BooleanVar] = {}
        for dia in Dia:
            var = tk.BooleanVar(value=False)
            self.vars_dia[dia] = var
            ttk.Checkbutton(frame_dias, text=dia.value.split("-")[0].title(), variable=var).pack(side="left", padx=3)

        # --- linha 5: parceiro obrigatório (rótulo + combobox JUNTOS, na mesma linha) ---
        ttk.Label(frame_form, text="Parceiro obrig.:").grid(row=5, column=0, sticky="w", padx=5, pady=5)
        self.combo_parceiro = ttk.Combobox(frame_form, state="readonly", width=30)
        self.combo_parceiro.grid(row=5, column=1, columnspan=3, sticky="w", padx=5, pady=5)

        # --- linha 6: parceiros opcionais (campo com seta que abre uma lista de seleção múltipla) ---
        ttk.Label(frame_form, text="Parceiros opc.:").grid(row=6, column=0, sticky="w", padx=5, pady=5)
        self.lista_opcionais = ListaSuspensaMultipla(frame_form, width=32)  # sem selectmode/height/exportselection
        self.lista_opcionais.grid(row=6, column=1, columnspan=3, sticky="w", padx=5, pady=5)
        self.ids_opcionais: list[int] = []  # guarda o id da pessoa de cada opção (mesma ordem)

        self._atualizar_opcoes_parceiro()  # preenche as opções do parceiro obrigatório e da lista de opcionais

    def _montar_lista(self):
        frame_lista = ttk.LabelFrame(self, text="Pessoas cadastradas")
        frame_lista.pack(fill="both", expand=True, padx=10, pady=10)

        colunas = ("id", "nome", "sexo", "privilegio", "idoso", "horario", "local", "dia", "parceiro", "opcionais")
        self.tree = ttk.Treeview(frame_lista, columns=colunas, displaycolumns=colunas[1:], show="headings", height=12)
        for col, titulo, largura in [
            ("id", "ID", 140), ("nome", "Nome", 140), ("sexo", "Sexo", 80),
            ("privilegio", "Privilégio", 90), ("idoso", "Idoso", 90), ("horario", "Horário", 80),
            ("local", "Local", 110), ("dia", "Dia", 100), ("parceiro", "Parceiro", 120), ("opcionais", "Parceiros opc.", 180),
        ]:
            self.tree.heading(col, text=titulo)
            self.tree.column(col, width=largura)
            
        self.tree.pack(fill="both", expand=True, side="left")

        # barra de rolagem vertical, caso a lista cresça muito
        scrollbar = ttk.Scrollbar(frame_lista, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

        # ao clicar numa linha, carrega os dados dela de volta no formulário (pra edição)
        self.tree.bind("<<TreeviewSelect>>", self._ao_selecionar_linha)

    def _montar_botoes(self):
        frame_botoes = ttk.Frame(self)
        frame_botoes.pack(fill="x", padx=10, pady=(0, 10))

        ttk.Button(frame_botoes, text="Adicionar/Atualizar", command=self._adicionar_ou_atualizar).pack(side="left", padx=5)
        ttk.Button(frame_botoes, text="Remover selecionado", command=self._remover).pack(side="left", padx=5)
        ttk.Button(frame_botoes, text="Limpar formulário", command=self._limpar_formulario).pack(side="left", padx=5)
        
    def _ler_selecionados(self, vars_dict: dict) -> set | None:
    # lê todas as checkboxes marcadas e monta um set; se nenhuma foi marcada, retorna None ("sem restrição")
        selecionados = {chave for chave, var in vars_dict.items() if var.get()}
        return selecionados if selecionados else None
    
    def _marcar_selecionados(self, vars_dict: dict, valores: set | None):
        # desmarca tudo primeiro, depois marca só o que estiver no conjunto salvo da pessoa
        for var in vars_dict.values():
            var.set(False)
        if valores:
            for valor in valores:
                if valor in vars_dict:
                    vars_dict[valor].set(True)
    
    def _atualizar_opcoes_parceiro(self):
        # ordena por nome antes de montar as listas de opções
        pessoas_ordenadas = sorted(self.app.pessoas, key=lambda p: p.nome.lower())
        # parceiro obrigatório: "Nenhum" + só os nomes (sem o número do ID)
        self.combo_parceiro["values"] = ["Nenhum"] + [p.nome for p in pessoas_ordenadas]
        # ids na MESMA ordem das opções: posição 0 = "Nenhum" (None), depois o id de cada pessoa
        self.ids_parceiro = [None] + [p.id for p in pessoas_ordenadas]
        self.combo_parceiro.current(0)  # começa em "Nenhum"
        # parceiros opcionais: só os nomes, e os ids guardados na mesma ordem pra consulta por posição
        self.lista_opcionais.delete(0, tk.END)
        self.ids_opcionais = [p.id for p in pessoas_ordenadas]
        for p in pessoas_ordenadas:
            self.lista_opcionais.insert(tk.END, p.nome)  # antes era f"{p.id} - {p.nome}"
        
    def _selecionar_proximo(self, id_pessoa):
            # depois de salvar, seleciona a próxima pessoa da lista (ordem alfabética, igual à Treeview)
            pessoas_ordenadas = sorted(self.app.pessoas, key=lambda p: p.nome.lower())
            ids_ordenados = [p.id for p in pessoas_ordenadas]
    
            if id_pessoa not in ids_ordenados:
                self._limpar_formulario()
                return
    
            indice = ids_ordenados.index(id_pessoa)
            # se existir um próximo na lista, vai pra ele; senão (é o último), permanece nele mesmo
            id_proximo = ids_ordenados[indice + 1] if indice + 1 < len(ids_ordenados) else id_pessoa
    
            for item in self.tree.get_children():
                if int(self.tree.item(item)["values"][0]) == id_proximo:
                    self.tree.selection_set(item)
                    self.tree.see(item)  # garante que a linha fique visível, rolando a lista se preciso
                    break
                
    def _cancelar_selecao(self):
        # remove a seleção da lista e limpa/reseta o formulário, sem selecionar nada
        self.tree.selection_remove(self.tree.selection())
        self._limpar_formulario()
        self.focus_set()  # tira o foco de qualquer campo (Entry/Combobox), evitando destaque visual

    def _adicionar_ou_atualizar(self):
        nome = self.entry_nome.get().strip()
        if not nome:
            messagebox.showwarning("Aviso", "O nome não pode ficar em branco.")
            return

        sexo = OPCOES_SEXO[self.combo_sexo.get()]
        privilegio = OPCOES_PRIVILEGIO[self.combo_privilegio.get()]
        idoso = OPCOES_IDADE[self.combo_idoso.get()]
        horarios = self._ler_selecionados(self.vars_horario)  # NOVO: lê as checkboxes marcadas
        locais = self._ler_selecionados(self.vars_local)
        dias = self._ler_selecionados(self.vars_dia)

        indice_parceiro = self.combo_parceiro.current()  # posição escolhida na combobox (0 = "Nenhum")
        # busca o id na lista paralela; posição 0 (ou inválida) significa sem parceiro obrigatório
        parceiro_id = self.ids_parceiro[indice_parceiro] if indice_parceiro > 0 else None

        # NOVO: lê os parceiros opcionais marcados na lista (conjunto de ids; nenhum marcado vira None)
        opcionais = {self.ids_opcionais[i] for i in self.lista_opcionais.curselection()}
        # NOVO: impede que a pessoa seja parceira opcional dela mesma (só dá pra acontecer ao editar, porque ela aparece na lista)
        if self.id_em_edicao is not None and self.id_em_edicao in opcionais:
            messagebox.showwarning("Aviso", "Uma pessoa não pode ser parceira opcional dela mesma.")
            return
        parceiros_opcionais = opcionais if opcionais else None

        if self.id_em_edicao is None:
            nova_pessoa = Pessoa(id=None, nome=nome, sexo=sexo, privilegio=privilegio, idoso=idoso,
                                  horarios=horarios, locais=locais, dias=dias, parceiroId=parceiro_id,
                                  parceirosOpcionais=parceiros_opcionais)  # NOVO: passa os opcionais pra pessoa
            novo_id = inserir_pessoa(nova_pessoa)
            nova_pessoa.id = novo_id
            self.app.pessoas.append(nova_pessoa)
        else:
            for i, p in enumerate(self.app.pessoas):
                if p.id == self.id_em_edicao:
                    pessoa_atualizada = Pessoa(id=self.id_em_edicao, nome=nome, sexo=sexo, privilegio=privilegio, idoso=idoso, horarios=horarios, locais=locais, dias=dias, parceiroId=parceiro_id, parceirosOpcionais=parceiros_opcionais)  # NOVO: passa os opcionais pra pessoa
                    atualizar_pessoa(pessoa_atualizada)
                    self.app.pessoas[i] = pessoa_atualizada
                    break
        # NOVO: recarrega do banco, porque o vínculo opcional é gravado nos dois sentidos (as outras pessoas também mudam)
        self.app.pessoas = buscar_todas_pessoas()
        self._atualizar_lista()
        self._atualizar_opcoes_parceiro()
        id_salvo = novo_id if self.id_em_edicao is None else self.id_em_edicao
        self._selecionar_proximo(id_salvo)

    def _remover(self):
        selecionado = self.tree.selection()  # retorna a(s) linha(s) selecionada(s) na Treeview
        if not selecionado:
            messagebox.showwarning("Aviso", "Selecione uma pessoa na lista para remover.")
            return
        id_selecionado = int(self.tree.item(selecionado[0])["values"][0])  # pega o id da linha (1ª coluna)
        remover_pessoa(id_selecionado)  # NOVO: remove do banco primeiro
        self.app.pessoas = [p for p in self.app.pessoas if p.id != id_selecionado]  # remove da lista
        self._atualizar_lista()
        self._atualizar_opcoes_parceiro()
        self._limpar_formulario()

    def _ao_selecionar_linha(self, evento):
        selecionado = self.tree.selection()
        if not selecionado:
            return
        id_selecionado = int(self.tree.item(selecionado[0])["values"][0])
        pessoa = next((p for p in self.app.pessoas if p.id == id_selecionado), None)
        if pessoa is None:
            return

        self.id_em_edicao = pessoa.id
        self.entry_nome.delete(0, tk.END)
        self.entry_nome.insert(0, pessoa.nome)
        self.combo_sexo.set(self._chave_por_valor(OPCOES_SEXO, pessoa.sexo))
        self.combo_privilegio.set(self._chave_por_valor(OPCOES_PRIVILEGIO, pessoa.privilegio))
        self.combo_idoso.set(self._chave_por_valor(OPCOES_IDADE, pessoa.idoso))
        self._marcar_selecionados(self.vars_horario, pessoa.horarios)  # NOVO: marca as checkboxes certas
        self._marcar_selecionados(self.vars_local, pessoa.locais)
        self._marcar_selecionados(self.vars_dia, pessoa.dias)
        # seleciona na combobox a posição do parceiro da pessoa (0 = "Nenhum" se não tiver ou não for encontrado)
        if pessoa.parceiroId in self.ids_parceiro:
            self.combo_parceiro.current(self.ids_parceiro.index(pessoa.parceiroId))
        else:
            self.combo_parceiro.current(0)
        # NOVO: marca na lista os parceiros opcionais da pessoa
        self.lista_opcionais.selection_clear(0, tk.END)
        for indice, id_na_lista in enumerate(self.ids_opcionais):
            if pessoa.parceirosOpcionais and id_na_lista in pessoa.parceirosOpcionais:
                self.lista_opcionais.selection_set(indice)

    def _chave_por_valor(self, dicionario: dict, valor):
        # busca reversa: dado o valor do enum, encontra o texto de exibição correspondente no dicionário
        for chave, v in dicionario.items():
            if v == valor:
                return chave
        return list(dicionario.keys())[0]

    def _limpar_formulario(self):
        self.id_em_edicao = None
        self.entry_nome.delete(0, tk.END)
        self.combo_sexo.current(0)
        self.combo_privilegio.current(0)
        self.combo_idoso.current(0)
        for var in self.vars_horario.values():  # NOVO: desmarca todas as checkboxes
            var.set(False)
        for var in self.vars_local.values():
            var.set(False)
        for var in self.vars_dia.values():
            var.set(False)
        self.combo_parceiro.current(0)
        self.lista_opcionais.selection_clear(0, tk.END)  # NOVO: desmarca todos os parceiros opcionais
        self.tree.selection_remove(self.tree.selection())

    def _atualizar_lista(self):
        for linha in self.tree.get_children():
            self.tree.delete(linha)
             # NOVO: ordena por nome antes de popular a Treeview (case-insensitive, ignora maiúsculas/minúsculas)
        pessoas_ordenadas = sorted(self.app.pessoas, key=lambda p: p.nome.lower())
        for p in pessoas_ordenadas:
            nome_parceiro = "-"
            if p.parceiroId is not None:
                parceiro = next((x for x in self.app.pessoas if x.id == p.parceiroId), None)
                nome_parceiro = parceiro.nome if parceiro else "-"
            # NOVO: junta os nomes dos parceiros opcionais (em ordem alfabética), ou "-" se não tiver nenhum
            nomes_opcionais = sorted(x.nome for x in self.app.pessoas if p.parceirosOpcionais and x.id in p.parceirosOpcionais)
            texto_opcionais = ", ".join(nomes_opcionais) if nomes_opcionais else "-"
            # junta os vários horários/locais/dias marcados numa string separada por vírgula, só pra exibição
            texto_horarios = ", ".join(h.value for h in p.horarios) if p.horarios else "Todos"
            texto_locais = ", ".join(l.value.title() for l in p.locais) if p.locais else "Todos"
            texto_dias = ", ".join(d.value.title() for d in p.dias) if p.dias else "Todos"
            self.tree.insert("", "end", values=(
                p.id, p.nome, p.sexo.value.title(), p.privilegio.value.title(), p.idoso.value.title(),
                texto_horarios, texto_locais, texto_dias, nome_parceiro, texto_opcionais,
            ))