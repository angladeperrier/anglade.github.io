# Agent IA autonome pour analyser la rentabilité d'annonces commerciales Centris

Ce dépôt contient un agent Python autonome qui:

- surveille une ou plusieurs pages de recherche Centris;
- récupère les annonces commerciales détectées;
- estime des métriques de rentabilité (NOI, cap rate, cash-on-cash);
- enregistre les résultats en JSON et CSV;
- peut tourner en mode ponctuel ou en mode continu.

## Installation

```bash
cp config.json.example config.json
```

## Configuration

Éditez `config.json`:

- `centris.search_urls`: pages Centris à surveiller;
- `agent.polling_interval_minutes`: intervalle entre deux cycles;
- `assumptions`: hypothèses financières;
- `thresholds`: seuils de décision.

## Exécution

### Une seule analyse

```bash
python3 run_agent.py --config config.json --mode once
```

### Mode autonome (boucle continue)

```bash
python3 run_agent.py --config config.json --mode daemon
```

## Sorties

Les fichiers sont écrits dans `outputs/`:

- `centris_analysis_YYYYMMDD_HHMMSS.json`
- `centris_analysis_YYYYMMDD_HHMMSS.csv`

## Notes importantes

- Centris peut modifier son HTML à tout moment; ajustez les extracteurs au besoin.
- Respectez les conditions d'utilisation des sites cibles et un rythme de collecte raisonnable.
- Les métriques sont des estimations basées sur vos hypothèses, pas un conseil financier.
