import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from validacao import carregar_escala_do_arquivo, validar_escala


class AbaVerificar(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app  # referência da App, pra acessar app.pessoas (cadastro atual)

        self._montar_controles()
        self._montar_resultado()

    def _montar_controles(self):
        frame_controles = ttk.LabelFrame(self, text="Verificar planilha exportada")
        frame_controles.pack(fill="x", padx=10, pady=10)

        ttk.Label(frame_controles, text="Escolha o arquivo .xlsx já editado manualmente e clique em Verificar.").pack(
            anchor="w", padx=10, pady=(10, 5)
        )

        frame_arquivo = ttk.Frame(frame_controles)
        frame_arquivo.pack(fill="x", padx=10, pady=(0, 10))

        # campo somente-leitura que mostra o caminho do arquivo escolhido
        self.entry_caminho = ttk.Entry(frame_arquivo, width=60, state="readonly")
        self.entry_caminho.pack(side="left", padx=(0, 10))

        ttk.Button(frame_arquivo, text="Escolher arquivo...", command=self._escolher_arquivo).pack(side="left")

        ttk.Button(frame_controles, text="Verificar", command=self._verificar).pack(anchor="w", padx=10, pady=(0, 10))

    def _montar_resultado(self):
        frame_resultado = ttk.LabelFrame(self, text="Resultado da verificação")
        frame_resultado.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.label_resumo = ttk.Label(frame_resultado, text="", font=("", 10, "bold"))
        self.label_resumo.pack(anchor="w", padx=10, pady=(10, 5))

        # Listbox mostra cada problema (ou aviso) numa linha separada, com barra de rolagem
        frame_lista = ttk.Frame(frame_resultado)
        frame_lista.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.lista_problemas = tk.Listbox(frame_lista)
        self.lista_problemas.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(frame_lista, orient="vertical", command=self.lista_problemas.yview)
        self.lista_problemas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

    def _escolher_arquivo(self):
        # abre a janela nativa do Windows pra escolher um arquivo .xlsx existente
        caminho = filedialog.askopenfilename(
            title="Escolha a planilha exportada",
            filetypes=[("Arquivo Excel", "*.xlsx")],
        )
        if not caminho:  # usuário clicou em "Cancelar"
            return

        # como o Entry está com state="readonly", precisa destravar, escrever, e travar de novo
        self.entry_caminho.configure(state="normal")
        self.entry_caminho.delete(0, tk.END)
        self.entry_caminho.insert(0, caminho)
        self.entry_caminho.configure(state="readonly")

    def _verificar(self):
        caminho = self.entry_caminho.get().strip()
        if not caminho:
            messagebox.showwarning("Aviso", "Escolha um arquivo .xlsx primeiro.")
            return

        if not self.app.pessoas:
            messagebox.showwarning("Aviso", "Nenhuma pessoa cadastrada — abra a aba 'Pessoas' primeiro.")
            return

        try:
            # lê o arquivo e reconstrói a escala no formato usado pelo resto do programa
            escala, avisos_leitura = carregar_escala_do_arquivo(caminho, self.app.pessoas)
        except Exception as erro:
            # protege contra arquivo corrompido, aba "Escala" não encontrada, formato inesperado, etc.
            messagebox.showerror("Erro ao ler arquivo", str(erro))
            return

        # roda as regras contra a escala carregada
        problemas_regras = validar_escala(escala)

        # limpa a lista da tela antes de popular com o resultado novo
        self.lista_problemas.delete(0, tk.END)

        total_avisos = len(avisos_leitura)
        total_problemas = len(problemas_regras)

        if total_avisos == 0 and total_problemas == 0:
            self.label_resumo.config(text="✅ Nenhum problema encontrado — planilha está de acordo com as regras.")
        else:
            self.label_resumo.config(
                text=f"⚠️ {total_avisos} aviso(s) de leitura e {total_problemas} problema(s) de regra encontrados."
            )

        # mostra primeiro os avisos de leitura (nomes não reconhecidos etc.), depois os problemas de regra
        if avisos_leitura:
            self.lista_problemas.insert(tk.END, "── AVISOS DE LEITURA ──")
            for aviso in avisos_leitura:
                self.lista_problemas.insert(tk.END, f"  {aviso}")

        if problemas_regras:
            self.lista_problemas.insert(tk.END, "── PROBLEMAS DE REGRA ──")
            for problema in problemas_regras:
                self.lista_problemas.insert(tk.END, f"  {problema}")