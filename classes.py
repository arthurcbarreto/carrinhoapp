from dataclasses import dataclass
from enum import Enum
from typing import Optional

class Sexo(Enum):
    MASCULINO = "masculino"
    FEMININO = "feminino"
    
class Privilegio(Enum):
    PUBLICADOR = "publicador"
    PIONEIRO = "pioneiro"
    
class Idoso(Enum):
    NAO = "nao"
    SIM = "sim"
    
class Horario(Enum):
    H08_10 = "08-10"
    H10_12 = "10-12"
    H13_15 = "13-15"
    H15_17 = "15-17"
    
class Local(Enum):
    LUIZ_TARQUINIO = "luiz tarquinio"
    MONTE_SERRAT = "monte serrat"
    BOA_VIAGEM = "boa viagem"
    BONFIM = "bonfim"
    
class Dia(Enum):
    SEGUNDA_FEIRA = "segunda-feira"
    TERCA_FEIRA = "terça-feira"
    QUARTA_FEIRA = "quarta-feira"
    QUINTA_FEIRA = "quinta-feira"
    SEXTA_FEIRA = "sexta-feira"
    SABADO = "sábado"
    DOMINGO = "domingo"
    
@dataclass
class Pessoa:
    id:int
    nome:str
    sexo:Sexo
    privilegio:Privilegio
    idoso:Idoso
    horarios:Optional[set[Horario]] = None
    locais:Optional[set[Local]] = None
    dias:Optional[set[Dia]] = None
    parceiroId:Optional[int] = None
    parceirosOpcionais:Optional[set[int]] = None  # NOVO: ids dos parceiros opcionais (None = nenhum)
    
    