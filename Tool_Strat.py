import numpy as np

def softmax(x, tau=1.0, axis=None):
    z = (x / max(tau, 1e-12))
    z = z - np.max(z, axis=axis, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=axis, keepdims=True)

# Transformer des Préférences en une distribution de probabilité 
# axis = Normalisation par colonne 

def kl_divergence_safe(p, q, eps=1e-12):
    p = np.clip(p, eps, 1.0); q = np.clip(q, eps, 1.0)
    p = p / np.sum(p); q = q / np.sum(q)
    return float(np.sum(p * (np.log(p) - np.log(q))))

# Ecart entre les préférences et la réalité 

def preference_distribution(bins, alpha=1.0, tau=1):
    C = -bins ** alpha
    return softmax(C, tau=tau)

# tau = 0.5 : préférence plus forte pour les faibles valeurs d’incertitude ;
# tau = 1 : modèle principal ;
# tau = 2 : préférence moins forte, donc distribution plus étalée

# Initialisation de E 

class HabitCounters:
    """
    Apprentissage des habitudes de choix de stratégie (E dans Smith 2022).
    E est représenté sous forme de counts Dirichlet.
    """
    def __init__(self, n_strats, eta=1.0, omega=1.0, init_counts=None):
        self.eta = eta        # taux d’apprentissage
        self.omega = omega    # oubli
        if init_counts is None:
            self.counts = np.ones(n_strats)     # léger prior uniforme
        else:
            self.counts = np.array(init_counts, dtype=float)

    def update(self, strat_id):
        """Update Dirichlet: E_new = ω*E_old + η*onehot."""
        self.counts *= self.omega
        self.counts[strat_id] += self.eta

    def get_prior_E(self):
        return softmax(np.log(self.counts)) # Softmax des proba pour le calcul des logits 

# Simulation de la distribution de probabilité à partir des valeurs observées pour une stratégie donnée

def compute_p_sim(values, grid, kappa=1.0):
    """
    Estime q(o|pi) à partir des outcomes observés pour une stratégie.

    kappa représente la force d'un faible prior uniforme.
    Avant toute observation, q(o|pi) est uniforme.
    Avec l'accumulation des observations, l'influence de ce prior
    devient progressivement négligeable.
    """

    grid = np.arange(10)
    n_bins = len(grid)

    # Prior uniforme de force totale kappa
    counts = np.ones(n_bins) * (kappa / n_bins)

    # Ajout des observations réelles
    for v in values:
        v =min(int(v),9)
        if 0 <= v < n_bins:
            counts[v] += 1

    # Distribution normalisée
    return counts / counts.sum()