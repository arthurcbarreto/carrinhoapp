from datetime import date  # importa a classe date, usada pra representar datas do calendário
from classes import Pessoa, Dia, Horario, Local, Privilegio, Idoso  # importa as classes/enums do outro arquivo

def horario_block(dia:Dia, horario:Horario) -> bool:
    # cria um conjunto (set) com todas as combinações de dia+horário que são proibidas
    bloqueados = {(Dia.QUARTA_FEIRA, Horario.H13_15), (Dia.QUARTA_FEIRA, Horario.H15_17), (Dia.SABADO, Horario.H13_15), 
                  (Dia.SABADO, Horario.H15_17), (Dia.DOMINGO, Horario.H08_10), (Dia.DOMINGO, Horario.H10_12), (Dia.DOMINGO, Horario.H13_15), (Dia.DOMINGO, Horario.H15_17)}
    # verifica se a combinação recebida está dentro do conjunto de bloqueados; retorna True se estiver
    return (dia, horario) in bloqueados

def horario_pref(pessoa:Pessoa, horario:Horario) -> bool:
   # sem restrição (None) libera qualquer horário; com restrição, só libera se estiver no conjunto marcado
    return pessoa.horarios is None or horario in pessoa.horarios

def local_pref(pessoa:Pessoa, local:Local) -> bool:
    # mesma lógica do horario_pref, mas pra local
    return pessoa.locais is None or local in pessoa.locais

def dia_pref(pessoa:Pessoa, dia:Dia) -> bool:
    # mesma lógica, mas pra dia da semana
    return pessoa.dias is None or dia in pessoa.dias

def sao_parceiros_opcionais(p1: Pessoa, p2: Pessoa) -> bool:
    # DIRECIONAL: só vale se p1 listou p2 como opcional (p1 = a pessoa que está sendo testada, p2 = o parceiro possível)
    # a ordem dos argumentos importa: sao_parceiros_opcionais(X, Y) pode ser True e (Y, X) False
    return bool(p1.parceirosOpcionais) and p2.id in p1.parceirosOpcionais

def sexo_compativel(p1:Pessoa, p2:Pessoa, usar_opcionais:bool = True) -> bool:
    # se os dois têm o mesmo sexo, já libera a dupla
    if p1.sexo == p2.sexo:
        return True
    # se sexos são diferentes, libera se um for o parceiro obrigatório do outro (checa os dois sentidos)
    if p1.parceiroId == p2.id or p2.parceiroId == p1.id:
        return True
    # NOVO: ou se forem parceiros opcionais (só vale quando usar_opcionais está ligado)
    return usar_opcionais and sao_parceiros_opcionais(p1, p2)

def privilegio_compativel(p1:Pessoa, p2:Pessoa, usar_opcionais:bool = True) -> bool:
    # verifica se AMBOS são publicadores ao mesmo tempo
    ambos_pub = p1.privilegio == Privilegio.PUBLICADOR and p2.privilegio == Privilegio.PUBLICADOR
    # se não forem os dois publicadores, não há restrição, libera
    if not ambos_pub:
        return True
    # se forem os dois publicadores, libera se houver parceria obrigatória entre eles
    if p1.parceiroId == p2.id or p2.parceiroId == p1.id:
        return True
    # NOVO: ou se forem parceiros opcionais (só vale quando usar_opcionais está ligado)
    return usar_opcionais and sao_parceiros_opcionais(p1, p2)

def idade_compativel(p1:Pessoa, p2:Pessoa, usar_opcionais:bool = True) -> bool:
    # verifica se AMBOS são idosos ao mesmo tempo
    ambos_ido = p1.idoso == Idoso.SIM and p2.idoso == Idoso.SIM
    # se não forem os dois idosos, não há restrição, libera
    if not ambos_ido:
        return True
    # se forem os dois idosos, libera se houver parceria obrigatória entre eles
    if p1.parceiroId == p2.id or p2.parceiroId == p1.id:
        return True
    # NOVO: ou se forem parceiros opcionais (só vale quando usar_opcionais está ligado)
    return usar_opcionais and sao_parceiros_opcionais(p1, p2)

def parceiro_obrigatorio(p1:Pessoa, p2:Pessoa) -> bool:
    # se p1 tem parceiro obrigatório definido E esse parceiro não é p2, a dupla é inválida
    if p1.parceiroId is not None and p1.parceiroId != p2.id:
        return False
    # mesma checagem do lado de p2
    if p2.parceiroId is not None and p2.parceiroId != p1.id:
        return False
    # se passou pelas duas checagens, não há impedimento por parceria obrigatória
    return True

# apelido de tipo: um dicionário onde a chave é um par de ids (frozenset, imutável) e o valor é a última data que trabalharam juntos
HistoricoDuplas = dict[frozenset[int],date]

# apelido de tipo: dicionário onde a chave é o id da PESSOA (não da dupla) e o valor é a última data que ela trabalhou
HistoricoIndividual = dict[int, date]

def peso_restricao(pessoa: Pessoa) -> float:
    # calcula um "placar" de prioridade: quanto MENOS opções a pessoa tem, maior o peso
    # em cada dimensão, o ponto é a fração de opções que a pessoa recusa (0 = aceita tudo, perto de 1 = aceita só 1)
    peso = 0.0
    if pessoa.horarios is not None:  # tem preferência de horário: quanto menos horários aceita, mais pesa
        peso += 1 - len(pessoa.horarios) / len(Horario)
    if pessoa.dias is not None:  # tem preferência de dia: quanto menos dias aceita, mais pesa
        peso += 1 - len(pessoa.dias) / len(Dia)
    if pessoa.locais is not None:  # tem preferência de local: quanto menos locais aceita, mais pesa
        peso += 1 - len(pessoa.locais) / len(Local)
    if pessoa.privilegio == Privilegio.PIONEIRO:  # pioneiro é o "coringa" que viabiliza as duplas de publicadores (recurso escasso)
        peso += 1
    if pessoa.parceiroId is not None:  # só pode trabalhar com uma pessoa específica
        peso += 1
    return peso  # quanto maior o número, maior a prioridade dessa pessoa no desempate

def dupla_recente(p1:Pessoa, p2:Pessoa, data_atual:date, historico:HistoricoDuplas, minimo_dias:int = 4) -> bool:
    # monta a chave de busca a partir dos dois ids (ordem não importa, por isso frozenset)
    chave = frozenset({p1.id, p2.id})
    # busca no histórico; retorna None se essa dupla nunca trabalhou junta antes
    ultima_vez = historico.get(chave)
    # se nunca trabalharam juntos, não há problema de repetição recente
    if ultima_vez is None:
        return False
    # calcula quantos dias se passaram desde a última vez e compara com o mínimo exigido
    return (data_atual - ultima_vez).days < minimo_dias

def intervalo_pessoa_ok(pessoa: Pessoa, data_atual: date, historico_individual: HistoricoIndividual, minimo_dias: int) -> bool:
    # busca a última data em que essa pessoa foi escalada (qualquer parceiro)
    ultima_data = historico_individual.get(pessoa.id)
    # se nunca trabalhou antes nesse mês, não há restrição de intervalo
    if ultima_data is None:
        return True
    # calcula a diferença de dias e compara com o mínimo exigido
    return (data_atual - ultima_data).days >= minimo_dias

def dupla_valida(p1:Pessoa, p2:Pessoa, dia:Dia, horario:Horario, local:Local, data_atual:date,
                  historico:HistoricoDuplas, historico_individual:HistoricoIndividual,
                  minimo_dias:int = 4, minimo_dias_individual:int = 4,
                  permitir_dois_publicadores:bool = False,
                  usar_opcionais:bool = True) -> bool:
    if horario_block(dia, horario):
        return False
    if not (horario_pref(p1,horario) and horario_pref(p2,horario)):
        return False
    if not (local_pref(p1,local) and local_pref(p2,local)):
        return False
    if not (dia_pref(p1,dia) and dia_pref(p2,dia)):
        return False
    # NOVO: usar_opcionais=False desliga a exceção dos parceiros opcionais nas 3 regras abaixo (sexo, privilégio, idade)
    if not sexo_compativel(p1,p2,usar_opcionais):
        return False
    # no "último caso" (permitir_dois_publicadores=True) a regra de dois publicadores é ignorada
    if not permitir_dois_publicadores and not privilegio_compativel(p1,p2,usar_opcionais):
        return False
    if not idade_compativel(p1,p2,usar_opcionais):
        return False
    if not parceiro_obrigatorio(p1,p2):
        return False
    if dupla_recente(p1,p2,data_atual,historico,minimo_dias):
        return False
    # NOVA regra: intervalo individual (independente do parceiro)
    if not (intervalo_pessoa_ok(p1, data_atual, historico_individual, minimo_dias_individual) and
            intervalo_pessoa_ok(p2, data_atual, historico_individual, minimo_dias_individual)):
        return False

    return True