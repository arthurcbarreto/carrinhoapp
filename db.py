import sys  # usado pra saber se o app está rodando como .exe
import os  # usado pra montar caminhos e criar pastas
import shutil  # usado pra copiar o banco como backup
import sqlite3  # MUDOU: substitui o mysql.connector; já vem junto com o Python

_conexao = None  # guarda a conexão única, reaproveitada entre chamadas

# o banco precisa ficar ao lado do .exe (ou do projeto), NUNCA em sys._MEIPASS,
# porque aquela pasta é temporária e apagada quando o app fecha
if getattr(sys, "frozen", False):  # rodando como .exe
    PASTA_BASE = os.path.dirname(sys.executable)
else:  # rodando via python
    PASTA_BASE = os.path.dirname(os.path.abspath(__file__))

PASTA_DADOS = os.path.join(PASTA_BASE, "dados")  # mesma pasta do config.json
CAMINHO_BANCO = os.path.join(PASTA_DADOS, "carrinho.db")  # arquivo do banco

# estrutura do banco; CHECK faz o papel do ENUM do MySQL
ESQUEMA = """
CREATE TABLE IF NOT EXISTS irmaos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,  -- AUTOINCREMENT: id excluído nunca é reaproveitado
    nome         TEXT NOT NULL,
    privilegio   TEXT NOT NULL CHECK (privilegio IN ('publicador','pioneiro')),
    sexo         TEXT NOT NULL CHECK (sexo IN ('masculino','feminino')),
    idoso        TEXT NOT NULL CHECK (idoso IN ('nao','sim')),
    parceiroPref INTEGER REFERENCES irmaos(id) ON DELETE SET NULL ON UPDATE CASCADE
);
CREATE TABLE IF NOT EXISTS pessoa_dia (
    pessoa_id INTEGER NOT NULL REFERENCES irmaos(id) ON DELETE CASCADE,
    dia       TEXT NOT NULL CHECK (dia IN ('segunda-feira','terça-feira','quarta-feira',
                                           'quinta-feira','sexta-feira','sábado','domingo')),
    PRIMARY KEY (pessoa_id, dia)
);
CREATE TABLE IF NOT EXISTS pessoa_horario (
    pessoa_id INTEGER NOT NULL REFERENCES irmaos(id) ON DELETE CASCADE,
    horario   TEXT NOT NULL CHECK (horario IN ('08-10','10-12','13-15','15-17')),
    PRIMARY KEY (pessoa_id, horario)
);
CREATE TABLE IF NOT EXISTS pessoa_local (
    pessoa_id INTEGER NOT NULL REFERENCES irmaos(id) ON DELETE CASCADE,
    local     TEXT NOT NULL CHECK (local IN ('luiz tarquinio','monte serrat','boa viagem','bonfim')),
    PRIMARY KEY (pessoa_id, local)
);
CREATE TABLE IF NOT EXISTS pessoa_parceiro_opcional (
    pessoa_id   INTEGER NOT NULL REFERENCES irmaos(id) ON DELETE CASCADE,
    parceiro_id INTEGER NOT NULL REFERENCES irmaos(id) ON DELETE CASCADE,
    PRIMARY KEY (pessoa_id, parceiro_id)
);
"""


def _fazer_backup():
    # copia o banco antes de abrir; guarda a versão de como estava na última abertura
    if os.path.exists(CAMINHO_BANCO):
        shutil.copy2(CAMINHO_BANCO, CAMINHO_BANCO + ".bak")


def conectar():
    global _conexao
    # arquivo local não "cai", então basta abrir uma vez
    if _conexao is None:
        os.makedirs(PASTA_DADOS, exist_ok=True)  # cria a pasta "dados" se não existir
        _fazer_backup()
        _conexao = sqlite3.connect(CAMINHO_BANCO)  # MUDOU: abre um arquivo em vez de um servidor
        _conexao.row_factory = sqlite3.Row  # permite linha["nome"], como o dictionary=True do MySQL
        _conexao.execute("PRAGMA foreign_keys = ON")  # sem isso o SQLite IGNORA CASCADE e SET NULL
        _conexao.executescript(ESQUEMA)  # cria as tabelas na primeira execução
    return _conexao