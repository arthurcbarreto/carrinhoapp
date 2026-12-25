import tkinter as tk
from pathlib import Path  # NOVO: pra lidar com caminhos de pasta/arquivo
from tkinter import ttk, messagebox, filedialog  # NOVO: filedialog abre as janelas de escolher pasta/arquivo

import salvar  # NOVO: funções de salvar/abrir escala e preferências

from gerador import gerar_escala  # motor de geração já pronto
from classes import Local
from consulta import candidatos_para_slot  # NOVO: reaproveita a lógica da consulta pra validar trocas


# --- mapeamento de exibição pros locais, igual fizemos na aba Pessoas ---
OPCOES_LOCAL = {"Luiz Tarquinio": Local.LUIZ_TARQUINIO, "Bonfim": Local.BONFIM,
                 "Monte Serrat": Local.MONTE_SERRAT, "Boa Viagem": Local.BOA_VIAGEM}

NOMES_MESES = {1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril", 5: "Maio", 6: "Junho",
               7: "Julho", 8: "Agosto", 9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"}


class AbaEscala(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app  # referência da App, pra ler app.pessoas e escrever app.escala_gerada

        self._montar_controles()
        self._montar_indisponiveis()  # NOVO
        self._montar_tabela_resultado()

    def _montar_controles(self):
        frame_controles = ttk.LabelFrame(self, text="Configuração da escala")
        frame_controles.pack(fill="x", padx=10, pady=10)

        # mês
        self.combo_mes = ttk.Combobox(frame_controles, values=list(NOMES_MESES.values()), state="readonly", width=12)
        self.combo_mes.grid(row=0, column=1, padx=5, pady=5)
        mes_salvo = self.app.preferencias.get("mes", 1)  # último mês usado (1 se nunca salvou)
        # só aceita se for um número de 1 a 12; senão cai em Janeiro
        self.combo_mes.current(mes_salvo - 1 if isinstance(mes_salvo, int) and 1 <= mes_salvo <= 12 else 0)
        # sempre que o usuário trocar o mês, grava a preferência
        self.combo_mes.bind("<<ComboboxSelected>>", lambda evento: self._gravar_config())
        
        # ano
        self.entry_ano = ttk.Entry(frame_controles, width=8)
        self.entry_ano.insert(0, str(self.app.preferencias.get("ano", "2026")))  # último ano usado (2026 na primeira vez)
        self.entry_ano.grid(row=0, column=3, padx=5, pady=5)
        # quando o campo perde o foco (usuário clicou em outro lugar), grava a preferência
        self.entry_ano.bind("<FocusOut>", lambda evento: self._gravar_config())

        # --- ordem dos locais: 4 comboboxes, um pra cada posição do rodízio semanal ---
        self.combos_locais = []  # guarda as 4 comboboxes, na ordem em que aparecem na tela
        nomes_locais = list(OPCOES_LOCAL.keys())
        
        ordem_salva = self.app.preferencias.get("ordem_locais", [])  # ordem gravada da última vez (lista de nomes)
        for posicao in range(4):
            ttk.Label(frame_controles, text=f"{posicao + 1}ª semana:").grid(
                row=2, column=posicao, sticky="w", padx=5, pady=5
            )
            combo = ttk.Combobox(frame_controles, values=nomes_locais, state="readonly", width=15)
            combo.grid(row=3, column=posicao, padx=5, pady=5)
            combo.current(posicao % len(nomes_locais))  # ordem padrão (usada se não houver nada salvo)
            # se há um nome salvo pra essa posição e ele ainda é um local válido, usa ele no lugar do padrão
            if posicao < len(ordem_salva) and ordem_salva[posicao] in nomes_locais:
                combo.set(ordem_salva[posicao])
            # sempre que trocar o local dessa posição, grava a preferência
            combo.bind("<<ComboboxSelected>>", lambda evento: self._gravar_config())
            self.combos_locais.append(combo)

        # --- botão gerar ---
        ttk.Button(frame_controles, text="Gerar Escala", command=self._gerar).grid(
            row=4, column=0, columnspan=4, pady=15
        )
        
    def _montar_indisponiveis(self):          
        frame_indisp = ttk.LabelFrame(self, text="Pessoas indisponíveis neste mês (opcional)")
        frame_indisp.pack(fill="x", padx=10, pady=(0, 10))
        
        # Área rolável que vai conter os checkboxes
        container = ttk.Frame(frame_indisp)
        container.pack(fill="x", padx=5, pady=5)
        
        self.canvas_indisp = tk.Canvas(container, height=120, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas_indisp.yview)
        self.canvas_indisp.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y")
        self.canvas_indisp.pack(side="left", fill="x", expand=True)
        
        self.frame_checks = ttk.Frame(self.canvas_indisp)
        self.canvas_indisp.create_window((0, 0), window=self.frame_checks, anchor="nw")
        self.frame_checks.bind(
            "<Configure>", lambda e: self.canvas_indisp.configure(scrollregion=self.canvas_indisp.bbox("all"))
    )

        # nome da pessoa -> BooleanVar (marcado = indisponível)
        self.vars_indisponiveis = {}

        ttk.Button(frame_indisp, text="Atualizar lista de pessoas",
               command=self._popular_lista_indisponiveis).pack(anchor="w", padx=5, pady=(0, 5))

        self._popular_lista_indisponiveis()  # carrega a lista assim que a aba é criada

    def _popular_lista_indisponiveis(self):
        if self.vars_indisponiveis:  # já existem checkboxes na tela: preserva o que está marcado agora
            marcados = {pid for pid, var in self.vars_indisponiveis.items() if var.get()}
        else:  # primeira montagem (app acabou de abrir): usa os ids gravados na sessão anterior
            marcados = set(self.app.preferencias.get("ids_indisponiveis", []))
                  
        for widget in self.frame_checks.winfo_children():
            widget.destroy()
        self.vars_indisponiveis = {}

        # ordena por nome antes de popular
        pessoas_ordenadas = sorted(self.app.pessoas, key=lambda p: p.nome.lower())
        for p in pessoas_ordenadas:
            var = tk.BooleanVar(value=(p.id in marcados))
            ttk.Checkbutton(self.frame_checks, text=p.nome, variable=var,
                command=self._sincronizar_indisponiveis).pack(anchor="w")  # NOVO: command
            self.vars_indisponiveis[p.id] = var  # guarda a variável (sem isso ela é descartada e o checkbox fica "preto")
        
        self._sincronizar_indisponiveis()  # NOVO: publica o estado atual dos checkboxes

    def _obter_ids_indisponiveis(self) -> set[int]:
    
        # lê quais checkboxes estão marcados e devolve os ids das pessoas
        return {pid for pid, var in self.vars_indisponiveis.items() if var.get()}
    
    def _sincronizar_indisponiveis(self):
        # publica em app.ids_indisponiveis quem está marcado (aba Consulta e edição enxergam o mesmo dado)
        self.app.ids_indisponiveis = self._obter_ids_indisponiveis()
        self._gravar_config()  # NOVO: e já grava no disco, pra sobreviver ao fechamento do app

    def _gravar_config(self):
        prefs = self.app.preferencias  # dict de preferências compartilhado
        prefs["ids_indisponiveis"] = sorted(self._obter_ids_indisponiveis())  # ids marcados como indisponíveis
        prefs["mes"] = self.combo_mes.current() + 1  # mês selecionado (1-12)
        prefs["ano"] = self.entry_ano.get().strip()  # ano digitado (texto, sem espaços)
        prefs["ordem_locais"] = [combo.get() for combo in self.combos_locais]  # nomes dos 4 locais, na ordem
        salvar.salvar_config(prefs)  # grava em %APPDATA%\Carrinho\config.json

    def _montar_tabela_resultado(self):
        frame_resultado = ttk.LabelFrame(self, text="Escala gerada")
        frame_resultado.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # NOVO: barra de botões acima da tabela pra editar a linha selecionada
        barra_edicao = ttk.Frame(frame_resultado)
        barra_edicao.pack(fill="x", padx=5, pady=5)
        ttk.Button(barra_edicao, text="Trocar Pessoa 1",
                   command=lambda: self._editar_designacao("p1")).pack(side="left", padx=(0, 5))
        ttk.Button(barra_edicao, text="Trocar Pessoa 2",
                   command=lambda: self._editar_designacao("p2")).pack(side="left")
        # NOVO: esvazia as duas vagas da linha selecionada (pra depois consultar quem pode entrar)
        ttk.Button(barra_edicao, text="Limpar dupla",
                   command=self._limpar_designacao).pack(side="left", padx=(15, 0))
        
        # NOVO: segunda barra de botões, dedicada a salvar/abrir arquivos
        barra_arquivo = ttk.Frame(frame_resultado)
        barra_arquivo.pack(fill="x", padx=5, pady=(0, 5))
        ttk.Button(barra_arquivo, text="Salvar escala (Ctrl+S)",
                   command=self.salvar_escala).pack(side="left", padx=(0, 5))  # sobrescreve o arquivo do mês
        ttk.Button(barra_arquivo, text="Salvar como...",
                   command=self.salvar_como).pack(side="left", padx=(0, 5))  # escolhe nome/local manualmente
        ttk.Button(barra_arquivo, text="Abrir escala salva...",
                   command=self.abrir_escala).pack(side="left", padx=(0, 5))  # reabre uma escala anterior
        ttk.Button(barra_arquivo, text="Pasta de salvamento...",
                   command=lambda: self._pasta_salvamento(forcar=True)).pack(side="left")  # troca a pasta padrão
        self.lbl_pasta = ttk.Label(barra_arquivo, text=self._texto_pasta())  # mostra qual pasta está em uso
        self.lbl_pasta.pack(side="left", padx=10)        

        colunas = ("data", "dia", "horario", "local", "p1", "p2")
        self.tree = ttk.Treeview(frame_resultado, columns=colunas, show="headings", height=15)
        for col, titulo, largura in [
            ("data", "Data", 90), ("dia", "Dia", 110), ("horario", "Horário", 70),
            ("local", "Local", 110), ("p1", "Pessoa 1", 130), ("p2", "Pessoa 2", 130),
        ]:
            self.tree.heading(col, text=titulo)
            self.tree.column(col, width=largura)
        self.tree.pack(fill="both", expand=True, side="left")

        scrollbar = ttk.Scrollbar(frame_resultado, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

    def _gerar(self):
        # validação básica: precisa de pelo menos 2 pessoas cadastradas pra formar qualquer dupla
        if len(self.app.pessoas) < 2:
            messagebox.showwarning("Aviso", "Cadastre pelo menos 2 pessoas antes de gerar a escala.")
            return

        # validação do ano: precisa ser um número válido
        try:
            ano = int(self.entry_ano.get())
        except ValueError:
            messagebox.showerror("Erro", "O ano precisa ser um número válido (ex: 2026).")
            return

        # mês: converte o índice selecionado no combobox (0-based) pro número real do mês (1-12)
        mes = self.combo_mes.current() + 1

        # monta a lista de locais na ordem escolhida pelo usuário nas 4 comboboxes
        ordem_locais = [OPCOES_LOCAL[combo.get()] for combo in self.combos_locais]
        
        ids_indisponiveis = self._obter_ids_indisponiveis()
        pessoas_disponiveis = [p for p in self.app.pessoas if p.id not in ids_indisponiveis]

        if len(pessoas_disponiveis) < 2:
            messagebox.showwarning("Aviso", "Poucas pessoas disponíveis depois de excluir as indisponíveis.")
            return

        try:
            escala = gerar_escala(pessoas_disponiveis, ano=ano, mes=mes, locais=ordem_locais)  # usa a lista filtrada
        except Exception as erro:
            messagebox.showerror("Erro ao gerar escala", str(erro))
            return

        self.app.escala_gerada = escala  # guarda a escala nova em memória
        self.app.ano_gerado = ano
        self.app.mes_gerado = mes
        self.app.arquivo_atual = None  # escala nova ainda não tem arquivo associado
        self.app.escala_alterada = True  # tem conteúdo não salvo
        self._gravar_config()  # grava mês/ano/ordem dos locais usados nesta geração

        self._atualizar_tabela(escala)
        messagebox.showinfo("Sucesso", "Escala gerada com sucesso! Use 'Salvar escala' pra guardá-la.")

    def _atualizar_tabela(self, escala: list[dict]):
        # limpa a tabela inteira antes de recarregar com o novo resultado
        for linha in self.tree.get_children():
            self.tree.delete(linha)

        for indice, item in enumerate(escala):  # NOVO: enumerate pra usar o índice como iid da linha
            nome1 = item["p1"].nome if item["p1"] else "—"
            nome2 = item["p2"].nome if item["p2"] else "—"
            self.tree.insert("", "end", iid=str(indice), values=(   # NOVO: iid = posição na lista da escala
                item["data"].strftime("%d/%m/%Y"),
                item["dia"].value.title(),
                item["horario"].value,
                item["local"].value.title(),
                nome1,
                nome2,
            ))
            
    def _editar_designacao(self, posicao: str):
        # NOVO: troca a pessoa 1 ("p1") ou a pessoa 2 ("p2") da linha selecionada.
        # oferece os candidatos válidos E, separados, os que só servem em último caso (dois publicadores)
        selecao = self.tree.selection()
        if not selecao:
            messagebox.showwarning("Aviso", "Selecione uma linha da escala primeiro.")
            return

        item = self.app.escala_gerada[int(selecao[0])]  # o iid da linha é o índice na escala
        outra = "p2" if posicao == "p1" else "p1"       # a posição que NÃO está sendo trocada
        pessoa_que_fica = item.get(outra)               # essa pessoa vira o "parceiro fixo" da consulta
        atual = item.get(posicao)

        resultado = candidatos_para_slot(
            escala=self.app.escala_gerada,
            pessoas=self.app.pessoas,
            data_alvo=item["data"],
            horario_alvo=item["horario"],
            local_alvo=item["local"],
            parceiro_fixo_id=pessoa_que_fica.id if pessoa_que_fica else None,
            ids_indisponiveis=self._obter_ids_indisponiveis(),
        )
        if "erro" in resultado:
            messagebox.showerror("Erro", resultado["erro"])
            return

        candidatos = sorted(resultado["candidatos"], key=lambda p: p.nome.lower())
        # NOVO: quem só serve pela exceção de último caso (vem vazio se não há parceiro fixo)
        ultimo_caso = sorted(resultado.get("candidatos_ultimo_caso", []), key=lambda p: p.nome.lower())
        if not candidatos and not ultimo_caso:
            messagebox.showinfo("Sem candidatos", "Ninguém pode ocupar essa vaga, nem em último caso.")
            return

        por_id = {p.id: p for p in candidatos + ultimo_caso}  # busca rápida da pessoa escolhida pelo id

        janela = tk.Toplevel(self)
        janela.title("Trocar designação")
        janela.transient(self.winfo_toplevel())  # fica sobre a janela principal
        janela.grab_set()                        # bloqueia a janela principal até fechar esta
        janela.resizable(False, False)
        janela.bind("<Escape>", lambda e: janela.destroy())  # Esc fecha sem trocar

        quadro = ttk.Frame(janela, padding=12)   # moldura com margem interna pra não colar nas bordas
        quadro.pack(fill="both", expand=True)

        # cabeçalho: qual vaga está sendo trocada, quem sai e quem continua
        nome_atual = atual.nome if atual else "ninguém"
        ttk.Label(
            quadro,
            text=f"{item['data'].strftime('%d/%m/%Y')} - {item['horario'].value} - {item['local'].value.title()}",
            font=("", 10, "bold"),
        ).pack(anchor="w")
        ttk.Label(quadro, text=f"Substituir: {nome_atual}").pack(anchor="w")
        if pessoa_que_fica:
            ttk.Label(quadro, text=f"Continua na vaga: {pessoa_que_fica.nome}").pack(anchor="w", pady=(0, 8))
        else:
            ttk.Label(quadro, text="").pack(anchor="w")

        # lista em árvore: dois grupos (válidos / só em último caso), cada pessoa com sexo e privilégio
        quadro_lista = ttk.Frame(quadro)
        quadro_lista.pack(fill="both", expand=True)
        arvore = ttk.Treeview(quadro_lista, columns=("sexo", "privilegio"), show="tree headings",
                               height=12, selectmode="browse")
        arvore.heading("#0", text="Nome")
        arvore.heading("sexo", text="Sexo")
        arvore.heading("privilegio", text="Privilégio")
        arvore.column("#0", width=240)
        arvore.column("sexo", width=90, anchor="center")
        arvore.column("privilegio", width=100, anchor="center")
        barra = ttk.Scrollbar(quadro_lista, orient="vertical", command=arvore.yview)
        arvore.configure(yscrollcommand=barra.set)
        arvore.pack(side="left", fill="both", expand=True)
        barra.pack(side="left", fill="y")

        def preencher_grupo(titulo, pessoas, grupo_id):
            # cria a linha-título do grupo e, dentro dela, uma linha por pessoa (iid = "p" + id da pessoa)
            if not pessoas:
                return
            arvore.insert("", "end", iid=grupo_id, text=titulo, open=True)
            for p in pessoas:
                arvore.insert(grupo_id, "end", iid=f"p{p.id}", text=p.nome,
                               values=(p.sexo.value.title(), p.privilegio.value.title()))  # inicial maiúscula: Feminino, Pioneiro

        preencher_grupo(f"Válidos ({len(candidatos)})", candidatos, "g_normal")
        preencher_grupo(f"Só em último caso - dois publicadores ({len(ultimo_caso)})", ultimo_caso, "g_ultimo")

        def confirmar():
            sel = arvore.selection()
            if not sel or not sel[0].startswith("p"):   # linha-título de grupo não é uma pessoa
                return
            nova_id = int(sel[0][1:])                    # tira o "p" e fica com o id
            item[posicao] = por_id[nova_id]              # altera a escala em memória
            self.app.escala_alterada = True              # a troca de pessoa ainda não foi pro arquivo
            self._atualizar_tabela(self.app.escala_gerada)  # redesenha a tabela com a troca
            self.tree.selection_set(selecao[0])             # mantém a mesma linha selecionada
            janela.destroy()

        rodape = ttk.Frame(quadro)
        rodape.pack(fill="x", pady=(10, 0))
        botao = ttk.Button(rodape, text="Confirmar", state="disabled", command=confirmar)
        ttk.Button(rodape, text="Cancelar", command=janela.destroy).pack(side="right", padx=(6, 0))
        botao.pack(side="right")

        def ao_selecionar(_evento=None):
            # só habilita o botão quando uma PESSOA está selecionada (não o título do grupo)
            sel = arvore.selection()
            botao.config(state="normal" if sel and sel[0].startswith("p") else "disabled")

        def ao_duplo_clique(_evento):
            if str(botao["state"]) == "normal":   # duplo clique numa pessoa confirma direto
                confirmar()

        arvore.bind("<<TreeviewSelect>>", ao_selecionar)
        arvore.bind("<Double-1>", ao_duplo_clique)

        # já deixa o primeiro candidato VÁLIDO marcado (nunca pré-marca alguém de último caso)
        if candidatos:
            primeiro = f"p{candidatos[0].id}"
            arvore.selection_set(primeiro)
            arvore.focus(primeiro)
            arvore.see(primeiro)

        # centraliza a janelinha sobre a janela principal
        janela.update_idletasks()
        pai = self.winfo_toplevel()
        x = pai.winfo_rootx() + (pai.winfo_width() - janela.winfo_width()) // 2
        y = pai.winfo_rooty() + (pai.winfo_height() - janela.winfo_height()) // 3
        janela.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        
    def _limpar_designacao(self):
        # NOVO: remove as duas pessoas da linha selecionada, deixando a vaga livre
        selecao = self.tree.selection()
        if not selecao:
            messagebox.showwarning("Aviso", "Selecione uma linha da escala primeiro.")
            return

        item = self.app.escala_gerada[int(selecao[0])]  # o iid da linha é o índice na escala
        nome1 = item["p1"].nome if item["p1"] else "ninguém"
        nome2 = item["p2"].nome if item["p2"] else "ninguém"

        # confirmação antes de apagar, pra evitar clique acidental
        if not messagebox.askyesno("Limpar dupla", f"Remover {nome1} e {nome2} desta vaga?"):
            return

        item["p1"] = None  # vaga 1 livre
        item["p2"] = None  # vaga 2 livre
        self.app.escala_alterada = True  # a limpeza ainda não foi pro arquivo
        self._atualizar_tabela(self.app.escala_gerada)  # redesenha a tabela (vagas vazias aparecem como "—")
        self.tree.selection_set(selecao[0])             # mantém a mesma linha selecionada
        
    def _texto_pasta(self) -> str:
        pasta = self.app.preferencias.get("pasta_salvamento")  # pasta gravada nas preferências (ou None)
        return f"Pasta: {pasta}" if pasta else "Pasta: (ainda não definida)"  # texto exibido ao lado dos botões

    def _pasta_valida(self) -> str:
        pasta = self.app.preferencias.get("pasta_salvamento")  # pasta gravada
        # devolve a pasta só se ela ainda existir no disco; senão "" (o diálogo usa o local padrão do Windows)
        return pasta if pasta and Path(pasta).is_dir() else ""

    def _pasta_salvamento(self, forcar=False):
        pasta = self._pasta_valida()  # pasta atual (vazia se não definida ou apagada)
        if forcar or not pasta:  # pede nova pasta se o usuário clicou no botão OU se não há pasta válida
            pasta = filedialog.askdirectory(title="Escolha a pasta onde as escalas serão salvas",
                                            initialdir=pasta or "")  # abre já na pasta atual, se houver
            if not pasta:  # usuário cancelou
                return None
            self.app.preferencias["pasta_salvamento"] = pasta  # lembra a escolha
            self._gravar_config()  # grava no disco
            self.lbl_pasta.config(text=self._texto_pasta())  # atualiza o texto na tela
        return Path(pasta)  # devolve a pasta como Path

    def _gravar_escala_em(self, caminho: Path, silencioso=False) -> bool:
        try:
            # grava a escala atual no caminho indicado (com temporário + .bak)
            salvar.salvar_escala(caminho, self.app.escala_gerada, self.app.ano_gerado, self.app.mes_gerado)
        except OSError as erro:  # pasta sem permissão, disco cheio, pasta apagada etc.
            messagebox.showerror("Erro ao salvar", f"Não foi possível salvar:\n{erro}")
            return False
        self.app.arquivo_atual = caminho  # agora a escala atual está ligada a esse arquivo
        self.app.escala_alterada = False  # nada pendente de salvamento
        if not silencioso:  # ao fechar o app não precisa mostrar o "sucesso"
            messagebox.showinfo("Salvo", f"Escala salva em:\n{caminho}")
        return True

    def salvar_escala(self, silencioso=False) -> bool:
        if not self.app.escala_gerada:  # nada pra salvar
            messagebox.showwarning("Aviso", "Não há escala gerada para salvar.")
            return False
        pasta = self._pasta_salvamento()  # pergunta a pasta só na primeira vez
        if pasta is None:  # usuário cancelou a escolha da pasta
            return False
        # nome automático baseado no mês/ano da escala (ex.: escala_2026-11.json)
        caminho = pasta / salvar.nome_arquivo(self.app.ano_gerado, self.app.mes_gerado)
        # proteção: já existe arquivo desse mês e NÃO é o que está aberto agora (ex.: gerou outra escala do mesmo mês)
        if caminho.exists() and self.app.arquivo_atual != caminho:
            if not messagebox.askyesno("Substituir?", f"Já existe uma escala salva para este mês:\n{caminho.name}\n\n"
                                       "Deseja substituí-la? (a versão anterior ficará num arquivo .bak)"):
                return False
        return self._gravar_escala_em(caminho, silencioso)  # grava de fato

    def salvar_como(self) -> bool:
        if not self.app.escala_gerada:  # nada pra salvar
            messagebox.showwarning("Aviso", "Não há escala gerada para salvar.")
            return False
        caminho = filedialog.asksaveasfilename(
            title="Salvar escala como",
            defaultextension=".json",
            filetypes=[("Escala salva", "*.json")],
            initialdir=self._pasta_valida(),  # abre na pasta padrão
            initialfile=salvar.nome_arquivo(self.app.ano_gerado, self.app.mes_gerado),  # nome sugerido
        )
        if not caminho:  # usuário cancelou
            return False
        return self._gravar_escala_em(Path(caminho))  # o Windows já pergunta se quer sobrescrever

    def abrir_escala(self):
        # evita perder trabalho: avisa se a escala atual tem mudanças não salvas
        if self.app.escala_gerada and self.app.escala_alterada:
            if not messagebox.askyesno("Abrir escala", "A escala atual tem alterações não salvas.\n"
                                       "Abrir outra mesmo assim?"):
                return
        caminho = filedialog.askopenfilename(
            title="Abrir escala salva",
            filetypes=[("Escala salva", "*.json")],
            initialdir=self._pasta_valida(),  # abre na pasta de salvamento
        )
        if not caminho:  # usuário cancelou
            return
        try:
            # lê o arquivo e reconstrói a escala usando o cadastro ATUAL de pessoas
            escala, ano, mes, ausentes = salvar.carregar_escala(caminho, self.app.pessoas)
        except (OSError, ValueError, KeyError, TypeError) as erro:  # arquivo ilegível ou em formato inesperado
            messagebox.showerror("Erro ao abrir", f"Não foi possível ler o arquivo:\n{erro}")
            return

        self.app.escala_gerada = escala  # a escala aberta vira a escala atual
        self.app.ano_gerado = ano
        self.app.mes_gerado = mes
        self.app.arquivo_atual = Path(caminho)  # Salvar passa a sobrescrever este mesmo arquivo
        self.app.escala_alterada = False  # acabou de abrir, nada pendente

        self.combo_mes.current(mes - 1)  # ajusta o combobox pro mês da escala aberta
        self.entry_ano.delete(0, "end")  # limpa o campo do ano
        self.entry_ano.insert(0, str(ano))  # escreve o ano da escala aberta
        self._gravar_config()  # grava mês/ano como preferência
        self._atualizar_tabela(escala)  # mostra a escala na tabela

        if ausentes:  # tinha gente na escala que não está mais no cadastro
            messagebox.showwarning("Pessoas não encontradas",
                                   f"Estes ids estavam na escala mas não existem mais no cadastro: "
                                   f"{', '.join(str(i) for i in ausentes)}.\n"
                                   "As vagas deles aparecem como '—'.")