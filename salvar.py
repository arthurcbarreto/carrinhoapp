import json  # biblioteca padrão pra ler/gravar arquivos JSON
import os  # usado pra ler variável de ambiente (APPDATA) e pra trocar arquivos de forma atômica
import shutil  # usado pra copiar o arquivo antigo pra .bak antes de sobrescrever
from datetime import date  # usado pra converter texto "2026-11-20" de volta em data
from pathlib import Path  # jeito moderno de lidar com caminhos de arquivo/pasta
import sys  # NOVO: usado pra saber se o app está rodando como .exe ou como script Python

from classes import Horario, Local, Dia  # enums que precisam ser reconstruídos ao abrir o arquivo

# se estiver empacotado como .exe (PyInstaller), usa a pasta do próprio .exe; senão, a pasta do projeto
if getattr(sys, "frozen", False):  # "frozen" só existe quando o app foi empacotado em .exe
    PASTA_CONFIG = Path(sys.executable).parent / "dados"  # pasta "dados" ao lado do .exe
else:
    PASTA_CONFIG = Path(__file__).resolve().parent / "dados"  # pasta "dados" dentro do projeto, ao lado do salvar.py
# arquivo onde ficam as preferências (indisponíveis, último mês, ordem dos locais, pasta de salvamento)
ARQUIVO_CONFIG = PASTA_CONFIG / "config.json"
# número de versão do formato do arquivo; permite mudar o formato no futuro sem quebrar arquivos antigos
VERSAO_ARQUIVO = 1


def _gravar_json_seguro(caminho: Path, dados: dict):
    # cria a pasta de destino (e as pastas-pai) se ainda não existirem
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # nome de um arquivo temporário ao lado do definitivo (ex.: escala_2026-11.json.tmp)
    temporario = caminho.with_name(caminho.name + ".tmp")
    # grava primeiro no temporário: se o app cair aqui, o arquivo original continua intacto
    with open(temporario, "w", encoding="utf-8") as arquivo:
        # ensure_ascii=False mantém acentos legíveis; indent=2 deixa o arquivo organizado pra abrir no Bloco de Notas
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
    # se já existe uma versão anterior, guarda uma cópia de segurança com extensão .bak
    if caminho.exists():
        # copy2 copia o conteúdo preservando data de modificação
        shutil.copy2(caminho, caminho.with_name(caminho.name + ".bak"))
    # troca o temporário pelo definitivo numa única operação (não deixa arquivo pela metade)
    os.replace(temporario, caminho)


def carregar_config() -> dict:
    try:
        # abre o config.json no local fixo
        with open(ARQUIVO_CONFIG, "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)  # converte o texto JSON em dict Python
        # só aceita se o conteúdo for um dict; qualquer outra coisa é tratada como config vazio
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        # arquivo não existe (primeira execução) ou está corrompido: começa com preferências vazias
        return {}


def salvar_config(dados: dict):
    try:
        # grava com a mesma rotina segura usada nas escalas
        _gravar_json_seguro(ARQUIVO_CONFIG, dados)
    except OSError:
        # falhar ao salvar preferência não pode derrubar o app; simplesmente ignora
        pass


def nome_arquivo(ano: int, mes: int) -> str:
    # padrão de nome: escala_2026-11.json (mês com 2 dígitos pra ordenar certinho na pasta)
    return f"escala_{ano}-{mes:02d}.json"


def salvar_escala(caminho: Path, escala: list[dict], ano: int, mes: int):
    linhas = []  # vai guardar cada slot da escala já convertido pra tipos simples (texto/número)
    for item in escala:  # percorre cada slot (data, horário, local, dupla)
        linhas.append({
            "data": item["data"].isoformat(),  # date -> texto "2026-11-20"
            "dia": item["dia"].value,  # enum Dia -> texto (ex.: "sexta-feira")
            "horario": item["horario"].value,  # enum Horario -> texto (ex.: "08-10")
            "local": item["local"].value,  # enum Local -> texto (ex.: "bonfim")
            "p1": item["p1"].id if item["p1"] else None,  # guarda só o id da pessoa 1 (ou None se vaga livre)
            "p2": item["p2"].id if item["p2"] else None,  # guarda só o id da pessoa 2 (ou None se vaga livre)
        })
    # monta o conteúdo final do arquivo, com mês/ano pra reabrir já no lugar certo
    dados = {"versao": VERSAO_ARQUIVO, "ano": ano, "mes": mes, "escala": linhas}
    _gravar_json_seguro(caminho, dados)  # grava de forma segura (temporário + .bak + troca)


def carregar_escala(caminho, pessoas: list):
    # abre o arquivo escolhido e converte o JSON em dict
    with open(caminho, "r", encoding="utf-8") as arquivo:
        dados = json.load(arquivo)

    por_id = {p.id: p for p in pessoas}  # dicionário id -> Pessoa pra achar rápido quem está no cadastro atual
    ausentes = set()  # ids que estavam na escala salva mas não existem mais no cadastro
    escala = []  # lista final de slots, no mesmo formato que o gerador produz

    for linha in dados["escala"]:  # percorre cada slot salvo
        pessoas_slot = []  # vai receber [pessoa1, pessoa2] já convertidas em objetos
        for chave in ("p1", "p2"):  # repete o mesmo processo pras duas vagas
            id_salvo = linha[chave]  # id guardado no arquivo (ou None)
            pessoa = por_id.get(id_salvo)  # procura essa pessoa no cadastro atual (None se não achar)
            if id_salvo is not None and pessoa is None:
                ausentes.add(id_salvo)  # tinha alguém salvo, mas essa pessoa foi excluída: anota pra avisar
            pessoas_slot.append(pessoa)  # guarda o objeto (ou None, que vira "—" na tabela)
        escala.append({
            "data": date.fromisoformat(linha["data"]),  # texto -> date
            "dia": Dia(linha["dia"]),  # texto -> enum Dia
            "horario": Horario(linha["horario"]),  # texto -> enum Horario
            "local": Local(linha["local"]),  # texto -> enum Local
            "p1": pessoas_slot[0],  # pessoa 1 reconstruída
            "p2": pessoas_slot[1],  # pessoa 2 reconstruída
        })
    # devolve a escala, o mês/ano do arquivo e a lista (ordenada) de ids que não foram encontrados
    return escala, int(dados["ano"]), int(dados["mes"]), sorted(ausentes)