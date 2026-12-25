from datetime import date, timedelta  # date para representar datas do calendário, timedelta pra somar/subtrair dias
import random  # usado pra embaralhar a lista de candidatos, garantindo aleatoriedade na formação das duplas
from classes import Pessoa, Dia, Horario, Local  # classes/enums definidos no projeto
from regras import dupla_valida, HistoricoDuplas, HistoricoIndividual, horario_block, peso_restricao, sao_parceiros_opcionais  # funções, tipos e pesos de regras já prontos
# chance (de 0 a 1) de a exceção dos PARCEIROS OPCIONAIS valer, cada vez que um par de opcionais é avaliado
# se não for sorteada, o par é avaliado como qualquer outro (sem a exceção); 0 = nunca usa a exceção; 1 = sempre usa
PROBABILIDADE_OPCIONAL = 1.0
# lista ordenada dos dias da semana, na mesma ordem que date.weekday() retorna (segunda=0 ... domingo=6)
dias_semana = [Dia.SEGUNDA_FEIRA, Dia.TERCA_FEIRA, Dia.QUARTA_FEIRA, Dia.QUINTA_FEIRA, Dia.SEXTA_FEIRA, Dia.SABADO, Dia.DOMINGO]

def dia_enum(data:date) -> Dia:
    # converte uma data real (date) pro enum Dia correspondente, usando weekday() como índice da lista
    return dias_semana[data.weekday()]

def gerar_dias_mes(ano:int, mes:int) -> list[date]:
    dias = []  # lista que vai acumular todas as datas do mês pedido
    dia_atual = date(ano, mes, 1)  # começa no dia 1 do mês/ano recebidos
    while dia_atual.month == mes:  # continua enquanto a data ainda pertencer ao mesmo mês
        dias.append(dia_atual)  # adiciona a data atual na lista de resultado
        dia_atual += timedelta(days=1)  # avança pro próximo dia
    return dias  # retorna a lista completa de datas do mês

def definir_local_semana(datas:list[date], locais:list[Local]) -> dict[date, Local]:
    mapa = {}  # dicionário final: cada data aponta pro local vigente naquela semana
    indice_local = 0  # posição atual dentro da lista de locais (controla o rodízio)
    semana_atual_inicio = None  # guarda a segunda-feira da semana que está sendo processada no momento
    local_da_semana = None  # guarda qual local está valendo para a semana atual

    for data in datas:  # percorre cada data do mês, em ordem
        inicio_semana = data - timedelta(days=data.weekday())  # calcula a segunda-feira correspondente a essa data
        if inicio_semana != semana_atual_inicio:  # se essa segunda-feira é diferente da última processada (mudou de semana)
            # avança o índice no ciclo dos locais; na primeira semana (semana_atual_inicio ainda None) começa do índice 0
            indice_local = (indice_local + 1) % len(locais) if semana_atual_inicio is not None else 0
            local_da_semana = locais[indice_local]  # fixa o local que vale para todos os dias dessa semana
            semana_atual_inicio = inicio_semana  # atualiza o controle de qual semana está sendo processada agora
        mapa[data] = local_da_semana  # associa a data atual (qualquer dia da semana) ao local decidido
    return mapa  # retorna o mapeamento completo data -> local

def gerar_slots(datas:list[date], locais_por_semana:dict[date,Local]) -> list[tuple]:
    slots = []  # lista de todos os encaixes possíveis (data, dia, horário, local) já filtrando os bloqueados
    for data in datas:  # percorre cada dia do mês
        dia = dia_enum(data)  # descobre o dia da semana correspondente (enum Dia)
        local = locais_por_semana[data]  # busca o local vigente para essa data específica
        for horario in Horario:  # percorre os 4 turnos possíveis do dia
            if not horario_block(dia,horario):  # só inclui o slot se essa combinação dia+horário não for bloqueada
                slots.append((data,dia,horario,local))  # adiciona o slot válido na lista
    return slots  # retorna todos os slots do mês que precisam ser preenchidos

def ordenar_por_prioridade(candidatos: list[Pessoa], contagem_designacoes: dict[int, int]) -> list[Pessoa]:
    # embaralha primeiro, pra manter aleatoriedade entre pessoas que acabarem com a mesma prioridade
    candidatos_embaralhados = candidatos.copy()
    random.shuffle(candidatos_embaralhados)
    # ordena a lista: 1º critério = quem tem MENOS designações no mês vai pro início (garante equilíbrio geral);
    # 2º critério (desempate, só usado entre pessoas com a mesma contagem) = maior peso de restrição primeiro (prioriza pioneiros/restritos)
    return sorted(
        candidatos_embaralhados,
        key=lambda p: (contagem_designacoes.get(p.id, 0), -peso_restricao(p))
    )

def tentar_formar_dupla(candidatos: list[Pessoa], dia: Dia, horario: Horario,
                         local: Local, data: date, historico: HistoricoDuplas,
                         historico_individual: HistoricoIndividual,
                         minimo_dias: int, minimo_dias_individual: int) -> tuple[Pessoa, Pessoa] | None:
    for i, p1 in enumerate(candidatos):
        seguintes = candidatos[i + 1:]

        # NOVO: como a exceção agora tem direção, p1 também precisa testar os parceiros opcionais dele que
        # estão ANTES dele na lista (senão a exceção dependeria de p1 cair na frente do parceiro no sorteio).
        # pula se o outro também listou p1: nesse caso o par já foi testado quando o outro era o p1
        anteriores_opcionais = [
            p2 for p2 in candidatos[:i]
            if sao_parceiros_opcionais(p1, p2) and not sao_parceiros_opcionais(p2, p1)
        ]

        # 1ª passada: regras normais; a exceção do parceiro opcional abre por sorteio (PROBABILIDADE_OPCIONAL)
        for p2 in seguintes + anteriores_opcionais:
            usar_opcionais = True
            if sao_parceiros_opcionais(p1, p2) and random.random() >= PROBABILIDADE_OPCIONAL:
                usar_opcionais = False  # sorteio não abriu a exceção: avalia como par comum
            if dupla_valida(p1, p2, dia, horario, local, data, historico,
                             historico_individual, minimo_dias, minimo_dias_individual,
                             usar_opcionais=usar_opcionais):
                return (p1, p2)

        # 2ª passada (último recurso): só roda se p1 não achou ninguém na 1ª, antes de passar pra próxima pessoa
        for p2 in seguintes:
            if dupla_valida(p1, p2, dia, horario, local, data, historico,
                             historico_individual, minimo_dias, minimo_dias_individual,
                             permitir_dois_publicadores=True, usar_opcionais=False):
                return (p1, p2)
    return None

def gerar_escala(pessoas: list[Pessoa], ano: int, mes: int, locais: list[Local],
                  minimo_dias_intervalo: int = 4,
                  intervalo_individual_preferido: int = 4,
                  intervalo_individual_piso: int = 2) -> list[dict]:
    datas = gerar_dias_mes(ano, mes)  # gera todas as datas do mês/ano pedidos
    locais_por_semana = definir_local_semana(datas, locais)  # define qual local vale em cada data, seguindo o rodízio semanal
    slots = gerar_slots(datas, locais_por_semana)  # gera todos os encaixes (data, dia, horário, local) já sem os bloqueados

    historico: HistoricoDuplas = {}  # controla a última data em que cada DUPLA específica trabalhou junta
    historico_individual: HistoricoIndividual = {}  # controla a última data em que cada PESSOA (sozinha) foi escalada
    escalados_no_dia: dict[date, set[int]] = {}  # controla quem já foi escalado em cada dia, pra não repetir a mesma pessoa 2x no dia
    contagem_designacoes: dict[int, int] = {}  # controla quantas vezes cada pessoa já foi escalada no mês inteiro (usado pro equilíbrio)
    escala = []  # lista final com o resultado (dupla ou vazio) de cada slot

    for data, dia, horario, local in slots:  # percorre cada slot do mês, na ordem em que foram gerados
        ja_escalados_hoje = escalados_no_dia.get(data, set())  # busca quem já trabalhou nesse dia (conjunto vazio se ninguém ainda)
        candidatos_livres = [p for p in pessoas if p.id not in ja_escalados_hoje]  # filtra só quem ainda está livre nesse dia específico
        # ordena os candidatos livres por prioridade: menos escalados e mais restritos tentam primeiro
        candidatos = ordenar_por_prioridade(candidatos_livres, contagem_designacoes)

        # 1ª tentativa: exige o intervalo individual PREFERIDO (4 dias) entre as escalas da mesma pessoa
        dupla = tentar_formar_dupla(candidatos, dia, horario, local, data, historico,
                                     historico_individual, minimo_dias_intervalo,
                                     intervalo_individual_preferido)

        # 2ª tentativa (fallback): se não achou ninguém respeitando os 4 dias, relaxa pro PISO obrigatório (2 dias)
        if not dupla:
            dupla = tentar_formar_dupla(candidatos, dia, horario, local, data, historico,
                                         historico_individual, minimo_dias_intervalo,
                                         intervalo_individual_piso)

        if dupla:  # se alguma das duas tentativas conseguiu formar uma dupla válida
            p1, p2 = dupla  # desempacota os dois integrantes da dupla encontrada
            historico[frozenset({p1.id, p2.id})] = data  # registra que essa dupla específica trabalhou junta nessa data
            historico_individual[p1.id] = data  # atualiza a última data em que p1 foi escalado (independente do parceiro)
            historico_individual[p2.id] = data  # atualiza a última data em que p2 foi escalado (independente do parceiro)
            escalados_no_dia.setdefault(data, set()).update({p1.id, p2.id})  # marca os dois como ocupados nesse dia
            contagem_designacoes[p1.id] = contagem_designacoes.get(p1.id, 0) + 1  # incrementa o contador de designações de p1
            contagem_designacoes[p2.id] = contagem_designacoes.get(p2.id, 0) + 1  # incrementa o contador de designações de p2
            escala.append({"data": data, "dia": dia, "horario": horario, "local": local, "p1": p1, "p2": p2})  # salva o resultado do slot
        else:
            # nenhuma dupla válida encontrada em nenhuma das tentativas — fica pendente pra revisão manual
            escala.append({"data": data, "dia": dia, "horario": horario, "local": local, "p1": None, "p2": None})

    return escala  # retorna a escala completa do mês, slot por slot
