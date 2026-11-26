# Rentillect — Phase 5A: 2-Stage Pakistani Legal ML Pipeline

Fine-tunes a two-stage bilingual (English + Roman Urdu) legal retrieval pipeline over **248 statutory sections** from 18 authentic Pakistani tenancy statutes + 10 Supreme Court precedents (`database/laws/`):

1. **Stage 1 — Bi-Encoder (`03_train_bi_encoder.ipynb`):**
   - Base: `intfloat/multilingual-e5-base` (768-dim)
   - Enforces mandatory E5 `"query: "` and `"passage: "` prefixes
   - Loss: `CachedMultipleNegativesRankingLoss` with cross-jurisdiction hard negatives
   - Output private HF repo: `<hf-user>/rentillect-pak-legal-e5-base`
2. **Stage 2 — Cross-Encoder Reranker (`04_train_reranker.ipynb`):**
   - Base: `BAAI/bge-reranker-v2-m3` (568M multilingual XLM-RoBERTa-large)
   - Loss: `BinaryCrossEntropyLoss` (`BCEWithLogitsLoss`) on `(query, positive, 1.0)` + hard negatives `(query, negative, 0.0)`
   - Output private HF repo: `<hf-user>/rentillect-pak-legal-reranker`
3. **4-Way Thesis Ablation (`05_evaluate_ablation.ipynb` + `05_evaluate_ablation.py`):**
   - Evaluates TF-IDF vs Zero-Shot E5 vs Fine-Tuned E5 vs 2-Stage (E5 + BGE-v2-M3) on the held-out 20% validation set
   - Saves `ablation_metrics.json`, `ablation_summary.csv`, and 6 publication-ready 300-DPI PNG plots

## Files Generated Locally
- `01_build_legal_corpus.py` -> `data/legal_corpus.json` (248 structured statutory sections)
- `02_generate_pairs.py` -> `data/bi_encoder_{train,val}.jsonl`, `data/reranker_{train,val}.jsonl`, `data/dataset_summary.json`
- `rentillect_ml_data.zip` -> single archive containing all `data/*.json*` + `05_evaluate_ablation.py` for 1-click upload to Google Drive (`MyDrive/rentillect_ml/`) or Colab `/content/`.

## Colab Pro Web App Run Order
1. Upload `rentillect_ml_data.zip` (and `05_evaluate_ablation.py`) to Google Drive folder `MyDrive/rentillect_ml/`.
2. Add your Hugging Face **Write** token in Colab Secrets (Key icon in left sidebar) as `HF_TOKEN` and toggle **Notebook access ON**.
3. Run `03_train_bi_encoder.ipynb` on **L4** (or **A100**) GPU.
4. Run `04_train_reranker.ipynb` on **L4** (or **A100**) GPU.
5. Run `05_evaluate_ablation.ipynb` on **L4** GPU to generate & download Chapter 4 plots and metric tables.
