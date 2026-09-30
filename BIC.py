import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from tkinter import Tk, filedialog
from scipy.special import psi
from Strats import pick_strategy, StrategyUncertaintyModel, N_STRATS_SEQ
from Tool_Strat import preference_distribution, HabitCounters
from scipy.optimize import minimize

# Extraction des séquences du tableau

"""
AP
Expé 1 : AAAA - 0
	    PPPP - 1
	    PAPA - 2 
	    PPAA - 3

OP
Expé 2 : OOOO - 1
	     PPPP - 3
	     POPO - 2
	     PPOO - 0

AP loin
Expé 3 : AAAA - 0
    	 PPPP - 1
	     PPAA - 2
	     PAPA - 3

"""     

def parse_sequence_and_uncertainty(row):
    """
    Transforme :
      Policy_Sequence   -> ['A','P','A',...]
      Uncertainty       -> [0,1,2,...]

    Assure la même longueur entre les 2.
    """
    seq = list(str(row["Policy_Sequence"]).strip())

    unc_raw = str(row["Uncertainty"]).strip()
    if unc_raw in ("", "nan", "None"):
        u_list = [0] * len(seq)
    else:
        u_list = [int(u) for u in unc_raw.split("-")]

    L = min(len(seq), len(u_list))
    return seq[:L], u_list[:L]

def fit_gamma(df_part, model, E_custom=None, beta_unc=1.0, tau_pref=1.0):

    def objective(x):
        gamma = np.exp(x[0])  # garantit gamma > 0

        res = evaluate_model_on_real_data(
            df_part,
            model=model,
            E_custom=E_custom,
            beta_unc=beta_unc,
            tau_pref=tau_pref,
            gamma=gamma
        )

        return res["NLL"]

    result = minimize(
        objective,
        x0=[0.0],  # gamma = exp(0)=1
        bounds=[(-5, 5)],
        method="L-BFGS-B"
    )

    gamma_opt = np.exp(result.x[0])
    return gamma_opt

#  CALCUL LOG-P(o|modèle) POUR UN PARTICIPANT

def evaluate_model_on_real_data(df_part,
                                model:int,
                                E_custom=None,
                                beta_unc=1.0,
                                tau_pref=1.0,
                                gamma=1.0):

    # === Préférences sur l’incertitude ===
    grid = np.arange(10)  # 10 points = tous les niveaux d’incertitude possibles (0-9)
    pC = preference_distribution(grid)

    # === Modèle d’incertitude ===
    uncertainty = StrategyUncertaintyModel(N_STRATS_SEQ)

    # === Habitudes ===
    if model == 0:
        habit = None

    if model == 1:
        habit = None

    elif model == 2:
        habit = HabitCounters(N_STRATS_SEQ, init_counts=[1,1,1,1])

    elif model in (3, 4, 5):
        if E_custom is None:
            raise ValueError("E_custom requis pour modèles 3, 4 et 5")
        habit = HabitCounters(N_STRATS_SEQ, init_counts=E_custom)

    logL = 0.0
    N = 0

    # ======================================
    # AJOUT : stockage par itération
    # ======================================
    iter_log = []           # chaque ligne = une itération
    # ======================================

    # === Parcours des essais du participant ===
    for trial_idx, row in df_part.iterrows():

        s_obs = int(row["Cluster_Group"])

        KLs, Gs, pi = pick_strategy(
            pC_uncertainty=pC,
            habit_counters=habit,
            uncertainty_model=uncertainty,
            gamma=gamma,
            model=model,
            E_custom=E_custom,
            grid=grid
        )

        P_strat = pi[s_obs]
        ll_i = np.log(max(P_strat, 1e-12))
        logL += ll_i
        N += 1

        iter_log.append({
            "trial": trial_idx,
            "model": model,
            "s_obs": s_obs,
            "P_s_obs": round(P_strat, 2),
            "NLL_i": round(-ll_i, 2),
            "pi": np.round(pi, 2),
            "KL": np.round(KLs, 2),
            "G": np.round(Gs, 2)
        })

        if model in (2, 3, 4, 5):
            habit.update(s_obs)

        seq, unc_vals = parse_sequence_and_uncertainty(row)
        for u in unc_vals:
            uncertainty.update(s_obs, int(u))

    if model == 0:
        k = 0
    
    elif model in (1, 2, 3, 4, 5):
        k = 1
    
    else:
        raise ValueError(f"Modèle inconnu : {model}")
        
    BIC = k * np.log(max(N,1)) - 2 * logL

    return {
        "N": N,
        "NLL": -logL,
        "BIC": BIC,
        "LOGE": -0.5 * BIC,
        "ITER_LOG": iter_log    # <==== AJOUT pour toi
    }

#  EVALUATION DE TOUS LES PARTICIPANTS

def evaluate_all_participants(csv_path:Path,
                              beta_unc=1.0,
                              tau_pref=1.0):
    
    df = pd.read_csv(csv_path, sep=None, engine="python")

    results = []
    all_iter_logs = []   # <===== contiendra toutes les itérations

    for pid, df_part in df.groupby("Participant"):

        # --- MODEL 0 (random) ---
        r0 = evaluate_model_on_real_data(
            df_part,
            model=0,
            gamma=1.0  # inutile mais propre
        )

        df_iter0 = pd.DataFrame(r0["ITER_LOG"])
        df_iter0["Participant"] = pid
        df_iter0["Model"] = 0
        all_iter_logs.append(df_iter0)

        # --- MODEL 1 ---
        gamma1 = fit_gamma(df_part, model=1)

        r1 = evaluate_model_on_real_data(
            df_part,
            model=1,
            gamma=gamma1,
            beta_unc=beta_unc,
            tau_pref=tau_pref
        )

        df_iter1 = pd.DataFrame(r1["ITER_LOG"])
        df_iter1["Participant"] = pid
        df_iter1["Model"] = 1
        all_iter_logs.append(df_iter1)

        # --- MODEL 2 ---
        gamma2 = fit_gamma(df_part, model=2)

        r2 = evaluate_model_on_real_data(
            df_part,
            model=2,
            gamma=gamma2,
            beta_unc=beta_unc,
            tau_pref=tau_pref
        )

        df_iter2 = pd.DataFrame(r2["ITER_LOG"])
        df_iter2["Participant"] = pid
        df_iter2["Model"] = 2
        all_iter_logs.append(df_iter2)

        # --- MODEL 3 ---
        E3 = [3, 3, 1, 1] # Expé 1
        # E3 = [1, 3, 1, 3] # Expé 2
        # E3 = [3, 3, 1, 1] # Expé 3
 
        gamma3 = fit_gamma(df_part, model=3, E_custom=E3)

        r3 = evaluate_model_on_real_data(
            df_part,
            model=3,
            E_custom=E3,
            gamma=gamma3,
            beta_unc=beta_unc,
            tau_pref=tau_pref
        )

        df_iter3 = pd.DataFrame(r3["ITER_LOG"])
        df_iter3["Participant"] = pid
        df_iter3["Model"] = 3
        all_iter_logs.append(df_iter3)

        # --- MODEL 4 ---
        E4 = [1, 5, 1, 1] # Expé 1
        # E4 = [1, 1, 1, 5] # Expé 2
        # E4 = [5, 1, 1, 1] # Expé 3

        gamma4 = fit_gamma(df_part, model=4, E_custom=E4)

        r4 = evaluate_model_on_real_data(
            df_part,
            model=4,
            E_custom=E4,
            gamma=gamma4,
            beta_unc=beta_unc,
            tau_pref=tau_pref
        )
    

        # --- MODEL 5 ---
        E5 = [1, 1, 3, 3] # Expé 1
        # E5 = [3, 1, 3, 1] # Expé 2
        # E5 = [1, 1, 3, 3] # Expé 3

        gamma5 = fit_gamma(df_part, model=5, E_custom=E5)

        r5 = evaluate_model_on_real_data(
            df_part,
            model=5,
            E_custom=E5,
            gamma=gamma5,
            beta_unc=beta_unc,
            tau_pref=tau_pref
        )

        df_iter5 = pd.DataFrame(r5["ITER_LOG"])
        df_iter5["Participant"] = pid
        df_iter5["Model"] = 5
        all_iter_logs.append(df_iter5)

        # --- Résumé global pour BIC, LOGE ---
        results.append({
            "Participant": pid,
            "N": r1["N"],

            "M1_gamma": gamma1,
            "M2_gamma": gamma2,
            "M3_gamma": gamma3,
            "M4_gamma": gamma4,
            "M5_gamma": gamma5,

            "M0_BIC": r0["BIC"],
            "M1_BIC": r1["BIC"],
            "M2_BIC": r2["BIC"],
            "M3_BIC": r3["BIC"],
            "M4_BIC": r4["BIC"],
            "M5_BIC": r5["BIC"],

            "M0_LOGE": r0["LOGE"],
            "M1_LOGE": r1["LOGE"],
            "M2_LOGE": r2["LOGE"],
            "M3_LOGE": r3["LOGE"],
            "M4_LOGE": r4["LOGE"],
            "M5_LOGE": r5["LOGE"],})

    # ======================================
    # Un seul DF fusionné contenant *toutes les itérations*
    # ======================================
    df_all_iter = pd.concat(all_iter_logs, ignore_index=True)

    return pd.DataFrame(results), df_all_iter

# ---- BMS (Bayesian Model Selection) ----

def rfx_bms(loge, Nsamp=50000):

    """
    Random-effects Bayesian Model Selection (Stephan et al., 2009)
    Version Python fidèle à SPM_BMS.m
    Inputs:
        loge: array (subjects × models) of log-evidences (LOGE = -0.5 * BIC)
        Nsamp: number of Dirichlet samples for exceedance probability
    Outputs:
        alpha: Dirichlet parameters
        exp_r: expected model frequencies (alpha / sum(alpha))
        xp: exceedance probabilities
        pxp: protected exceedance probabilities
        bor: Bayes Omnibus Risk
    """

    S, M = loge.shape  # subjects, models

    # === Initialization ===
    alpha0 = np.ones(M)        # flat prior as in SPM
    alpha  = alpha0.copy()
    tol    = 1e-4
    change = np.inf

    # === Variational Bayes optimization ===
    while change > tol:
        prev = alpha.copy()

        # compute posterior g(i,k) = q(m_i = k | y_i)
        log_u = np.zeros((S, M))
        for i in range(S):
            for k in range(M):
                log_u[i, k] = loge[i, k] + psi(alpha[k]) - psi(np.sum(alpha))

            # softmax stable
            log_u[i, :] = log_u[i, :] - np.max(log_u[i, :])
        u = np.exp(log_u)
        g = u / u.sum(axis=1, keepdims=True)

        # expected counts beta(k)
        beta = g.sum(axis=0)

        # update alpha
        alpha = alpha0 + beta

        # check convergence
        change = np.linalg.norm(alpha - prev)

    # === posterior expected model frequencies ===
    exp_r = alpha / np.sum(alpha)

    lme_mean = loge - loge.mean(axis=1, keepdims=True)
    s = np.exp(lme_mean)
    s = s / s.sum(axis=1, keepdims=True)


    # === Exceedance Probability ===
    if M == 2:
        # analytic for beta distribution
        from scipy.stats import beta as beta_dist
        xp = np.zeros(2)
        xp[0] = 1 - beta_dist.cdf(0.5, alpha[0], alpha[1])
        xp[1] = 1 - beta_dist.cdf(0.5, alpha[1], alpha[0])
    else:
        # Monte-Carlo sampling
        rng = np.random.default_rng(123)
        samples = rng.dirichlet(alpha, size=Nsamp)
        winners = np.argmax(samples, axis=1)
        xp = np.array([(winners == k).mean() for k in range(M)])

    return {
        "alpha": alpha,
        "exp_r": exp_r,
        "xp": xp,

    }

def compute_exceedance_probability(df_results, Nsamp=50000):
    # Extract LOGE for each subject (rows) and each model (cols)
    loge = df_results[["M0_LOGE", "M1_LOGE", "M2_LOGE", "M3_LOGE", "M4_LOGE", "M5_LOGE"]].values

    return rfx_bms(loge, Nsamp=Nsamp)

def plot_exceedance_probabilities(xp):

    labels = [
        "Null",             # Model 0
        "KL-Control",           	    # Model 1
        "KL + Vector E",            # Model 2
        "Symetric",            # Model 3
        "Directional",               # Model 4    
        "Exploration"       # Model 5
    ]

    plt.figure(figsize=(7,4))
    plt.bar(range(6), xp, color="steelblue", edgecolor="black")

    plt.ylim(0, 1.05)
    plt.ylabel("Probability", fontsize=12)
    plt.xticks(range(6), labels, fontsize=11)
    plt.title("Exceedance Probability", fontsize=14)

    plt.tight_layout()
    plt.show()

# MAIN

if __name__ == "__main__":

    Tk().withdraw()

    file_path = filedialog.askopenfilename(
        title="Choisis ton fichier CSV",
        filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
    )

    if not file_path:
        print("Aucun fichier sélectionné. Arrêt.")
        exit()

    csv_path = Path(file_path)
    print("Fichier sélectionné :", csv_path)

    # === Une seule évaluation globale ===
    df_results, df_all_iters = evaluate_all_participants(csv_path)

    # --- print résumé BIC/LOGE ---
    print(df_results)

    # --- BMS ---
    bms = compute_exceedance_probability(df_results)

    print("\n=== Expected model frequencies (exp_r) ===")
    print(bms["exp_r"])

    print("\n=== Exceedance probabilities (xp) ===")
    print(bms["xp"])

    # === Export CSV des itérations ===
    out_iter = csv_path.with_name("Paramètres_" + csv_path.stem + ".csv")
    df_all_iters.to_csv(out_iter, index=False)
    print("\nFichier LOG exporté :", out_iter)

    # === Export CSV des BIC/LOGE ===
    out_summary = csv_path.with_name("BIC_results_" + csv_path.stem + ".csv")
    df_results.to_csv(out_summary, index=False)
    print("\nFichier résumé exporté :", out_summary)

    # === Plot ===
    plot_exceedance_probabilities(bms["xp"])



