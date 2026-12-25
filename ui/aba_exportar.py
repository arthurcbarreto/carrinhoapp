import tkinter as tk
from tkinter import ttk, filedialog, messagebox  # filedialog abre a janela "Salvar como", messagebox mostra alertas

from exportar_excel import exportar_escala_excel  # a função de exportação que já criamos


class AbaExportar(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app  # referência da App, pra acessar app.escala_gerada e outros dados salvos

        # --- rótulo explicativo ---
        label = ttk.Label(self, text="Exportar a última escala gerada para um arquivo Excel (.xlsx)")
        label.pack(padx=20, pady=20)

        # --- botão que dispara a exportação ---
        botao_exportar = ttk.Button(self, text="Exportar para Excel", command=self.exportar)
        botao_exportar.pack(pady=10)

    def exportar(self):
        # verifica se já existe uma escala gerada guardada no estado compartilhado da App
        if not self.app.escala_gerada:
            messagebox.showwarning("Aviso", "Nenhuma escala foi gerada ainda. Vá até a aba 'Gerar Escala' primeiro.")
            return

        # abre a janela nativa do sistema pra escolher onde salvar o arquivo
        caminho = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Arquivo Excel", "*.xlsx")],
            title="Salvar escala como",
        )

        if not caminho:  # usuário clicou em "Cancelar" na janela de salvar
            return

        try:
            # chama a função de exportação, passando a escala e o mês/ano guardados no estado da App
            exportar_escala_excel(
                self.app.escala_gerada,
                ano=self.app.ano_gerado,
                mes=self.app.mes_gerado,
                caminho_saida=caminho,
                pessoas=self.app.pessoas,  # NOVO: precisa passar a lista completa de pessoas
            )
            messagebox.showinfo("Sucesso", f"Escala exportada com sucesso para:\n{caminho}")
        except Exception as erro:
            # captura qualquer erro inesperado na exportação e mostra pro usuário, em vez de travar o programa
            messagebox.showerror("Erro ao exportar", str(erro))