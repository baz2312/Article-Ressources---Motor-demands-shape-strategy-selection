from __future__ import annotations

import argparse
from pathlib import Path
from tkinter import Tk, filedialog

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import psi

from Strats import N_STRATS_SEQ, StrategyUncertaintyModel, pick_strategy
from Tool_Strat import HabitCounters, preference_distribution


# ============================================================
# CANDIDATE MODELS
# ============================================================

N_MODELS = 6
MODEL_LABELS = [
    "M0 Null",
    "M1 KL",
    "M2 KL+E uniform",
    "M3 Symmetric",
    "M4 Directional",
    "M5 Exploration",
]

# Each E vector follows Cluster_Group = 0, 1, 2, 3 in the clustering export.
# Exp. 1/3: PPPP, AAAA, PPAA, PAPA. Exp. 2: PPPP, OOOO, PPOO, POPO.
# Model 2 always starts from [1, 1, 1, 1].
EXPERIMENT_PRIORS = {
    1: {
        3: [3, 3, 1, 1],
        4: [5, 1, 1, 1],
        5: [1, 1, 3, 3],
    },
    2: {
        3: [3, 3, 1, 1],
        4: [5, 1, 1, 1],
        5: [1, 1, 3, 3],
    },
    3: {
        3: [3, 3, 1, 1],
        4: [1, 5, 1, 1],
        5: [1, 1, 3, 3],
    },
}

# Numerical optimization bounds for log(gamma), not additional model parameters.
LOG_GAMMA_BOUNDS = (-5.0, 5.0)


def get_prior(experiment: int, model: int):
    """Return the initial E pseudo-count vector for one candidate model."""
    if experiment not in EXPERIMENT_PRIORS:
        raise ValueError("experiment doit être 1, 2 ou 3")

    if model in (0, 1):
        return None
    if model == 2:
        return [1, 1, 1, 1]
    if model in (3, 4, 5):
        return list(EXPERIMENT_PRIORS[experiment][model])
    raise ValueError("model doit être 0, 1, 2, 3, 4 ou 5")


def read_behavior_csv(csv_path: Path | str) -> pd.DataFrame:
    """Read behavioral CSV with automatic delimiter detection."""
    return pd.read_csv(Path(csv_path), sep=None, engine="python")


# ============================================================
# DATA PARSING
# ============================================================

def parse_sequence_and_uncertainty(row):
    """Convert Policy_Sequence and Uncertainty into aligned lists."""
    seq = list(str(row["Policy_Sequence"]).strip())

    unc_raw = str(row["Uncertainty"]).strip()
    if unc_raw in ("", "nan", "None"):
        u_list = [0] * len(seq)
    else:
        u_list = [int(u) for u in unc_raw.split("-")]

    L = min(len(seq), len(u_list))
    return seq[:L], u_list[:L]


def _make_habit(model: int, E_custom=None):
    if model in (0, 1):
        return None
    if model == 2:
        return HabitCounters(N_STRATS_SEQ, init_counts=[1, 1, 1, 1])
    if model in (3, 4, 5):
        if E_custom is None:
            raise ValueError(f"E_custom requis pour le modèle {model}")
        return HabitCounters(N_STRATS_SEQ, init_counts=E_custom)
    raise ValueError("model doit être 0, 1, 2, 3, 4 ou 5")


# ============================================================
# LIKELIHOOD / BIC FOR ONE PARTICIPANT
# ============================================================

def evaluate_model_on_real_data(
    df_part: pd.DataFrame,
    model: int,
    gamma: float = 1.0,
    E_custom=None,
):
    """
    Evaluate one candidate model on one participant.

    Fixed baseline model assumptions:
      - outcome space = 0,1,...,8,9+
      - weak uniform pseudo-count total = 1
      - p(o|C) proportional to exp(-o)
      - E update = selected policy count + 1

    gamma is the only fitted participant parameter.
    """

    pC = preference_distribution()

    uncertainty = StrategyUncertaintyModel(N_STRATS_SEQ)
    habit = _make_habit(model, E_custom=E_custom)

    logL = 0.0
    N = 0
    iter_log = []

    for trial_idx, row in df_part.iterrows():
        s_obs = int(row["Cluster_Group"])
        if s_obs < 0 or s_obs >= N_STRATS_SEQ:
            raise ValueError(f"Cluster_Group invalide: {s_obs}")

        KLs, Qs, pi = pick_strategy(
            pC_uncertainty=pC,
            habit_counters=habit,
            uncertainty_model=uncertainty,
            gamma=gamma,
            model=model,
        )

        P_strat = float(pi[s_obs])
        ll_i = np.log(max(P_strat, 1e-12))
        logL += ll_i
        N += 1

        iter_log.append({
            "trial": trial_idx,
            "model": model,
            "s_obs": s_obs,
            "P_s_obs": P_strat,
            "NLL_i": -ll_i,
            "pi": np.asarray(pi).copy(),
            "KL": np.asarray(KLs).copy(),
            "Q": np.asarray(Qs).copy(),
            "gamma": float(gamma),
        })

        # Trial t updates the model only AFTER its probability was evaluated.
        if model in (2, 3, 4, 5):
            habit.update(s_obs)

        _, unc_vals = parse_sequence_and_uncertainty(row)
        for u in unc_vals:
            uncertainty.update(s_obs, int(u))

    k = 0 if model == 0 else 1
    BIC = k * np.log(max(N, 1)) - 2.0 * logL

    return {
        "N": N,
        "NLL": -logL,
        "logL": logL,
        "BIC": BIC,
        "LOGE": -0.5 * BIC,
        "ITER_LOG": iter_log,
    }


# ============================================================
# FIT GAMMA
# ============================================================

def fit_gamma(df_part: pd.DataFrame, model: int, E_custom=None):
    """Maximum-likelihood estimate of gamma in log-space."""
    if model == 0:
        raise ValueError("Le modèle nul n'a pas de gamma à ajuster")

    def objective(x):
        gamma = float(np.exp(x[0]))
        return evaluate_model_on_real_data(
            df_part,
            model=model,
            gamma=gamma,
            E_custom=E_custom,
        )["NLL"]

    result = minimize(
        objective,
        x0=[0.0],
        bounds=[LOG_GAMMA_BOUNDS],
        method="L-BFGS-B",
    )

    if not result.success:
        print(
            f"ATTENTION: optimisation gamma non convergée (modèle {model}): "
            f"{result.message}"
        )

    return float(np.exp(result.x[0]))


# ============================================================
# ALL PARTICIPANTS
# ============================================================

def evaluate_all_participants(csv_path: Path | str, experiment: int):
    """Fit all six candidate models to all participants."""
    df = read_behavior_csv(csv_path)

    required = {"Participant", "Cluster_Group", "Policy_Sequence", "Uncertainty"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError("Colonnes manquantes: " + ", ".join(sorted(missing)))

    results = []
    all_iter_logs = []

    for pid, df_part in df.groupby("Participant", sort=True):
        row_result = {"Participant": pid, "N": len(df_part)}

        for model in range(N_MODELS):
            prior = get_prior(experiment, model)

            if model == 0:
                gamma = 1.0  # unused by the null model
            else:
                gamma = fit_gamma(
                    df_part,
                    model=model,
                    E_custom=prior if model >= 3 else None,
                )
                row_result[f"M{model}_gamma"] = gamma

            res = evaluate_model_on_real_data(
                df_part,
                model=model,
                gamma=gamma,
                E_custom=prior if model >= 3 else None,
            )

            row_result[f"M{model}_BIC"] = res["BIC"]
            row_result[f"M{model}_LOGE"] = res["LOGE"]

            df_iter = pd.DataFrame(res["ITER_LOG"])
            df_iter["Participant"] = pid
            df_iter["Model"] = model
            all_iter_logs.append(df_iter)

        results.append(row_result)

    return pd.DataFrame(results), pd.concat(all_iter_logs, ignore_index=True)


# ============================================================
# RANDOM-EFFECTS BAYESIAN MODEL SELECTION
# ============================================================

def rfx_bms(loge, Nsamp=50000):
    """Random-effects Bayesian model selection."""
    loge = np.asarray(loge, dtype=float)
    S, M = loge.shape

    alpha0 = np.ones(M)
    alpha = alpha0.copy()
    tol = 1e-4
    change = np.inf

    while change > tol:
        prev = alpha.copy()

        log_u = np.zeros((S, M))
        for i in range(S):
            for k in range(M):
                log_u[i, k] = loge[i, k] + psi(alpha[k]) - psi(np.sum(alpha))
            log_u[i, :] -= np.max(log_u[i, :])

        u = np.exp(log_u)
        g = u / u.sum(axis=1, keepdims=True)
        beta = g.sum(axis=0)
        alpha = alpha0 + beta
        change = np.linalg.norm(alpha - prev)

    exp_r = alpha / np.sum(alpha)

    rng = np.random.default_rng(123)
    samples = rng.dirichlet(alpha, size=int(Nsamp))
    winners = np.argmax(samples, axis=1)
    xp = np.array([(winners == k).mean() for k in range(M)])

    return {"alpha": alpha, "exp_r": exp_r, "xp": xp}


def compute_exceedance_probability(df_results, Nsamp=50000):
    loge_cols = [f"M{m}_LOGE" for m in range(N_MODELS)]
    return rfx_bms(df_results[loge_cols].to_numpy(dtype=float), Nsamp=Nsamp)


def plot_exceedance_probabilities(xp):
    labels = ["Null", "KL", "KL+E", "Symmetric", "Directional", "Exploration"]
    plt.figure(figsize=(8, 4))
    plt.bar(range(N_MODELS), xp)
    plt.ylim(0, 1.05)
    plt.ylabel("Exceedance probability")
    plt.xticks(range(N_MODELS), labels, rotation=20, ha="right")
    plt.title("Random-effects Bayesian model selection")
    plt.tight_layout()
    plt.show()


# ============================================================
# CLI / EXPORTS
# ============================================================

def _choose_csv_with_dialog():
    root = Tk()
    root.withdraw()
    path = filedialog.askopenfilename(
        title="Choisis ton fichier CSV",
        filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
    )
    root.destroy()
    return Path(path) if path else None


def _parse_args():
    parser = argparse.ArgumentParser(
        description="Fit the six baseline candidate models and run RFX-BMS."
    )
    parser.add_argument("--csv", type=str, default=None)
    parser.add_argument("--experiment", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--bms-samples", type=int, default=50000)
    return parser.parse_args()


def main():
    args = _parse_args()

    csv_path = Path(args.csv) if args.csv else _choose_csv_with_dialog()
    if csv_path is None:
        print("Aucun fichier sélectionné. Arrêt.")
        return
    if not csv_path.exists():
        raise FileNotFoundError(csv_path)

    print("\n============================================================")
    print("BASELINE MODEL FITTING / BMS")
    print("============================================================")
    print(f"CSV        : {csv_path}")
    print(f"Expérience : {args.experiment}")
    print("Fixed baseline assumptions:")
    print("  outcomes : 0,1,...,8,9+")
    print("  q prior  : uniform pseudo-count total = 1")
    print("  C        : p(o|C) ∝ exp(-o)")
    print("  E update : selected policy count + 1")
    print("  fitted parameter: gamma only")
    policy_order = (
        ("PPPP", "OOOO", "PPOO", "POPO")
        if args.experiment == 2
        else ("PPPP", "AAAA", "PPAA", "PAPA")
    )
    print("Priors E, par ordre des clusters du CSV:")
    print("  " + ", ".join(f"{cluster} = {policy}" for cluster, policy in enumerate(policy_order)))
    print("  M2:", get_prior(args.experiment, 2))
    for m in (3, 4, 5):
        print(f"  M{m}:", get_prior(args.experiment, m))

    df_results, df_all_iters = evaluate_all_participants(
        csv_path,
        experiment=args.experiment,
    )

    bms = compute_exceedance_probability(df_results, Nsamp=args.bms_samples)

    print("\n=== Expected model frequencies (exp_r) ===")
    print(bms["exp_r"])
    print("\n=== Exceedance probabilities (xp) ===")
    print(bms["xp"])

    tag = f"Exp{args.experiment}_baseline"
    out_iter = csv_path.with_name(f"Parameters_{csv_path.stem}_{tag}.csv")
    out_summary = csv_path.with_name(f"BIC_results_{csv_path.stem}_{tag}.csv")

    df_all_iters.to_csv(out_iter, index=False)
    df_results.to_csv(out_summary, index=False)

    print("\nFichier LOG exporté   :", out_iter)
    print("Fichier résumé exporté:", out_summary)

    plot_exceedance_probabilities(bms["xp"])


if __name__ == "__main__":
    main()
