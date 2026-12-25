from tkinter import ttk, filedialog, messagebox  # widgets, janelas de arquivo e avisos

import salvar  # pra recarregar o config.json depois de importar
from crud import buscar_todas_pessoas  # pra recarregar as pessoas do banco
from dados import exportar_dados, ler_arquivo, resumir, importar_dados  # lógica de import/export
from exportar import exportar_pessoas_excel  # lógica da planilha de pessoas


class AbaDados(ttk.Frame):  # aba "Dados"
    def __init__(self, parent, app):  # monta a aba
        super().__init__(parent)  # inicializa o Frame
        self.app = app  # referência da App
        secoes = [  # título, explicação, texto do botão e função de cada seção
            ("Exportar dados", "Pessoas, indisponíveis, configurações, num único arquivo .json", "Exportar...", self.exportar),
            ("Importar dados", "O banco fica igual ao arquivo: substitui pelo ID, cria os novos e apaga quem não está nele", "Importar...", self.importar),
            ("Planilha de pessoas", "Nome, lugar, dia, horário e parceiro obrigatório de cada pessoa", "Baixar Excel...", self.excel),
        ]
        for titulo, explicacao, botao, funcao in secoes:  # cria as três seções
            quadro = ttk.LabelFrame(self, text=titulo, padding=10)  # caixa com título
            quadro.pack(fill="x", padx=10, pady=10)  # posiciona a caixa
            ttk.Label(quadro, text=explicacao).pack(anchor="w", pady=(0, 8))  # texto explicativo
            ttk.Button(quadro, text=botao, command=funcao).pack(anchor="w")  # botão da ação

    def exportar(self):  # botão Exportar
        caminho = filedialog.asksaveasfilename(title="Exportar dados", defaultextension=".json",
                                               initialfile="dados_carrinho.json",
                                               filetypes=[("Dados do CarrinhoApp", "*.json")])  # pergunta onde salvar
        if not caminho:  # cancelou
            return  # não faz nada
        try:  # tenta exportar
            self.app.aba_escala._gravar_config()  # garante que o config.json está atualizado
            pessoas = exportar_dados(caminho)  # gera o arquivo
        except Exception as erro:  # qualquer falha
            messagebox.showerror("Erro ao exportar", str(erro))  # mostra o motivo
            return  # para aqui
        messagebox.showinfo("Sucesso", f"{pessoas} pessoas exportadas para:\n{caminho}")  # confirma

    def importar(self):  # botão Importar
        if self.app.escala_gerada and self.app.escala_alterada:  # existe escala não salva
            messagebox.showwarning("Aviso", "Salve a escala atual antes de importar.")  # evita perder o trabalho
            return  # para aqui
        caminho = filedialog.askopenfilename(title="Importar dados",
                                             filetypes=[("Dados do CarrinhoApp", "*.json")])  # pergunta qual arquivo
        if not caminho:  # cancelou
            return  # não faz nada
        try:  # tenta ler
            dados = ler_arquivo(caminho)  # lê e valida tudo antes de alterar o banco
        except Exception as erro:  # arquivo inválido
            messagebox.showerror("Arquivo inválido", f"Nada foi alterado.\n\n{erro!r}")  # mostra o motivo
            return  # para aqui
        if not messagebox.askyesno("Confirmar importação", resumir(dados)):  # mostra o resumo e pergunta
            return  # respondeu Não
        
        try:  # tenta importar
            backup = importar_dados(dados)  # grava banco, config
        except Exception as erro:  # falhou
            messagebox.showerror("Erro ao importar", str(erro))  # mostra o motivo
            return  # para aqui
        finally:  # dando certo ou não
            self._recarregar_tela()  # deixa a tela igual ao que está no disco
        messagebox.showinfo("Sucesso", f"Dados importados.\n\nCópia do banco de antes da importação:\n{backup}")  # confirma

    def excel(self):  # botão Baixar Excel
        if not self.app.pessoas:  # banco vazio
            messagebox.showwarning("Aviso", "Não há pessoas cadastradas.")  # avisa
            return  # para aqui
        caminho = filedialog.asksaveasfilename(title="Salvar planilha", defaultextension=".xlsx",
                                               initialfile="pessoas_carrinho.xlsx",
                                               filetypes=[("Arquivo Excel", "*.xlsx")])  # pergunta onde salvar
        if not caminho:  # cancelou
            return  # não faz nada
        try:  # tenta gerar
            exportar_pessoas_excel(self.app.pessoas, caminho)  # cria a planilha
        except PermissionError:  # caso comum: o arquivo está aberto no Excel
            messagebox.showerror("Erro", "Não foi possível salvar. Se o arquivo está aberto no Excel, feche e tente de novo.")  # explica
            return  # para aqui
        except Exception as erro:  # qualquer outra falha
            messagebox.showerror("Erro", str(erro))  # mostra o motivo
            return  # para aqui
        messagebox.showinfo("Sucesso", f"Planilha salva em:\n{caminho}")  # confirma

    def _recarregar_tela(self):  # atualiza todas as abas com os dados novos
        app = self.app  # atalho
        app.pessoas = buscar_todas_pessoas()  # recarrega as pessoas do banco
        app.preferencias = salvar.carregar_config()  # recarrega o config.json
        app.aba_pessoas._limpar_formulario()  # limpa o cadastro
        app.aba_pessoas._atualizar_opcoes_parceiro()  # refaz as listas de parceiros
        app.aba_pessoas._atualizar_lista()  # refaz a tabela de pessoas
        app.aba_consulta._atualizar_opcoes_parceiro_fixo()  # refaz a lista da aba Consulta

        escala = app.aba_escala  # atalho pra aba Gerar Escala
        mes = app.preferencias.get("mes")  # mês importado
        if isinstance(mes, int) and 1 <= mes <= 12:  # só usa se for válido
            escala.combo_mes.current(mes - 1)  # mostra o mês
        if "ano" in app.preferencias:  # se veio um ano
            escala.entry_ano.delete(0, "end")  # limpa o campo
            escala.entry_ano.insert(0, str(app.preferencias["ano"]))  # mostra o ano
        for combo, nome in zip(escala.combos_locais, app.preferencias.get("ordem_locais", [])):  # cada semana
            if nome in combo["values"]:  # só usa se o local existe
                combo.set(nome)  # mostra o local
        app.escala_gerada = []  # tira da memória a escala antiga (ela apontava pras pessoas antigas)
        app.ano_gerado = app.mes_gerado = app.arquivo_atual = None  # zera os dados dessa escala
        app.escala_alterada = False  # nada pendente
        escala._atualizar_tabela([])  # esvazia a tabela da escala
        escala.lbl_pasta.config(text=escala._texto_pasta())  # mostra a pasta em uso
        escala.vars_indisponiveis = {}  # força a lista a ler os indisponíveis do config
        escala._popular_lista_indisponiveis()  # refaz os checkboxes de indisponíveis