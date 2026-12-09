"""Solvedor automático de cifras de substituição (cryptanalysis).

Usa subida de encosta (hill-climbing) sobre a pontuação de trigramas de
um corpus de português embutido: começa na sugestão por frequências e
troca sistematicamente letras entre tokens até nenhuma troca melhorar a
pontuação. Palpites manuais existentes são tratados como *fixos* — nunca
são alterados nem reutilizados por outros tokens.

Isto resolve substituições simples com texto suficiente (algumas centenas
de caracteres). Não é magia: com texto curto o resultado é apenas um
palpite melhor informado, que deve ser revisto na interface.
"""

import math
import random
from collections import Counter

from .cipher import base_token, count_token_frequencies, strip_accents
from .constants import WHITESPACE_ESCAPE_PREFIX

# Alfabeto de saída, por ordem de frequência aproximada em português.
LETTER_POOL = "AEOSRINDMUTCLPVGHQBFZJXKYWÇ"
# O espaço é um candidato como qualquer outro: alfabetos reais mapeiam-no
# para um token, e incluí-lo no modelo de trigramas torna a pontuação
# muito mais discriminativa do que tratar esse token como uma letra.
SCORING_ALPHABET = LETTER_POOL + " "

# Corpus de português (prosa original) para o modelo de trigramas. Quanto
# maior e mais variado, melhor a pontuação distingue texto real de ruído.
_CORPUS = """
A cidade acordou cedo com o barulho dos autocarros e o cheiro a pão
quente que vinha da padaria da esquina. O senhor Manuel abriu a porta
de madeira, olhou para o céu carregado de nuvens e decidiu que aquele
seria um bom dia para terminar o trabalho que tinha começado na semana
passada. Há meses que ele guardava as ferramentas numa caixa de lata e
prometia a si próprio que um dia iria arrumar a oficina, mas o tempo
passava depressa e as urgências dos outros vinham sempre primeiro.
Naquela manhã, porém, tinha combinado consigo mesmo que nada o iria
distrair: nem o vizinho tagarela, nem as notícias do rádio, nem a lista
de compras que a mulher deixara pendurada na maçaneta da porta da
cozinha. Trabalhou durante horas, cantarolando uma cantiga antiga que a
avó lhe ensinara quando era rapaz, e pouco a pouco a oficina foi
ganhando ordem e luz. Quando o sol finalmente rompeu entre as nuvens,
ao fim da tarde, ele estremeceu de cansaço mas sorriu: a prateleira
estava nova, as gavetas etiquetadas e o chão limpo como nunca se vira.
A lição daquele dia era simples e ele sabia-o bem, embora não a
escrevesse em lado nenhum: o que se adia por preguiça acaba por pesar
dobrado quando finalmente se faz. Contou a história ao jantar, entre
risos, e a filha mais nova disse que devia escrever tudo num caderno,
porque as coisas boas merecem ficar guardadas. Ele prometeu pensar
nisso, mas já se conhecia: assim que a conversa mudou para os planos
das férias, percebeu que o caderno ficaria para outro fim de semana
qualquer, quando o céu estivesse outra vez cinzento e a cidade
acordasse devagar. Na semana seguinte choveu sem parar durante três
dias seguidos e os campos encheram de água, os rios engrossaram e as
estradas secundárias ficaram cheias de lama. Mesmo assim, o senhor
Manuel cumpriu a promessa: comprou um caderno de capa dura, sentou-se
à mesa da cozinha e escreveu, com a letra caprichada que aprendera na
escola primária, tudo o que acontecera na oficina e o que pensara
durante aquelas horas de silêncio. Escreveu sobre a paciência, sobre o
orgulho de um trabalho bem feito e sobre a alegria quieta de ver as
coisas no seu lugar. Quando terminou, fechou o caderno e guardou-o na
gaveta mais alta, ao lado das fotografias antigas da família. Nunca
mostrou o caderno a ninguém, mas gostava de saber que estava ali, à
espera de um dia em que os netos o encontrassem e lessem, com um
sorriso, as palavras de um homem que demorou uma vida inteira a
aprender que arrumar uma oficina também pode ser uma forma de arrumar
a própria cabeça. O mar estava calmo naquela manhã de agosto e a luz
batia na água como se fosse ouro derretido. Os pescadores preparavam
as redes junto ao cais enquanto as gaivotas gritavam por cima das
suas cabeças, à espera das sobras do peixe fresco. Era um ritual
repetido há gerações, de pais para filhos, e ninguém questionava o
cerimonial: madrugar, olhar para o horizonte, sentir o vento e só
depois decidir se o dia valia a pena. Quem observasse de longe aquela
coreografia lenta talvez pensasse que era aborrecida, mas para quem
lhe pertencia era uma segunda natureza, uma linguagem que dispensava
palavras. A vila vivia daquele mar e o mar, de certo modo, vivia da
vila, porque eram os barcos da vila que lhe davam sentido todas as
manhãs, quando o sol nascia por trás da serra e prometia mais um dia
de trabalho, de sal no ar e de histórias contadas em voz baixa junto
ao porto. Aprender a ler o tempo é uma arte que não se ensina nos
livros: está no modo como as nuvens se juntam sobre a montanha, no
cheiro que vem do mar quando a maré está a baixar e no silêncio
estranho das aves antes de uma tempestade. Os mais velhos guardam
esse conhecimento como quem guarda uma moeda rara, sabendo que um
dia terão de o passar aos mais novos, palavra a palavra, erro a erro,
até que a cadeia continue sem se romper.
"""


def _normalize(text: str) -> str:
    """Maiúsculas, sem acentos, só letras do alfabeto e espaços simples."""
    cleaned = strip_accents(text).upper()
    kept = "".join(char if char in LETTER_POOL else " " for char in cleaned)
    return " ".join(kept.split())


def _build_trigram_model() -> dict[str, float]:
    """Log-probabilidades de trigramas com suavização de Laplace."""
    stream = _normalize(_CORPUS)
    counts: Counter[str] = Counter()
    for index in range(len(stream) - 2):
        counts[stream[index:index + 3]] += 1
    total = sum(counts.values()) + len(SCORING_ALPHABET) ** 3 * 0.01
    floor = math.log(0.01 / total)
    model = {tri: math.log(count / total) for tri, count in counts.items()}
    model[""] = floor  # trigramas invisíveis usam o piso
    return model


_TRIGRAM_MODEL: dict[str, float] | None = None


def _model() -> dict[str, float]:
    global _TRIGRAM_MODEL
    if _TRIGRAM_MODEL is None:
        _TRIGRAM_MODEL = _build_trigram_model()
    return _TRIGRAM_MODEL


def _is_solvable_token(token: str) -> bool:
    """Tokens resolvidos são os de substituição, não escapes literais."""
    return bool(token) and not token.startswith(WHITESPACE_ESCAPE_PREFIX)


def _base_tokens(text: str) -> list[str]:
    """Tokens na ordem em que aparecem, sem metadados de caixa (␞…)."""
    return [base_token(token) for token in text.split() if token]


def _initial_mapping(tokens: list[str], locked: dict[str, str]) -> dict[str, str]:
    """Frequência primeiro; letras fixadas pelos palpites manuais à frente."""
    mapping = dict(locked)
    used = set(mapping.values())
    pool = [letter for letter in SCORING_ALPHABET if letter not in used]
    for token, _count in count_token_frequencies(" ".join(tokens)):
        if token in mapping or not _is_solvable_token(token):
            continue
        if pool:
            mapping[token] = pool.pop(0)
    return mapping

def _climb_ids(letters: list[str | None], locked_ids: set[int],
               trigrams: list[tuple[tuple[int, int, int], int]],
               model: dict[str, float], rng: random.Random,
               iterations: int) -> tuple[list[str | None], float]:
    """Hill-climbing aleatório com pontuação incremental (delta).

    Só os trigramas que contêm um token trocado mudam de valor, por isso
    cada candidato é avaliado apenas sobre esses trigramas. As trocas são
    sorteadas (com semente fixa, logo determinístico) em vez de varrer
    todos os pares: com algumas milhares de tentativas chega-se ao mesmo
    ótimo local por uma fração do custo.
    """
    current = list(letters)
    floor = model[""]
    model_get = model.get
    free_ids = [index for index, letter in enumerate(current)
                if letter is not None and index not in locked_ids]
    locked_letters = {current[index] for index in locked_ids}

    affected: dict[int, list[int]] = {}
    for index, (triple, _count) in enumerate(trigrams):
        for token_id in set(triple):
            affected.setdefault(token_id, []).append(index)

    def trigram_score(index: int) -> float:
        (first, second, third), count = trigrams[index]
        a, b, c = current[first], current[second], current[third]
        if a is None or b is None or c is None:
            return 0.0
        return count * model_get(a + b + c, floor)  # type: ignore[arg-type]

    def affected_score(token_ids: set[int]) -> float:
        if len(token_ids) == 1:
            return sum(trigram_score(i) for i in affected.get(next(iter(token_ids)), []))
        indices: set[int] = set()
        for token_id in token_ids:
            indices.update(affected.get(token_id, []))
        return sum(trigram_score(i) for i in indices)

    total = sum(trigram_score(i) for i in range(len(trigrams)))
    if not free_ids:
        return current, total

    stagnant = 0
    patience = max(800, iterations // 4)
    for _iteration in range(iterations):
        if stagnant >= patience:
            break
        if len(free_ids) >= 2 and rng.random() < 0.85:
            left, right = rng.sample(free_ids, 2)
            before = affected_score({left, right})
            current[left], current[right] = current[right], current[left]
            after = affected_score({left, right})
            if total - before + after > total + 1e-9:
                total = total - before + after
                stagnant = 0
            else:
                current[left], current[right] = current[right], current[left]
                stagnant += 1
        else:
            token_id = rng.choice(free_ids)
            used = {current[i] for i in free_ids} | locked_letters
            unused = [letter for letter in SCORING_ALPHABET if letter not in used]
            if not unused:
                stagnant += 1
                continue
            letter = rng.choice(unused)
            before = affected_score({token_id})
            original = current[token_id]
            current[token_id] = letter
            after = affected_score({token_id})
            if total - before + after > total + 1e-9:
                total = total - before + after
                stagnant = 0
            else:
                current[token_id] = original
                stagnant += 1
    return current, total


def solve_substitution(text: str, existing: dict[str, str] | None = None,
                       seed: int = 20240817) -> dict[str, str]:
    """Resolve uma cifra de substituição por hill-climbing de trigramas.

    `existing` são palpites já feitos pelo utilizador: são respeitados
    como fixos (as suas letras ficam indisponíveis para outros tokens).
    Devolve um mapa token→letra para os tokens resolvidos; escapes
    literais (␟XX) e tokens sem correspondência ficam de fora.
    """
    if not text or not text.split():
        return {}
    tokens = _base_tokens(text)
    distinct = {token for token in tokens if _is_solvable_token(token)}
    if not distinct:
        return {}

    locked: dict[str, str] = {}
    for token, value in dict(existing or {}).items():
        candidate = value.strip() if isinstance(value, str) else ""
        letter = candidate.upper() if candidate else (" " if value == " " else "")
        if token in distinct and len(letter) == 1 and letter in SCORING_ALPHABET:
            locked[token] = letter
    # Letras fixadas em duplicado: mantém-se a primeira ocorrência.
    deduplicated: dict[str, str] = {}
    seen_letters: set[str] = set()
    for token, letter in locked.items():
        if letter not in seen_letters:
            deduplicated[token] = letter
            seen_letters.add(letter)
    locked = deduplicated

    solvable = [token for token in tokens if _is_solvable_token(token)]
    token_ids: dict[str, int] = {token: index for index, token in enumerate(sorted(distinct))}
    id_trigrams: Counter[tuple[int, int, int]] = Counter(
        (token_ids[solvable[index]], token_ids[solvable[index + 1]],
         token_ids[solvable[index + 2]])
        for index in range(len(solvable) - 2)
    )
    trigrams = list(id_trigrams.items())
    model = _model()
    locked_ids = {token_ids[token] for token in locked}

    restarts = 3 if len(solvable) < 1200 else 2
    rng = random.Random(seed)
    best_letters: list[str | None] | None = None
    best_score = float("-inf")

    for restart in range(restarts):
        seed_mapping = _initial_mapping(solvable, locked)
        if restart > 0:
            free = [token for token in seed_mapping if token not in locked]
            letters = [seed_mapping[token] for token in free]
            rng.shuffle(letters)
            for token, letter in zip(free, letters, strict=False):
                seed_mapping[token] = letter
        letters_by_id: list[str | None] = [seed_mapping.get(token)
                                           for token, _id in sorted(token_ids.items(), key=lambda item: item[1])]
        climbed, score = _climb_ids(letters_by_id, locked_ids, trigrams, model, rng,
                                    iterations=6000)
        if score > best_score:
            best_score, best_letters = score, climbed

    if best_letters is None:
        return dict(locked)
    result = dict(locked)
    for token, token_id in token_ids.items():
        solved_letter = best_letters[token_id]
        if solved_letter is not None:
            result[token] = solved_letter
    return result
