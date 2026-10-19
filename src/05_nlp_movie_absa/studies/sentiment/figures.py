"""Sentiment label distributions, model comparison and confusion matrices."""
import numpy as np
from .models import LABELS, annotation_reference_status


def make_figures(output_dir, results, datasets, confusion):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    figdir = output_dir/'figures'
    figdir.mkdir(exist_ok=True)
    def save(fig, name):
        fig.tight_layout()
        for ext in ('png','pdf'):
            fig.savefig(figdir/f'{name}.{ext}', dpi=170)
        plt.close(fig)
    fig, axes = plt.subplots(1, len(datasets), figsize=(16,4))
    for ax,(name,frame) in zip(axes, datasets.items()):
        counts = frame.label.value_counts().reindex(LABELS,fill_value=0)
        ax.bar(counts.index, counts.values)
        ax.set_title(f'{name}: annotation counts')
    save(fig,'label_distribution')
    fig, axes = plt.subplots(1,len(datasets),figsize=(17,5))
    for ax,name in zip(axes,datasets):
        group = results[results.dataset.eq(name)].groupby('model').macro_f1.agg(['mean','std'])
        ax.bar(group.index,group['mean'],yerr=group['std'].fillna(0),capsize=3)
        ax.set_ylim(0,1); ax.set_title(f'{name}: macro-F1 mean ± seed SD')
        ax.tick_params(axis='x',rotation=55)
    all_reviewed = all(annotation_reference_status(frame)=='USER_REVIEWED' for frame in datasets.values())
    fig.suptitle('User-reviewed reference labels' if all_reviewed else 'PROVISIONAL reference labels — pending user review')
    save(fig,'sentiment_comparison')
    selected = [row for row in confusion if row['dataset']=='curated_balanced' and row['seed']==42
                and row['model'] in {'vader','tfidf_logreg','minilm_logreg'}]
    fig,axes=plt.subplots(1,len(selected),figsize=(5*len(selected),4),squeeze=False)
    for ax,row in zip(axes[0],selected):
        matrix=np.array(row['confusion_matrix'])
        ax.imshow(matrix,cmap='Blues')
        ax.set_xticks(range(3));ax.set_xticklabels(LABELS,rotation=30)
        ax.set_yticks(range(3));ax.set_yticklabels(LABELS)
        reference_label = ('User-reviewed reference' if
                           annotation_reference_status(datasets['curated_balanced'])=='USER_REVIEWED'
                           else 'Provisional reference')
        ax.set_xlabel('Predicted');ax.set_ylabel(reference_label);ax.set_title(row['model'])
        for i in range(3):
            for j in range(3): ax.text(j,i,str(matrix[i,j]),ha='center',va='center')
    save(fig,'curated_balanced_confusion_seed42')


def build_from_saved(input_dir, output_dir):
    """Use saved annotation snapshots, not the potentially edited source CSVs."""
    import json
    from pathlib import Path
    import pandas as pd

    input_dir, output_dir = Path(input_dir), Path(output_dir)
    results = pd.read_csv(input_dir / 'metrics.csv')
    datasets = {name: pd.read_csv(input_dir / f'{name}_annotations.csv')
                for name in results.dataset.drop_duplicates()}
    confusion = json.loads((input_dir / 'classification_reports.json').read_text(encoding='utf-8'))
    make_figures(output_dir, results, datasets, confusion)
