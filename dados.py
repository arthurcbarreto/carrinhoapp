import json  # lê e grava arquivos JSON
import sqlite3  # usado pra fazer a cópia de segurança do banco
from datetime import datetime  # data e hora pro nome da cópia de segurança
from pathlib import Path  # manipula caminhos de arquivos e pastas

import salvar  # reaproveita o config.json e a gravação segura que já existem
from classes import Pessoa, Sexo, Privilegio, Idoso, Horario, Local, Dia  # classes e enums do app
from crud import buscar_todas_pessoas, atualizar_preferencias, salvar_parceiros_opcionais  # funções do banco já prontas
from db import conectar, CAMINHO_BANCO  # conexão e caminho do arquivo do banco

CHAVES_CONFIG = ("mes", "ano", "ordem_locais")  # preferências que viajam (a pasta de salvamento é de cada PC)


def _valores(conjunto):  # converte um set de enums numa lista de textos
    return sorted(e.value for e in conjunto) if conjunto else []  # vazio vira lista vazia


def exportar_dados(caminho) -> tuple[int, int]:  # gera o arquivo de exportação
    config = salvar.carregar_config()  # lê o config.json atual
    pessoas = [{  # monta um dicionário pra cada pessoa
        "id": p.id,  # id (é a chave usada na importação)
        "nome": p.nome,  # nome
        "sexo": p.sexo.value,  # sexo em texto
        "privilegio": p.privilegio.value,  # privilégio em texto
        "idoso": p.idoso.value,  # idoso em texto
        "horarios": _valores(p.horarios),  # horários aceitos
        "locais": _valores(p.locais),  # locais aceitos
        "dias": _valores(p.dias),  # dias aceitos
        "parceiroId": p.parceiroId,  # id do parceiro obrigatório (ou null)
        "parceirosOpcionais": sorted(p.parceirosOpcionais or []),  # ids dos parceiros opcionais
    } for p in buscar_todas_pessoas()]  # percorre todas as pessoas do banco

    dados = {  # estrutura final do arquivo exportado
        "tipo": "carrinhoapp_dados",  # identifica que o arquivo é deste app
        "pessoas": pessoas,  # dados do banco
        "indisponiveis": config.get("ids_indisponiveis", []),  # ids marcados como indisponíveis
        "config": {c: config[c] for c in CHAVES_CONFIG if c in config},  # mês, ano e ordem dos locais
    }
    with open(caminho, "w", encoding="utf-8") as f:  # abre o arquivo de destino
        json.dump(dados, f, ensure_ascii=False, indent=2)  # grava com acentos e indentado
    return len(pessoas)  # devolve as quantidades pra mostrar na tela


def ler_arquivo(caminho) -> dict:  # lê e valida o arquivo ANTES de mexer em qualquer coisa
    with open(caminho, "r", encoding="utf-8") as f:  # abre o arquivo escolhido
        dados = json.load(f)  # converte o JSON em dicionário
    if not isinstance(dados, dict) or dados.get("tipo") != "carrinhoapp_dados":  # confere a identificação
        raise ValueError("Este arquivo não é uma exportação do CarrinhoApp.")  # recusa outros JSONs
    if not dados["pessoas"]:  # arquivo sem ninguém apagaria o banco inteiro
        raise ValueError("O arquivo não tem nenhuma pessoa.")  # recusa o arquivo
    pessoas = []  # vai receber os objetos Pessoa já validados
    for d in dados["pessoas"]:  # percorre as pessoas do arquivo
        if type(d["id"]) is not int or not str(d["nome"]).strip():  # id tem que ser inteiro e nome preenchido
            raise ValueError(f"Pessoa com id ou nome inválido: {d}")  # aponta o registro com problema
        pessoas.append(Pessoa(  # os enums abaixo dão erro sozinhos se o valor for inválido
            id=d["id"], nome=str(d["nome"]).strip(),  # id e nome
            sexo=Sexo(d["sexo"]), privilegio=Privilegio(d["privilegio"]), idoso=Idoso(d["idoso"]),  # campos simples
            horarios={Horario(x) for x in d["horarios"]} or None,  # horários (vazio = None = todos)
            locais={Local(x) for x in d["locais"]} or None,  # locais (vazio = None = todos)
            dias={Dia(x) for x in d["dias"]} or None,  # dias (vazio = None = todos)
            parceiroId=d["parceiroId"],  # parceiro obrigatório
            parceirosOpcionais=set(d["parceirosOpcionais"]) or None,  # parceiros opcionais
        ))
    if len({p.id for p in pessoas}) != len(pessoas):  # confere se algum id aparece duas vezes
        raise ValueError("O arquivo tem ids repetidos.")  # recusa o arquivo
    dados["pessoas"] = pessoas  # troca os dicionários pelos objetos validados
    return dados  # devolve tudo pronto pra importar


def resumir(dados: dict) -> str:  # monta o texto da janela de confirmação
    atuais = {p.id: p.nome for p in buscar_todas_pessoas()}  # id -> nome no banco atual
    existentes = [p for p in dados["pessoas"] if p.id in atuais]  # ids que serão substituídos
    ids_arquivo = {p.id for p in dados["pessoas"]}  # ids que vieram no arquivo
    apagadas = sorted(n for i, n in atuais.items() if i not in ids_arquivo)  # nomes que estão no banco e não vieram
    texto += f"\nPessoas apagadas: {len(apagadas)}"  # quantas serão apagadas
    if apagadas:  # se houver alguma, mostra os nomes
        texto += "\n" + ", ".join(apagadas[:20]) + (f" ... e mais {len(apagadas) - 20}" if len(apagadas) > 20 else "")  # até 20 nomes
    texto = (f"Pessoas substituídas: {len(existentes)}\n"  # quantos serão substituídos
             f"Pessoas novas: {len(dados['pessoas']) - len(existentes)}")  # quantas escalas vêm junto
    trocas = [f"ID {p.id}: {atuais[p.id]}  ->  {p.nome}" for p in existentes if p.nome != atuais[p.id]]  # mesmo id, nome diferente
    if trocas:  # se houver algum, avisa (pode ser outra pessoa usando o mesmo id)
        texto += "\n\nATENÇÃO, mesmo ID com nome diferente:\n" + "\n".join(trocas[:15])  # mostra até 15
        if len(trocas) > 15:  # se tiver mais que isso
            texto += f"\n... e mais {len(trocas) - 15}"  # informa quantos ficaram de fora
    return texto + "\n\nDeseja continuar?"  # termina com a pergunta


def importar_dados(dados: dict) -> Path:  # aplica o arquivo já validado
    conexao = conectar()  # conexão do app
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")  # data e hora atuais em texto
    backup = Path(f"{CAMINHO_BANCO}.antes_importar_{carimbo}")  # nome da cópia de segurança
    copia = sqlite3.connect(backup)  # cria o arquivo da cópia
    conexao.backup(copia)  # copia o banco inteiro pra ele
    copia.close()  # fecha a cópia

    with conexao:  # transação: ou entra tudo, ou não entra nada
        cursor = conexao.cursor()  # cursor pra executar os comandos
        for p in dados["pessoas"]:  # 1ª passada: cria ou substitui cada pessoa pelo id
            cursor.execute(  # UPSERT (não usar REPLACE: ele apaga a linha e dispara o CASCADE)
                "INSERT INTO irmaos (id, nome, sexo, privilegio, idoso) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET nome=excluded.nome, sexo=excluded.sexo, "
                "privilegio=excluded.privilegio, idoso=excluded.idoso",
                (p.id, p.nome, p.sexo.value, p.privilegio.value, p.idoso.value),
            )
        ids = {p.id for p in dados["pessoas"]}  # ids do arquivo (são os únicos que devem existir)
        cursor.executemany("DELETE FROM irmaos WHERE id=?",  # apaga quem está no banco e não veio no arquivo
                           [(i,) for (i,) in cursor.execute("SELECT id FROM irmaos").fetchall() if i not in ids])  # CASCADE limpa os vínculos
        for p in dados["pessoas"]:  # 2ª passada: vínculos, agora que todo mundo já existe
            parceiro = p.parceiroId if p.parceiroId in ids else None  # parceiro inexistente vira "nenhum"
            cursor.execute("UPDATE irmaos SET parceiroPref=? WHERE id=?", (parceiro, p.id))  # grava o obrigatório
            atualizar_preferencias(cursor, p.id, p)  # troca horários, locais e dias
            salvar_parceiros_opcionais(cursor, p.id, (p.parceirosOpcionais or set()) & ids)  # troca os opcionais válidos

    config = salvar.carregar_config()  # config atual deste PC
    config["ids_indisponiveis"] = sorted(set(dados["indisponiveis"]) & ids)  # indisponíveis passam a ser os do arquivo
    config.update({c: v for c, v in dados["config"].items() if c in CHAVES_CONFIG})  # substitui mês, ano e ordem
    salvar.salvar_config(config)  # grava o config.json
    return backup  # devolve o caminho da cópia de segurança