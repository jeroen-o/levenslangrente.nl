# levenslangrente.nl

Hypotheek met levenslangrente: uitleg en vergelijking van alle verzilver- en seniorenhypotheken (gegevens uit de NVHP-vergelijkingstool woningverzilveraar.nl). Blinqx-huisstijl.

Live: https://levenslangrente.nl/ (GitHub Pages, CNAME)

## Data bijwerken vanuit woningverzilveraar.nl

De productdata komt uit `jeroen-o/verzilveren`. Werk die repository eerst bij, en draai dan hier:

```bash
python3 tools/sync_data.py --check   # laat zien wat er verandert
python3 tools/sync_data.py           # neemt de data over
```

Een GitHub Action (`.github/workflows/sync-data.yml`) draait dit dagelijks om 05:17 UTC en commit alleen als er iets veranderd is; handmatig starten kan via Actions → "Data overnemen van woningverzilveraar.nl" → Run workflow.

Het script neemt het datablok en de sectie `## Aanbod` van llms.txt over; titel, menu en merk van levenslangrente.nl blijven staan. Het waarschuwt als de vaste tabel bovenaan de pagina niet meer klopt met de data; die tabel pas je met de hand aan.
