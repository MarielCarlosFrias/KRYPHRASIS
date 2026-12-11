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
ENGLISH_LETTER_POOL = "ETAOINSHRDLUCMFWYGPBVKJXQZ"
# O espaço é um candidato como qualquer outro: alfabetos reais mapeiam-no
# para um token, e incluí-lo no modelo de trigramas torna a pontuação
# muito mais discriminativa do que tratar esse token como uma letra.
SCORING_ALPHABET = LETTER_POOL + " "
ENGLISH_SCORING_ALPHABET = ENGLISH_LETTER_POOL + " "

# Corpus de inglês (prosa original) para o modelo de trigramas em inglês.
_CORPUS_EN = """
The town woke early to the sound of buses and the smell of warm bread
coming from the bakery on the corner. Mr Manuel opened the wooden door,
looked at the sky full of clouds and decided that it would be a good day
to finish the work he had started the week before. For months he had kept
his tools in a tin box and promised himself that one day he would tidy
the workshop, but time passed quickly and other people's urgent business
always came first. That morning, however, he had agreed with himself that
nothing would distract him: not the talkative neighbour, not the news on
the radio, not the shopping list his wife had left hanging on the kitchen
door handle. He worked for hours, humming an old song his grandmother had
taught him when he was a boy, and little by little the workshop gained
order and light. When the sun finally broke through the clouds, late in
the afternoon, he shivered with tiredness but smiled: the shelf was new,
the drawers were labelled and the floor was clean as it had never been.
The sea was calm that August morning and the light struck the water as if
it were melted gold. The fishermen prepared their nets by the quay while
the gulls screamed above their heads, waiting for scraps of the fresh
fish. It was a ritual repeated for generations, from fathers to children,
and nobody questioned the ceremony: rise early, look at the horizon, feel
the wind and only then decide whether the day was worth the effort. To
learn to read the weather is an art that is not taught in books: it lives
in the way the clouds gather over the mountain, in the smell that comes
from the sea when the tide is going down and in the strange silence of
the birds before a storm. The old people keep that knowledge like a rare
coin, knowing that one day they must pass it to the young, word by word
and mistake by mistake, until the chain continues without breaking. In
the following weeks the rain fell without stopping for three days in a
row and the fields filled with water, the rivers swelled and the country
roads were covered with mud. Even so, he kept his promise: he bought a
hardcover notebook, sat at the kitchen table and wrote, in the careful
handwriting he had learned at primary school, everything that had
happened in the workshop and everything he had thought about during
those hours of silence. He wrote about patience, about the pride of a job
well done and about the quiet joy of seeing things in their place.
"""


def _language_config(language: str | None) -> tuple[str, str, str]:
    """(nome, pool de letras, alfabeto de pontuação) para "pt" ou "en"."""
    if (language or "pt").lower().startswith("en"):
        return "en", ENGLISH_LETTER_POOL, ENGLISH_SCORING_ALPHABET
    return "pt", LETTER_POOL, SCORING_ALPHABET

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


def _normalize(text: str, letter_pool: str = LETTER_POOL) -> str:
    """Maiúsculas, sem acentos, só letras do alfabeto e espaços simples."""
    cleaned = strip_accents(text).upper()
    kept = "".join(char if char in letter_pool else " " for char in cleaned)
    return " ".join(kept.split())


def _build_trigram_model(language: str = "pt") -> dict[str, float]:
    """Log-probabilidades de trigramas com suavização de Laplace."""
    _name, letter_pool, scoring = _language_config(language)
    stream = _normalize(_CORPUS_EN if _name == "en" else _CORPUS, letter_pool)
    counts: Counter[str] = Counter()
    for index in range(len(stream) - 2):
        counts[stream[index:index + 3]] += 1
    total = sum(counts.values()) + len(scoring) ** 3 * 0.01
    floor = math.log(0.01 / total)
    model = {tri: math.log(count / total) for tri, count in counts.items()}
    model[""] = floor  # trigramas invisíveis usam o piso
    return model


_TRIGRAM_MODELS: dict[str, dict[str, float]] = {}


def _model(language: str = "pt") -> dict[str, float]:
    name, _pool, _scoring = _language_config(language)
    cached = _TRIGRAM_MODELS.get(name)
    if cached is None:
        cached = _build_trigram_model(name)
        _TRIGRAM_MODELS[name] = cached
    return cached


def _is_solvable_token(token: str) -> bool:
    """Tokens resolvidos são os de substituição, não escapes literais."""
    return bool(token) and not token.startswith(WHITESPACE_ESCAPE_PREFIX)


def _base_tokens(text: str) -> list[str]:
    """Tokens na ordem em que aparecem, sem metadados de caixa (␞…)."""
    return [base_token(token) for token in text.split() if token]


def _initial_mapping(tokens: list[str], locked: dict[str, str],
                     scoring_alphabet: str = SCORING_ALPHABET) -> dict[str, str]:
    """Frequência primeiro; letras fixadas pelos palpites manuais à frente."""
    mapping = dict(locked)
    used = set(mapping.values())
    pool = [letter for letter in scoring_alphabet if letter not in used]
    for token, _count in count_token_frequencies(" ".join(tokens)):
        if token in mapping or not _is_solvable_token(token):
            continue
        if pool:
            mapping[token] = pool.pop(0)
    return mapping

def _climb_ids(letters: list[str | None], locked_ids: set[int],
               trigrams: list[tuple[tuple[int, int, int], int]],
               model: dict[str, float], rng: random.Random,
               iterations: int,
               scoring_alphabet: str = SCORING_ALPHABET) -> tuple[list[str | None], float]:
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

    def _one_climb(climb_iterations: int, total_in: float) -> float:
        """Subida aleatória + polimento exaustivo sobre `current`."""
        total = total_in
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
                unused = [letter for letter in scoring_alphabet if letter not in used]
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

        # Polimento determinístico: varredura exaustiva de trocas de pares e de
        # letras não usadas até nenhum movimento melhorar (ótimo local forte,
        # que a subida aleatória sozinha nem sempre alcança).
        for _pass in range(4):
            improved = False
            for left_index, left in enumerate(free_ids):
                for right in free_ids[left_index + 1:]:
                    before = affected_score({left, right})
                    current[left], current[right] = current[right], current[left]
                    after = affected_score({left, right})
                    if total - before + after > total + 1e-9:
                        total = total - before + after
                        improved = True
                    else:
                        current[left], current[right] = current[right], current[left]
            used_now = {current[i] for i in free_ids} | locked_letters
            unused_now = [c for c in scoring_alphabet if c not in used_now]
            for token_id in free_ids:
                original = current[token_id]
                best_letter, best_gain = original, 0.0
                before = affected_score({token_id})
                for letter in unused_now:
                    current[token_id] = letter
                    gain = affected_score({token_id}) - before
                    if gain > best_gain:
                        best_gain, best_letter = gain, letter
                current[token_id] = best_letter
                if best_letter != original and best_letter is not None and original is not None:
                    total += best_gain
                    improved = True
                    unused_now.remove(best_letter)
                    unused_now.append(original)
            if not improved:
                break
        return total
    total = _one_climb(iterations, total)
    # Perturbações (kicks): baralhar 3-5 letras do melhor ótimo local e
    # voltar a subir escapa a rotações cíclicas (ex.: THE→EFT) que nem as
    # trocas de pares resolvem. Para após várias tentativas sem melhoria.
    best_letters = list(current)
    best_total = total
    stagnant_kicks = 0
    for _kick in range(12):
        if stagnant_kicks >= 4 or len(free_ids) < 3:
            break
        current[:] = best_letters
        chosen = rng.sample(free_ids, min(len(free_ids), rng.choice([3, 3, 4, 5])))
        chosen_letters = [current[i] for i in chosen]
        rng.shuffle(chosen_letters)
        for token_id, letter in zip(chosen, chosen_letters, strict=True):
            current[token_id] = letter
        kicked_total = sum(trigram_score(i) for i in range(len(trigrams)))
        kicked_total = _one_climb(max(800, iterations // 2), kicked_total)
        if kicked_total > best_total + 1e-9:
            best_letters = list(current)
            best_total = kicked_total
            stagnant_kicks = 0
        else:
            stagnant_kicks += 1
    current[:] = best_letters
    total = best_total
    return current, total


def solve_substitution(text: str, existing: dict[str, str] | None = None,
                       seed: int = 20240817, language: str = "pt") -> dict[str, str]:
    """Resolve uma cifra de substituição por hill-climbing de trigramas.

    `existing` são palpites já feitos pelo utilizador: são respeitados
    como fixos (as suas letras ficam indisponíveis para outros tokens).
    `language` escolhe o corpus/modelo ("pt" ou "en"). Devolve um mapa
    token→letra para os tokens resolvidos; escapes literais (␟XX) e
    tokens sem correspondência ficam de fora.
    """
    _name, _pool, scoring_alphabet = _language_config(language)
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
        if token in distinct and len(letter) == 1 and letter in scoring_alphabet:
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
    model = _model(_name)
    locked_ids = {token_ids[token] for token in locked}

    restarts = 3 if len(solvable) < 1200 else 2
    rng = random.Random(seed)
    best_letters: list[str | None] | None = None
    best_score = float("-inf")

    for restart in range(restarts):
        seed_mapping = _initial_mapping(solvable, locked, scoring_alphabet)
        if restart > 0:
            free = [token for token in seed_mapping if token not in locked]
            letters = [seed_mapping[token] for token in free]
            rng.shuffle(letters)
            for token, letter in zip(free, letters, strict=False):
                seed_mapping[token] = letter
        letters_by_id: list[str | None] = [seed_mapping.get(token)
                                           for token, _id in sorted(token_ids.items(), key=lambda item: item[1])]
        climbed, score = _climb_ids(letters_by_id, locked_ids, trigrams, model, rng,
                                    iterations=6000,
                                    scoring_alphabet=scoring_alphabet)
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


def guess_confidence(text: str, solution: dict[str, str],
                     language: str = "pt") -> dict[str, float]:
    """Confiança 0–1 por token: margem do palpite face à melhor troca.

    Para cada token, compara a pontuação dos trigramas afetados com a
    melhor letra alternativa (não usada por outro token). Quanto maior a
    margem — ponderada pela frequência do token — mais confiante é o
    palpite. Tokens que só aparecem uma vez ficam com confiança baixa,
    como deve ser: há pouca evidência.
    """
    _name, _pool, scoring_alphabet = _language_config(language)
    tokens = [t for t in _base_tokens(text) if _is_solvable_token(t)]
    distinct = sorted(set(tokens))
    if not tokens or not distinct:
        return {}
    token_ids = {token: index for index, token in enumerate(distinct)}
    letters: list[str | None] = [
        solution[token] if (solution.get(token) or "") in scoring_alphabet else None
        for token in distinct
    ]
    counts: Counter[str] = Counter(tokens)
    trigram_counts: Counter[tuple[int, int, int]] = Counter(
        (token_ids[tokens[i]], token_ids[tokens[i + 1]], token_ids[tokens[i + 2]])
        for i in range(len(tokens) - 2)
    )
    trigrams = list(trigram_counts.items())
    model = _model(_name)
    floor = model[""]
    affected: dict[int, list[int]] = {}
    for index, (triple, _count) in enumerate(trigrams):
        for token_id in set(triple):
            affected.setdefault(token_id, []).append(index)

    def trigram_score(index: int, current: list[str | None]) -> float:
        (first, second, third), count = trigrams[index]
        a, b, c = current[first], current[second], current[third]
        if a is None or b is None or c is None:
            return 0.0
        return count * model.get(a + b + c, floor)

    def affected_score(token_id: int, current: list[str | None]) -> float:
        return sum(trigram_score(i, current) for i in affected.get(token_id, []))

    used_letters = {letter for letter in letters if letter is not None}
    confidence: dict[str, float] = {}
    for token, token_id in token_ids.items():
        letter = letters[token_id]
        if letter is None:
            continue
        occurrences = counts[token]
        affected_indices = affected.get(token_id, [])
        occurrences_in_trigrams = sum(trigrams[i][1] for i in affected_indices)
        if occurrences < 2 or not affected_indices:
            confidence[token] = 0.25
            continue
        current_score = affected_score(token_id, letters)
        best_alternative = float("-inf")
        for alternative in scoring_alphabet:
            if alternative in used_letters:
                continue
            letters[token_id] = alternative
            alt_score = affected_score(token_id, letters)
            if alt_score > best_alternative:
                best_alternative = alt_score
        letters[token_id] = letter
        margin = (current_score - best_alternative) / max(1, occurrences_in_trigrams)
        # Margem média por trigrama → probabilidade heurística em (0.5, 0.99).
        value = 0.99 - 0.49 * math.exp(-max(0.0, margin) * 2.0)
        if margin < 0:
            value = 0.3
        confidence[token] = round(max(0.05, min(0.99, value)), 2)
    return confidence


def solve_with_confidence(text: str, existing: dict[str, str] | None = None,
                          seed: int = 20240817,
                          language: str = "pt") -> tuple[dict[str, str], dict[str, float]]:
    """Resolve e devolve também a confiança por token resolvido."""
    solved = solve_substitution(text, existing, seed=seed, language=language)
    return solved, guess_confidence(text, solved, language=language)
