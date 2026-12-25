import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog
from matplotlib.widgets import RadioButtons
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy import stats
import os

def import_csv_gui():
    """Open a file dialog to import a CSV file."""
    root = tk.Tk()
    root.withdraw()  # Hide the root window
    file_path = filedialog.askopenfilename(
        title="Select a CSV File",
        filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")]
    )
    root.destroy()
    if file_path:
        print(f"File selected: {file_path}")
        return pd.read_csv(file_path, delimiter=';'), file_path
    else:
        print("No file selected.")
        return None, None

def load_and_preprocess_csv_with_order(data, trial_delimiter_col='result', trial_delimiter_value='Echec'):
    """
    Load, preprocess, and assign unique IDs to policy sequences. A sequence ends when either:
    - a failure ("Echec") is detected, or
    - a score of exactly 3000 is reached.
    Sequences with fewer than 3 inputs are removed.
    """
    # Créer une condition combinée : "Echec" ou Score == 3000
    delimiter_condition = (
        (data[trial_delimiter_col] == trial_delimiter_value) |
        (data['score'] == 3000)
    )

    # Définir les séquences Trial_ID en fonction de la condition combinée
    data['Trial_ID'] = delimiter_condition.shift(fill_value=False).cumsum()

    def generate_policy_sequence_with_scores(trial_data):
        policy_sequence = []
        scores = []
        jump_diffs = []
        max_successes = []
        distance_to_edges = []
        uncertainty_values = []
        participant = trial_data.iloc[0]['participant']

        for _, row in trial_data.iterrows():

            touch = str(row['touch pressed']).lower()

            if touch == 'a':
                policy_sequence.append('a')
                uncertainty_values.append(row['success a'])

            elif touch == 'p':
                policy_sequence.append('p')
                uncertainty_values.append(row['success p'])

            else:
                # valeur ignorée plus tard
                policy_sequence.append('X')
                uncertainty_values.append(np.nan)

            scores.append(row['score'])
            jump_diffs.append(row['jump difference'])
            max_successes.append(row['max success'])
            distance_to_edges.append(row['distance to edge'])

        # 🔥 Nettoyage ici : suppression des X et NaN
        clean_policy = [p for p in policy_sequence if p != 'X']
        clean_uncertainty = [u for u in uncertainty_values if not pd.isna(u)]

        # Construction des chaînes nettoyées
        policy_str = ''.join(clean_policy)
        uncertainty_str = "-".join(str(v) for v in clean_uncertainty)
        # Conserver toutes les distances dans l'ordre des lignes du CSV.
        # Garder aussi les NaN pour ne perdre aucune position dans l'historique.
        distance_str = "-".join("NaN" if pd.isna(v) else str(v) for v in distance_to_edges)

        return (
            policy_str,
            max(scores),
            jump_diffs[-1],
            max_successes[-1],
            distance_str,
            participant,
            uncertainty_str
        )


    trial_policies_scores = data.groupby('Trial_ID', group_keys=False).apply(
        lambda group: pd.Series(generate_policy_sequence_with_scores(group))
    )

    trial_policies_scores.columns = [
        'Policy_Sequence',
        'Sequence_Score',
        'Jump Difference',
        'Max Success',
        'distance to edge',
        'Participant',
        'Uncertainty'   # 🔥 ajouté
    ]

    trial_policies_scores = trial_policies_scores[trial_policies_scores['Policy_Sequence'].str.len() > 2]

    result = trial_policies_scores.reset_index()
    result['Sequence_Order'] = range(1, len(result) + 1)

    return result

# Function to calculate proportions and alternations
def calculate_proportion_and_switches(sequence):
    length = len(sequence)
    count_a = sequence.count('a')
    count_p = sequence.count('p')
    switches = sum(1 for i in range(len(sequence) - 1) if sequence[i] != sequence[i + 1])
    return {
        'Proportion_A': round(count_a / length, 4) if length > 0 else np.nan,
        'Proportion_P': round(count_p / length, 4) if length > 0 else np.nan,
        'Switch_Proportion': round(switches / length, 4) if length > 0 else np.nan
    }

def assign_cluster_groups(data):
    """Fit the four clusters and number them by their behavioral profiles."""
    numerical_data = data[['Proportion_A', 'Switch_Proportion']]
    if len(numerical_data.drop_duplicates()) < 4:
        raise ValueError("Il faut au moins quatre profils distincts pour former quatre clusters.")

    scaler = StandardScaler()
    standardized_data = scaler.fit_transform(numerical_data)
    kmeans = KMeans(n_clusters=4, random_state=42, n_init=10)
    cluster_labels = kmeans.fit_predict(standardized_data)

    # In the original coordinates, pure P and pure A never switch.
    pure_profiles = pd.DataFrame(
        [[0., 0.], [1., 0.]], columns=numerical_data.columns
    )
    pure_p, pure_a = kmeans.predict(scaler.transform(pure_profiles))
    if pure_p == pure_a:
        raise ValueError(
            "K-means réunit les profils tout P et tout A dans un même cluster. "
            "Il est impossible de leur donner deux numéros en gardant cette partition."
        )

    centers = scaler.inverse_transform(kmeans.cluster_centers_)
    mixed_clusters = sorted(
        set(range(4)) - {pure_p, pure_a},
        key=lambda cluster: (centers[cluster, 1], centers[cluster, 0]),
    )
    stable_labels = np.empty(4, dtype=int)
    stable_labels[[pure_p, pure_a, *mixed_clusters]] = range(4)
    return stable_labels[cluster_labels]


def print_cluster_statistics(data):
    from statsmodels.stats.multicomp import pairwise_tukeyhsd

    score_groups = data.groupby('Cluster_Group')['Sequence_Score']
    cluster_stats = score_groups.agg(['mean', 'std']).reset_index()
    cluster_stats.columns = ['Cluster_Group', 'Average_Score', 'Standard_Deviation']
    print(cluster_stats)

    anova_result = stats.f_oneway(*[scores for _, scores in score_groups])
    print(f"ANOVA F-statistic: {anova_result.statistic:.4f}, p-value: {anova_result.pvalue:.4f}")

    tukey_result = pairwise_tukeyhsd(
        endog=data['Sequence_Score'],
        groups=data['Cluster_Group'],
        alpha=0.05,
    )
    print(tukey_result)


def clustering_visualizations_dynamic_with_legend(data, fig):
    """Use shapes for clusters and highlight wins in blue in both views."""
    cluster_styles = {
        0: ('PPPP', 'o'),
        1: ('AAAA', '^'),
        2: ('PPAA', 'P'),
        3: ('PAPA', '*'),
    }
    won = data['Sequence_Score'] == 3000
    win_color = '#0072B2'
    outline_color = '#333333'
    score_ranges = [
        ('≤ 1,000', '#FFFFFF'),
        ('1,001–2,000', '#BDBDBD'),
        ('2,001–2,999', '#737373'),
    ]
    score_colors = pd.Series(
        np.select(
            [data['Sequence_Score'] <= 1000, data['Sequence_Score'] <= 2000, ~won],
            [color for _, color in score_ranges],
            default=win_color,
        ),
        index=data.index,
    )

    fig.clf()
    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=0.12, right=0.70, bottom=0.23)

    cluster_legend = [
        Line2D(
            [], [], linestyle='none', marker=marker, markersize=8,
            markerfacecolor='white', markeredgecolor=outline_color,
            label=f'Cluster {cluster}: {name}',
        )
        for cluster, (name, marker) in cluster_styles.items()
    ]
    win_legend = Patch(facecolor=win_color, edgecolor=win_color, label='Win (score = 3,000)')

    def update_plot(mode):
        ax.clear()
        score_mode = mode == 'Score-Based'

        # Draw wins last so overlapping losses cannot cover them.
        for is_win in (False, True):
            for cluster, (_, marker) in cluster_styles.items():
                points = data.loc[(data['Cluster_Group'] == cluster) & (won == is_win)]
                if points.empty:
                    continue
                facecolors = (
                    score_colors.loc[points.index].tolist()
                    if score_mode
                    else win_color if is_win else 'white'
                )
                ax.scatter(
                    points['Proportion_A'], points['Switch_Proportion'],
                    marker=marker, s=90, facecolors=facecolors,
                    edgecolors=win_color if is_win else outline_color,
                    linewidths=1.6 if is_win else 1.0,
                    zorder=3 if is_win else 2,
                )

        cluster_key = ax.legend(
            handles=cluster_legend, loc='upper left', bbox_to_anchor=(1.02, 1),
        )
        ax.add_artist(cluster_key)
        outcome_legend = [win_legend]
        if score_mode:
            outcome_legend = [
                Patch(facecolor=color, edgecolor=outline_color, label=label)
                for label, color in score_ranges
            ] + outcome_legend
        ax.legend(handles=outcome_legend, loc='upper left', bbox_to_anchor=(1.02, 0.68))

        ax.set_xlabel('Proportion A')
        ax.set_ylabel('Switch Proportion')
        ax.set_axisbelow(True)
        ax.grid(alpha=0.3)
        fig.canvas.draw_idle()

    update_plot('Clustering')

    # Several trials can share the same position. Show their order on click.
    coordinates = data[['Proportion_A', 'Switch_Proportion']].to_numpy()

    def show_sequence_orders(event):
        if event.inaxes is not ax or event.button != 1:
            return

        for annotation in list(ax.texts):
            annotation.remove()

        distances = np.linalg.norm(ax.transData.transform(coordinates) - [event.x, event.y], axis=1)
        nearest = distances.argmin()
        if distances[nearest] <= 8:
            same_position = (coordinates == coordinates[nearest]).all(axis=1)
            orders = data.loc[same_position, 'Sequence_Order']
            displayed = ', '.join(orders.head(10).astype(str))
            if len(orders) > 10:
                displayed += f', … (+{len(orders) - 10})'
            ax.annotate(
                f'Essais {displayed}', coordinates[nearest],
                xytext=(0, 10), textcoords='offset points',
                ha='left' if coordinates[nearest, 0] < 0.5 else 'right',
                bbox={'facecolor': 'white', 'edgecolor': outline_color},
                zorder=4,
            )
        fig.canvas.draw_idle()

    fig.canvas.mpl_connect('button_press_event', show_sequence_orders)
    ax_radio = fig.add_axes([0.12, 0.02, 0.24, 0.11])
    radio = RadioButtons(ax_radio, ('Clustering', 'Score-Based'), activecolor=outline_color)
    radio.on_clicked(update_plot)
    return radio


def create_table_window(data):
    """
    Create a separate window for the scrollable table with sortable columns.

    :param data: DataFrame containing the data to display in the table.
    """
    def sort_column(tree, col, is_numeric, reverse):
        """
        Sort the table by the given column.

        :param tree: Treeview widget.
        :param col: Column to sort by.
        :param is_numeric: Whether the column contains numeric data.
        :param reverse: Whether to sort in reverse order.
        """
        # Get the column data from the Treeview
        data_list = [(tree.set(k, col), k) for k in tree.get_children('')]

        # Sort the data
        if is_numeric:
            data_list.sort(key=lambda t: float(t[0]) if t[0].replace('.', '', 1).isdigit() else 0, reverse=reverse)
        else:
            data_list.sort(key=lambda t: t[0], reverse=reverse)

        # Rearrange rows in sorted order
        for index, (_, k) in enumerate(data_list):
            tree.move(k, '', index)

        # Reverse the sorting order for the next click
        tree.heading(col, command=lambda: sort_column(tree, col, is_numeric, not reverse))

    # Create a new Tkinter window
    table_window = tk.Tk()
    table_window.title("Policy Analysis - Table")

    # Create a frame for the table
    table_frame = tk.Frame(table_window)
    table_frame.pack(fill=tk.BOTH, expand=True)

    # Create a Treeview widget
    tree = ttk.Treeview(table_frame, columns=list(data.columns), show="headings", height=20)

    # Define column headings and widths
    for col in data.columns:
        # Determine if the column contains numeric data
        is_numeric = pd.api.types.is_numeric_dtype(data[col])
        tree.heading(
            col,
            text=col,
            command=lambda _col=col, _is_numeric=is_numeric: sort_column(tree, _col, _is_numeric, False)
        )
        tree.column(col, width=100, anchor=tk.CENTER)

    # Insert data into the Treeview
    for _, row in data.iterrows():
        tree.insert("", tk.END, values=list(row))

    # Create scrollbars for the table
    v_scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
    tree.configure(yscrollcommand=v_scrollbar.set)
    h_scrollbar = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=tree.xview)
    tree.configure(xscrollcommand=h_scrollbar.set)

    # Place the Treeview and scrollbars
    tree.grid(row=0, column=0, sticky="nsew")
    v_scrollbar.grid(row=0, column=1, sticky="ns")
    h_scrollbar.grid(row=1, column=0, sticky="ew")

    # Adjust the frame layout
    table_frame.grid_rowconfigure(0, weight=1)
    table_frame.grid_columnconfigure(0, weight=1)

    # Run the table window main loop
    table_window.mainloop()

def main():
    input_data, input_path = import_csv_gui()
    if input_data is None:
        print("No data to process.")
        return

    processed_data = load_and_preprocess_csv_with_order(input_data)
    processed_data = processed_data.join(
        processed_data['Policy_Sequence'].apply(calculate_proportion_and_switches).apply(pd.Series)
    )
    processed_data['Cluster_Group'] = assign_cluster_groups(processed_data)

    export_path = os.path.join(os.path.dirname(input_path), "tableau_strat_test.csv")
    processed_data.to_csv(export_path, sep=';', index=False)
    print(f"Tableau exporté dans '{export_path}'")

    print_cluster_statistics(processed_data)

    import threading

    table_thread = threading.Thread(target=create_table_window, args=(processed_data,))
    table_thread.start()

    fig = plt.figure(figsize=(8, 6))
    radio = clustering_visualizations_dynamic_with_legend(processed_data, fig)
    plt.show()

    table_thread.join()


if __name__ == '__main__':
    main()
