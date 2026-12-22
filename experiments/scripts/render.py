"""Rebuild descriptive tables and traceable figures from validated numeric files."""
import json

from dataset import ROOT, digest, read_series, write_csv
from presentation import (LABELS, PLOTS, STUDIES, overview_entries, presentation_inputs,
                          results_markdown, summary_rows, update_inventory)


def write_text(path, text):
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        stream.write(text)


def write_tables(manifest):
    rows = summary_rows(ROOT, manifest)
    write_csv(ROOT / 'summary.csv', rows, list(rows[0]))
    write_text(ROOT / 'RESULTS.md', results_markdown(manifest, rows))
    readme = ROOT / 'README.md'
    write_text(readme, update_inventory(readme.read_text(encoding='utf-8'), manifest))


def plot_panel(ax, study, title, entries, metric):
    from matplotlib.ticker import MaxNLocator, StrMethodFormatter
    styles = {'dynfuzz': ('#006d77', '-', 'o'), 'aflgo': ('#bc6c00', ':', '^'), 'afl': ('#60656f', '--', 's')}
    identifiers = []
    for entry in [item for item in entries if item['study'] == study]:
        rows = read_series(ROOT, entry)
        color, style, marker = styles[entry['tool']]
        x = [int(row['time_sec']) / 60 for row in rows]
        y = [int(row[metric]) for row in rows]
        ax.step(x, y, where='post', label=LABELS[entry['tool']], color=color, linestyle=style, linewidth=1.8)
        ax.plot(x[-1], y[-1], marker=marker, color=color, markersize=4)
        identifiers.append(LABELS[entry['tool']] + ' ' + entry['id'].removeprefix('series-'))
    ax.set_title(title + '\n' + ' | '.join(identifiers), fontsize=11)
    ax.set(xlabel='Recorded elapsed time (minutes)', xlim=(0, 31), ylim=(0, None))
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    ax.grid(alpha=0.18)
    ax.spines[['top', 'right']].set_visible(False)


def save_figure(fig, name):
    target = ROOT / 'figures'
    target.mkdir(exist_ok=True)
    fig.savefig(target / (name + '.png'), dpi=180, facecolor='white')
    svg = target / (name + '.svg')
    fig.savefig(svg, metadata={'Date': None})
    text = '\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines()) + '\n'
    write_text(svg, text)


def plot_metric(manifest, metric, ylabel, name, meaning):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'svg.fonttype': 'none', 'svg.hashsalt': 'dynfuzz-experiments'})
    entries = overview_entries(manifest)
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), layout='constrained')
    fig.get_layout_engine().set(rect=(0, 0.045, 1, 0.955))
    for ax, (study, title) in zip(axes.flat, STUDIES):
        plot_panel(ax, study, title, entries, metric)
        ax.set_ylabel(ylabel)
    fig.suptitle(f'{ylabel} over time\n{meaning}\n'
                 f'{len(entries)} archived traces; one per tool/group; panel y-scales differ', fontsize=13)
    fig.text(0.5, 0.018, 'Historical observations, not a controlled benchmark of current code. '
             'Series IDs/hashes: figures/provenance.json. Markers: last observations.', ha='center', fontsize=9)
    axes.flat[0].legend(frameon=False, loc='upper left')
    save_figure(fig, name)
    plt.close(fig)


def main():
    from validate import validate
    manifest = validate(check_presentation=False)
    write_tables(manifest)
    for spec in PLOTS:
        plot_metric(manifest, *spec)
    provenance = presentation_inputs(ROOT, manifest)
    provenance['artifacts'] = {name + '.' + extension: digest((ROOT / 'figures' / (name + '.' + extension)).read_bytes())
                               for _, _, name, _ in PLOTS for extension in ['png', 'svg']}
    write_text(ROOT / 'figures/provenance.json', json.dumps(provenance, indent=2) + '\n')
    print('Rebuilt endpoint tables, README inventory, figures, and presentation provenance.')


if __name__ == '__main__':
    main()
