import numpy as np
from Tool_Strat import softmax, kl_divergence_safe, HabitCounters, compute_p_sim

ACTIONS = {"A": 0, "P": 1}
INV_ACTIONS = {v: k for k, v in ACTIONS.items()}

STRATEGIES = [
    # 0 : AAAA
    {
        "name": "AAAA",
        "p_A_init": 0.95,
        "p_switch": 0.05,
    },
    # 1 : PPPP
    {
        "name": "PPPP",
        "p_A_init": 0.05,   # donc P = 0.95
        "p_switch": 0.05,
    },
    # 2 : PPAA
    {
        "name": "PPAA",
        "p_A_init": 0.50,
        "p_switch": 0.50,
    },
    # 3 : PAPA
    {
        "name": "PAPA",
        "p_A_init": 0.50,
        "p_switch": 0.95,
    },
]

N_STRATS_SEQ = len(STRATEGIES)  # = 4

# Création de la matrice d'incertitude selon les bins et les incertitude observées 

class StrategyUncertaintyModel:

    def __init__(self, n_strats):
        self.n_strats = n_strats
        self.values = [[] for _ in range(n_strats)]  # liste dynamique

    def update(self, strat_id, value):
        self.values[strat_id].append(value)

    def get_values(self, strat_id):
        return self.values[strat_id]

# Sample Selon la stratégie

def sample_touch_from_strategy(strategy_id, last_touch, rng):
    """
    Génère une touche (0 = A, 1 = P) selon la stratégie choisie et un modèle de switch de type Markov.

    last_touch : dernière touche réellement jouée (0/1) ou None si début.
    """
    strat = STRATEGIES[strategy_id]
    p_A_init = strat["p_A_init"]
    p_switch = strat["p_switch"]

    if last_touch is None:
        # tirage initial selon p_A_init
        if rng.random() < p_A_init:
            return ACTIONS["A"]
        else:
            return ACTIONS["P"]

    # Processus de switch
    if rng.random() < p_switch:
        # on switch
        return 1 - last_touch  # 0->1, 1->0
    else:
        # on reste sur la même touche
        return last_touch

# Déscision de la stratégie suivante 

def pick_strategy(
    pC_uncertainty,
    habit_counters: HabitCounters,
    uncertainty_model: StrategyUncertaintyModel,
    gamma=1.0,
    model=None,
    E_custom=None,
    grid=None
):

    n_strats = N_STRATS_SEQ

    KLs = np.zeros(n_strats)

    # ============================
    # KL-CONTROL
    # ============================
    for s in range(n_strats):

        values_s = uncertainty_model.get_values(s)

        # q(o|pi) régularisé par le prior uniforme
        p_sim = compute_p_sim(
            values_s,
            grid,
            kappa=1
        )

        KL = kl_divergence_safe(
            p_sim,
            pC_uncertainty
        )

        # KL
        KLs[s] = KL 

    # ============================
    # COÛT GLOBAL
    # ============================
    G = KLs.copy()

    # ============================
    # PRIOR E
    # ============================

    if model == 0:
        pi = np.ones(N_STRATS_SEQ) / N_STRATS_SEQ
        KLs = np.zeros(N_STRATS_SEQ)
        G = np.zeros(N_STRATS_SEQ)

        return KLs, G, pi

    if model == 1:
        logits = -gamma * G

    elif model in (2, 3, 4, 5, 6):
        logits_prior = np.log(habit_counters.counts)
        logits = logits_prior - gamma * G

    else:
        raise ValueError("model doit être 1, 2, 3, 4, 5 ou 6")

    pi = softmax(logits)

    return KLs, G, pi